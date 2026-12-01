"""동일 층의 연속 취출과 짧은 초기 하중을 정산용 복사본에서 연결한다.

원본 로드셀·영상 후보는 보존한다. 수량은 기존 near 게이트로 검증하며,
새 취출 근거가 없는 후보나 여러 답 중 하나를 임의로 추가하지 않는다.
"""
from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from itertools import product as combinations

from crk_model.core.profiles import SensorProfile, return_tolerance
from crk_model.core.types import ActiveProduct, JudgmentResult, JudgmentStatus, ProductCount
from crk_model.judgment.router import JudgmentRouter
from crk_model.ledger.cross_zone import (
    CARRIED_IN_MIN_HEAD,
    CrossZonePenaltyConfig,
    _rejudge,
    _same_fingerprint,
    windows_mutually_overlap,
)
from crk_model.ledger.events import TriggerEvent
from crk_model.ledger.freezer_returns import stable_movement_delta


def fold_initial_load(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    products: Sequence[ActiveProduct], notes: list[str], cfg: CrossZonePenaltyConfig,
    *, router: JudgmentRouter | None = None,
) -> tuple[list[TriggerEvent], set[int]]:
    """첫 취출 전의 작은 양수 하중을 바로 뒤 같은 층 감소와 합친다.

    관측 상품 반 개 미만, 앞선 취출 없음, 반납 방향 근거 없음, 같은 영상 창에
    한한다. 불안정한 초기값으로 안정 끝점을 만들어내지 않는다.
    """
    out = sorted(events, key=lambda e: e.ts)
    router = router or JudgmentRouter()
    by_class = {p.class_id: p for p in products if p.stock_qty > 0 and p.unit_weight > 0
                and math.isfinite(p.unit_weight)}
    changed = set()
    for i, load in enumerate(out):
        profile = profiles.get(load.zone, default)
        small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
        if (profile.weight_is_discriminative or load.status != "ok"
                or not math.isfinite(load.delta_weight) or load.delta_weight <= 0
                or load.judgment.products
                or any(e.delta_weight <= -small for e in out[:i])
                or (load.freezer_movement and any(
                    c.vote_count >= 3 for c in load.freezer_movement.return_candidates))):
            continue
        j = next((j for j in range(i + 1, len(out)) if out[j].zone == load.zone), None)
        if j is None:
            continue
        take = out[j]
        m = take.freezer_movement
        visible = [by_class[c.class_id] for c in take.vision_candidates
                   if c.class_id in by_class and c.vote_count >= 2 and c.confidence > 0]
        round_trip = load.delta_weight < small and any(
            r.zone != take.zone and r.ts > take.ts and r.delta_weight > 0
            and r.freezer_return is not None and r.freezer_return.stabilized
            and abs(r.delta_weight + take.delta_weight + load.delta_weight) <= profile.count_gate
            and any(a.class_id == b.class_id and a.vote_count >= 3 and b.vote_count >= 3
                    and _same_fingerprint(a, b)
                    and any(c.class_id == a.class_id and c.vote_count >= 3
                            for c in r.freezer_return.candidates)
                    for a in take.vision_candidates for b in r.vision_candidates)
            for r in out[j + 1:])
        if (take.status != "ok" or not math.isfinite(take.delta_weight)
                or take.delta_weight >= -small or not visible
                or m is None or not m.stabilized or (not m.take_windows and not round_trip)
                or load.delta_weight >= min(p.unit_weight for p in visible) / 2
                or not windows_mutually_overlap(load, take, cfg)
                or (any(c.vote_count >= 3 for c in m.return_candidates) and not round_trip)
                or any(d > 0 for d in m.channel_deltas)
                or stable_movement_delta(m) is None
                or abs(stable_movement_delta(m) - take.delta_weight) > profile.count_gate
                or not all(math.isfinite(d) for d in m.channel_deltas)
                or abs(sum(m.channel_deltas) - take.delta_weight) > profile.count_gate):
            continue
        # 저무게 이벤트는 영상이 없을 수 있다. 더 큰 하중은 동일 관측을 요구한다.
        if load.delta_weight >= small and not any(
            a.class_id == b.class_id and _same_fingerprint(a, b)
            for a in load.vision_candidates for b in take.vision_candidates
        ) and not (load.freezer_movement and any(
            (a.camera, a.first_class, a.second_class) == (b.camera, b.first_class, b.second_class)
            and a.observations >= 2 and b.observations >= 2
            for a in load.freezer_movement.take_pairs for b in m.take_pairs)):
            continue
        lm = load.freezer_movement
        if lm is not None and len(lm.channel_deltas) == len(m.channel_deltas):
            offsets = lm.channel_deltas
        elif load.delta_weight < small and len(m.channel_deltas) == 1:
            offsets = (load.delta_weight,)
        else:
            continue
        if (not all(math.isfinite(d) and d >= 0 for d in offsets)
                or abs(sum(offsets) - load.delta_weight) > profile.count_gate):
            continue
        channels = tuple(a + b for a, b in zip(m.channel_deltas, offsets, strict=True))
        if any(d >= 0 for d in channels):
            continue
        adjusted = replace(take, delta_weight=take.delta_weight + load.delta_weight,
                           freezer_movement=replace(m, channel_deltas=channels,
                                                    stable_channel_deltas=()))
        judgment = _rejudge(
            adjusted, adjusted.vision_candidates, profile, products, router)
        out[j] = replace(adjusted, judgment=replace(
            judgment, status=(JudgmentStatus.PARTIAL if judgment.products
                              else JudgmentStatus.NO_DETECTION),
            reason="freezer_initial_load_adjusted:" + judgment.reason,
            strategy="freezer_initial_load_adjusted"))
        out[i] = replace(load, delta_weight=0.0, freezer_movement=None, freezer_return=None,
                         judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                                                 reason="freezer_initial_load_folded"))
        notes.append(f"zone{load.zone}:freezer_initial_load_folded:load={load.delta_weight:+.1f}g:"
                     f"take={adjusted.delta_weight:+.1f}g")
        changed.add(load.zone)
    return out, changed


def fold_unmatched_tray_load(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    products: Sequence[ActiveProduct], notes: list[str], cfg: CrossZonePenaltyConfig,
) -> tuple[list[TriggerEvent], set[int]]:
    """첫 취출에 동반된 미확정 양수 하중과 다음 감소를 연결한다.

    앞선 다른 취출이 없고, 같은 트리거의 확인된 상품 반납으로도 설명되지 않는
    양수 채널만 대상이다. 다음 영상의 새로운 종류가 순감소의 기본 개수 게이트에
    유일하게 맞을 때 PARTIAL로 보존한다. 명시적인 반납 방향은 건드리지 않는다.
    """
    out = list(events)
    by_class = {p.class_id: p for p in products if p.stock_qty > 0
                and math.isfinite(p.unit_weight) and p.unit_weight > 0}
    changed = set()
    for i, load in enumerate(out):
        profile = profiles.get(load.zone, default)
        small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
        m = load.freezer_movement
        if (profile.weight_is_discriminative or i == 0 or load.status != "ok"
                or load.judgment.reason != "freezer_tray_split_return"
                or m is None or not m.stabilized or m.stable_channel_deltas or m.return_candidates
                or not math.isfinite(load.delta_weight) or load.delta_weight < small
                or not m.channel_deltas
                or not all(math.isfinite(d) and d >= 0 for d in m.channel_deltas)
                or abs(sum(m.channel_deltas) - load.delta_weight) > profile.count_gate):
            continue
        source = out[i - 1]
        if (source.zone != load.zone or abs(load.ts - source.ts - .001) > 1e-5
                or source.judgment.status is not JudgmentStatus.COMPLETE
                or not source.judgment.products
                or not source.judgment.reason.startswith("freezer_tray_split_take:")
                or any(e.delta_weight <= -small for e in out[:i - 1])):
            continue
        # 지목 상품의 전량 또는 일부 반납 가능성이 있으면 기존 반납 처리를 따른다.
        if (sum(pc.count for pc in source.judgment.products) > 12
                or any(pc.count < 1 or not math.isfinite(pc.product.unit_weight)
                       or pc.product.unit_weight <= 0 for pc in source.judgment.products)):
            continue
        possible_returns = {0.0}
        for pc in source.judgment.products:
            if pc.count > 12:
                possible_returns = set()
                break
            possible_returns = {w + n * pc.product.unit_weight for w in possible_returns
                                for n in range(pc.count + 1)}
        tolerance = return_tolerance(profile)
        if (not possible_returns or any(w > 0 and abs(load.delta_weight - w) <= tolerance
                                        for w in possible_returns)
                or abs(load.delta_weight + source.delta_weight) <= tolerance):
            continue
        j = next((j for j in range(i + 1, len(out)) if out[j].zone == load.zone), None)
        if j is None:
            continue
        take = out[j]
        tm = take.freezer_movement
        stable = stable_movement_delta(tm)
        if (take.status != "ok" or take.judgment.status is not JudgmentStatus.PARTIAL
                or not math.isfinite(take.delta_weight)
                or take.delta_weight >= -load.delta_weight or stable is None
                or abs(stable - take.delta_weight) > profile.count_gate
                or len(tm.channel_deltas) != 1 or tm.return_candidates
                or not all(math.isfinite(d) for d in tm.channel_deltas)
                or abs(sum(tm.channel_deltas) - take.delta_weight) > profile.count_gate
                or not windows_mutually_overlap(load, take, cfg)):
            continue
        old = {c.class_id for c in load.vision_candidates}
        pool = {c.class_id: (by_class[c.class_id], c) for c in take.vision_candidates
                if c.class_id in by_class and c.class_id not in old and c.vote_count >= 3
                and c.head_votes < CARRIED_IN_MIN_HEAD
                and math.isfinite(c.confidence) and c.confidence > 0}
        if not pool or len(pool) > 3:
            continue
        target = -(take.delta_weight + load.delta_weight)
        options = [(p, c, n) for p, c in pool.values() for n in range(1, min(12, p.stock_qty) + 1)
                   if abs(target - n * p.unit_weight) <= profile.count_gate]
        if len(options) != 1:
            continue
        product, candidate, count = options[0]
        # 여러 종류의 조합도 같은 무게에 맞으면 한 종류로 정하지 않는다.
        ids = sorted(pool)
        ambiguous = any(
            sum(n > 0 for n in ns) > 1 and sum(ns) <= 12
            and abs(target - sum(pool[cid][0].unit_weight * n
                                for cid, n in zip(ids, ns, strict=True))) <= profile.count_gate
            for ns in combinations(*(range(min(12, pool[cid][0].stock_qty) + 1) for cid in ids)))
        if ambiguous:
            continue
        out[i] = replace(load, delta_weight=0.0, freezer_return=None, freezer_movement=None,
                         judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                                                 reason="freezer_tray_load_folded"))
        out[j] = replace(take, delta_weight=-target, freezer_return=None,
                         freezer_movement=replace(tm, channel_deltas=(-target,),
                                                  stable_channel_deltas=()),
                         judgment=JudgmentResult(
                             JudgmentStatus.PARTIAL, (ProductCount(product, count),),
                             candidate.confidence * .6, reason="freezer_tray_load_release",
                             strategy="freezer_tray_load_release"))
        changed.add(take.zone)
        notes.append(f"zone{take.zone}:freezer_tray_load_release:load={load.delta_weight:+.1f}g:"
                     f"take={-target:+.1f}g:class{product.class_id}x{count}")
    return out, changed


def is_return_boundary(event: TriggerEvent, profile: SensorProfile) -> bool:
    """다른 취출의 시각/무게를 넘겨 합치면 안 되는 반납 가능 동작."""
    small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
    return (event.delta_weight >= small or event.freezer_return is not None
            or bool(event.freezer_movement and any(
                c.vote_count >= 3 for c in event.freezer_movement.return_candidates)))


def _unbilled_groups(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    cfg: CrossZonePenaltyConfig,
) -> Iterator[tuple[int, list[tuple[int, TriggerEvent]]]]:
    """반납·기존 청구·분리 영상 창을 경계로 모든 미청구 취출 구간을 순회한다."""
    for zone in sorted({e.zone for e in events}):
        profile = profiles.get(zone, default)
        if profile.weight_is_discriminative:
            continue
        group: list[tuple[int, TriggerEvent]] = []
        for i, event in enumerate(events):
            boundary = is_return_boundary(event, profiles.get(event.zone, default))
            billed = event.judgment.products and (
                event.judgment.strategy != "freezer_initial_load_adjusted"
                or event.freezer_movement is None or not event.freezer_movement.take_pairs)
            if boundary or (event.zone == zone and (event.delta_weight > 0 or billed)):
                if group:
                    yield zone, group
                    group = []
                continue
            if event.zone != zone or event.delta_weight == 0:
                continue
            if group and not windows_mutually_overlap(group[-1][1], event, cfg):
                yield zone, group
                group = []
            group.append((i, event))
        if group:
            yield zone, group


def recover_unbilled_take(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    products: Sequence[ActiveProduct], notes: list[str], cfg: CrossZonePenaltyConfig,
    *, count_unit_slack: float = 5.0, near_factor: float = 2.0,
) -> tuple[list[TriggerEvent], set[int]]:
    """미청구 취출 구간마다 미배정된 종류와 순감소의 유일한 수량을 복원한다.

    타 층에서 이미 무게로 검증된 같은 영상 후보는 재사용하지 않는다. 두 종류가
    같은 프레임의 분리된 박스로 반복 관측되면 두 종류를 모두 설명해야 한다.
    진입 confidence를 통과한 이동 관측+무게 검증이 필수인 복구다. 최종 합성
    점수에는 무게 미검증 identity PARTIAL의 partial_min_confidence를 적용하지 않는다.
    """
    out = sorted(events, key=lambda e: e.ts)
    by_class = {p.class_id: p for p in products if p.stock_qty > 0 and p.unit_weight > 0
                and math.isfinite(p.unit_weight)}
    changed = set()
    for zone, group in _unbilled_groups(out, profiles, default, cfg):
        profile = profiles.get(zone, default)
        small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
        if (profile.weight_is_discriminative or not group
                or any(e.status != "ok" or e.delta_weight >= 0 or not math.isfinite(e.delta_weight)
                       or e.freezer_return is not None for _, e in group)
                or any(e.judgment.products and (
                    e.judgment.strategy != "freezer_initial_load_adjusted"
                    or e.freezer_movement is None or not e.freezer_movement.take_pairs)
                       for _, e in group)):
            continue
        drops = [(i, e) for i, e in group if e.delta_weight <= -small]
        if not drops or len(drops) > 4:
            continue
        # 시작 시각만 앞설 뿐 무게 변화가 반납 뒤까지 걸치면 취출 선후가 불명확하다.
        # 뒤의 독립 구간은 계속 검사하되 이 구간의 취출을 새로 확정하지 않는다.
        end_ts = max(t for _, e in group for t in (
            e.ts, *e.change_timestamps, *(s.end_ts for s in e.segments)))
        if any(group[0][1].ts <= e.ts <= end_ts and is_return_boundary(
                e, profiles.get(e.zone, default)) for e in out):
            continue
        # 합산은 취출 이력을 마지막 이벤트 시점으로 옮긴다. 중간 타 층 반납을
        # 가로지르면 앞선 취출을 반납 매처에서 보지 못하므로 원래 시간순서를 보존한다.
        if len(group) > 1 and any(
            e.zone != zone and (
                e.delta_weight >= small or e.freezer_return is not None
                or (e.freezer_movement and any(c.vote_count >= 3
                    for c in e.freezer_movement.return_candidates)))
            for e in out[group[0][0] + 1:group[-1][0]]
        ):
            continue
        if len(drops) > 1 and any(
            not windows_mutually_overlap(a, b, cfg)
            or not a.segments or not b.segments
            or max(s.end_ts for s in a.segments) > min(s.start_ts for s in b.segments)
            or stable_movement_delta(a.freezer_movement) is None
            or stable_movement_delta(b.freezer_movement) is None
            for (_, a), (_, b) in zip(drops, drops[1:], strict=False)
        ):
            continue
        candidates = {}
        supported = set()
        mandatory = set()
        usable = True
        for _, e in drops:
            m = e.freezer_movement
            stable = stable_movement_delta(m)
            if (m is None or not m.stabilized
                    or any(c.vote_count >= 3 for c in m.return_candidates)
                    or not m.channel_deltas or not all(math.isfinite(d) for d in m.channel_deltas)
                    or any(d >= small for d in (*m.channel_deltas, *m.stable_channel_deltas))
                    or abs(sum(m.channel_deltas) - e.delta_weight) > profile.count_gate
                    or (m.stable_channel_deltas and stable is None)
                    or (stable is not None and abs(stable - e.delta_weight) > profile.count_gate)):
                # 후보만 건너뛰고 무게를 합산하면 반납·불일치분이 다른 상품의 수량이 된다.
                # 이 묶음은 기존 혼합/반납 처리에 남기고 취출 복원을 적용하지 않는다.
                usable = False
                break
            for c in e.vision_candidates:
                if (c.class_id in by_class and c.vote_count >= 2
                        and math.isfinite(c.confidence) and c.confidence > 0
                        and c.head_votes < CARRIED_IN_MIN_HEAD):
                    if (c.class_id not in candidates
                            or c.vote_count > candidates[c.class_id].vote_count):
                        candidates[c.class_id] = c
            supported.update(w.class_id for w in m.take_windows
                             if w.votes >= 2 and w.observations >= 3 and w.first >= 0
                             and w.last > w.first and math.isfinite(w.confidence)
                             and 0 < w.confidence <= 1)
            for pair in m.take_pairs:
                if (sum(d <= -small for d in m.channel_deltas) >= 2
                        and pair.observations >= 2 and pair.first_class != pair.second_class):
                    mandatory.update((pair.first_class, pair.second_class))
        if not usable:
            continue
        pool = {cid: by_class[cid] for cid in supported & candidates.keys()}
        # 같은 영상에서 이미 청구한 후보로 다른 층의 미설명 감소를 채우지 않는다.
        for cid in tuple(pool):
            for other in events:
                n = sum(pc.count for pc in other.judgment.products if pc.product.class_id == cid)
                if (other.zone == zone or n == 0 or other.delta_weight >= 0
                        or abs(-other.delta_weight - pool[cid].unit_weight * n)
                        > profile.count_gate + count_unit_slack * (n - 1)):
                    continue
                theirs = next((c for c in other.vision_candidates if c.class_id == cid), None)
                if theirs and any(windows_mutually_overlap(e, other, cfg) and any(
                    c.class_id == cid and _same_fingerprint(c, theirs) for c in e.vision_candidates
                ) for _, e in drops):
                    del pool[cid]
                    break
        if not pool or len(pool) > 3 or not mandatory <= pool.keys():
            continue
        # 동시 관측 근거가 없는 여러 트레이는 기존 구간 배정에 맡긴다.
        if not mandatory and any(len(e.freezer_movement.channel_deltas) > 1
                                 and sum(d <= -small for d in e.freezer_movement.channel_deltas) > 1
                                 for _, e in drops if e.freezer_movement):
            continue
        ids = sorted(pool)
        ranges = [range(1 if cid in mandatory else 0, min(12, pool[cid].stock_qty) + 1)
                  for cid in ids]
        if math.prod(map(len, ranges)) > 4096:
            continue
        target = -sum(e.delta_weight for _, e in group)
        solutions = []
        for counts in combinations(*ranges):
            n = sum(counts)
            if not 1 <= n <= 12:
                continue
            expected = sum(pool[cid].unit_weight * count
                           for cid, count in zip(ids, counts, strict=True))
            if abs(target - expected) <= near_factor * (
                    profile.count_gate + count_unit_slack * (n - 1)):
                solutions.append({cid: count for cid, count in zip(ids, counts, strict=True)
                                  if count})
        if len(solutions) != 1:
            continue
        allocation = solutions[0]
        if len(allocation) > 1 and not set(allocation) <= mandatory:
            continue
        i, last = drops[-1]
        judgment = JudgmentResult(
            JudgmentStatus.PARTIAL,
            tuple(ProductCount(pool[cid], n) for cid, n in allocation.items()),
            min(candidates[cid].confidence for cid in allocation) * .6,
            reason="freezer_episode_take", strategy="freezer_episode_take")
        if len(group) == 1:
            out[i] = replace(last, judgment=judgment)
        else:
            # 원본은 불변. 연속 감소 합계를 하나의 취출 이력으로 반납 처리에 전달한다.
            for j, e in group:
                out[j] = replace(e, delta_weight=0.0, freezer_movement=None,
                                 judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                                                         reason="freezer_episode_take_merged"))
            out[i] = replace(last, delta_weight=-target, judgment=judgment, freezer_movement=None,
                             segments=tuple(s for _, e in group for s in e.segments))
        changed.add(zone)
        notes.append(f"zone{zone}:freezer_episode_take:" + ",".join(
            f"class{cid}x{n}" for cid, n in allocation.items()))
    return out, changed
