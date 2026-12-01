"""처음 취출에 동반된 작은 하중을 물리 채널의 연속 안정 구간으로 연결한다.

정산 복사본에서만 보정한다. 반납/기존 취출을 가로지르지 않고, 후보와 수량이
검증되는 한 종류의 취출만 연결한다. 구 기록에 채널 근거가 없으면 적용하지 않는다.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from crk_model.core.profiles import SensorProfile, return_tolerance
from crk_model.core.types import ActiveProduct, JudgmentResult, JudgmentStatus
from crk_model.judgment.router import JudgmentRouter
from crk_model.ledger.cross_zone import CARRIED_IN_MIN_HEAD, CrossZonePenaltyConfig, _rejudge
from crk_model.ledger.events import ChannelWeightEvidence, TriggerEvent


def _end(event: TriggerEvent) -> float:
    return max((event.ts, *event.change_timestamps, *(s.end_ts for s in event.segments)))


def _return_direction(event: TriggerEvent) -> bool:
    return bool(
        (event.freezer_return and event.freezer_return.source == "return_direction")
        or (event.freezer_movement and any(
            c.vote_count >= 3 for c in event.freezer_movement.return_candidates)))


def _channels(
    event: TriggerEvent, profile: SensorProfile, *, allow_return_direction: bool = False,
) -> dict[int, ChannelWeightEvidence]:
    m = event.freezer_movement
    limit = profile.final_stability_span_grams
    if (event.status != "ok" or not math.isfinite(event.delta_weight)
            or m is None or not m.stabilized or not m.channel_weights or limit is None
            or (not allow_return_direction and _return_direction(event))):
        return {}
    channels = {c.channel: c for c in m.channel_weights}
    if len(channels) != len(m.channel_weights):
        return {}
    for c in channels.values():
        if (c.channel < 0 or not all(math.isfinite(v) for v in (
                c.delta_grams, c.start_median, c.end_median, c.start_span, c.end_span,
                c.start_ts, c.start_end_ts, c.end_start_ts, c.end_ts))
                or not 0 <= c.start_span <= limit or not 0 <= c.end_span <= limit
                or not c.start_ts < c.start_end_ts <= c.end_start_ts < c.end_ts
                or abs(c.end_median - c.start_median - c.delta_grams) > profile.count_gate):
            return {}
    if (not all(math.isfinite(d) for d in m.channel_deltas)
            or sorted(c.delta_grams for c in channels.values() if c.delta_grams)
            != sorted(d for d in m.channel_deltas if d)
            or abs(sum(m.channel_deltas) - event.delta_weight) > profile.count_gate):
        return {}
    if m.stable_channel_deltas:
        stable = sorted(c.end_median - c.start_median for c in channels.values() if c.delta_grams)
        if (len(stable) != len(m.stable_channel_deltas)
                or not all(math.isfinite(d) for d in m.stable_channel_deltas)
                or any(abs(a - b) > profile.count_gate for a, b in zip(
                    stable, sorted(m.stable_channel_deltas), strict=True))
                or abs(sum(m.stable_channel_deltas) - event.delta_weight) > profile.count_gate):
            return {}
    return channels


def _continuous(
    a: ChannelWeightEvidence, b: ChannelWeightEvidence, limit: float, max_gap_s: float,
) -> bool:
    # 서로 다른 채널의 배열 인덱스나 카메라 시간창으로 동일 동작을 추정하지 않는다.
    # 안정 구간이 겹치거나, 같은 값으로 이어지는 인접 수집 구간이어야 한다.
    # 공백 상한은 기존 카메라 프리롤 길이이며, 새 대기 시간을 추가하지 않는다.
    overlap = max(a.end_start_ts, b.start_ts) <= min(a.end_ts, b.start_end_ts)
    adjacent = 0 < b.start_ts - a.end_ts <= max_gap_s
    return (a.channel == b.channel and a.start_ts < b.start_ts and a.end_ts < b.end_ts
            and (overlap or adjacent)
            and abs(a.end_median - b.start_median) <= limit)


def _small(profile: SensorProfile) -> float:
    return profile.min_trigger_delta_grams or profile.min_weight_change_grams


def _possible_return(event: TriggerEvent, profile: SensorProfile) -> bool:
    return bool(_return_direction(event) or event.delta_weight >= _small(profile)
                or (event.freezer_movement and any(
                    d >= _small(profile) for d in event.freezer_movement.channel_deltas)))


def fold_channel_load(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    products: Sequence[ActiveProduct], notes: list[str], *, router: JudgmentRouter,
    cfg: CrossZonePenaltyConfig | None = None,
) -> tuple[list[TriggerEvent], set[int]]:
    """첫 작은 양수 하중 + 다음 감소를 같은 채널 기준으로 한 번만 재판정한다.

    앞선 취출(미청구 포함), 반납 방향, 중간 반납 가능 동작, 이미 검증된 첫
    취출이 있으면 기존 처리를 유지한다. 연결 실패 시 기존 후보/판정은 불변이다.
    """
    original = sorted(events, key=lambda e: e.ts)
    out = list(original)
    cfg = cfg or CrossZonePenaltyConfig()
    changed: set[int] = set()
    # 다른 층의 양수를 먼저 반납으로 고정하면 서로의 정상 초기 하중을 막는다.
    # 각 층의 연결/재판정을 먼저 검증하고, 경계를 함께 통과한 제안만 적용한다.
    proposals: dict[int, tuple[int, TriggerEvent, float, list[int]]] = {}
    rejected: dict[int, str] = {}
    units = [p.unit_weight for p in products if math.isfinite(p.unit_weight) and p.unit_weight > 0]
    for i, load in enumerate(original):
        profile = profiles.get(load.zone, default)
        small = _small(profile)
        if profile.weight_is_discriminative or not units:
            continue
        m = load.freezer_movement
        if m is None or not m.channel_weights or not any(d >= small for d in m.channel_deltas):
            continue
        j = next((j for j in range(i + 1, len(original)) if original[j].zone == load.zone), None)
        if j is None or original[j].delta_weight >= -small:
            continue
        take = original[j]
        lc = _channels(load, profile)
        tc = _channels(take, profile)
        if not lc or not tc:
            rejected[i] = "invalid_channels_or_return_direction"
            continue
        positives = [c.delta_grams for c in lc.values() if c.delta_grams > 0]
        if not positives or sum(positives) < small:
            continue
        # 이전 취출(미청구 포함)과 같은 층의 별도 동작은 계속 경계로 유지한다.
        # 다른 층의 양수는 아래의 동시 검증에서 실제 연결 가능 여부를 확인한다.
        if any(e is not original[i] and e.ts <= load.ts and (
                e.delta_weight <= -_small(profiles.get(e.zone, default))
                or (e.zone == load.zone and _possible_return(e, profile))
                or _return_direction(e)) for e in original):
            rejected[i] = "prior_take_or_same_zone_activity"
            continue
        if load.judgment.products:
            n = sum(pc.count for pc in load.judgment.products)
            billed = sum(pc.count * pc.product.unit_weight for pc in load.judgment.products)
            drop = -sum(c.delta_grams for c in lc.values() if c.delta_grams < 0)
            gate = router.freezer_near_factor * (
                profile.count_gate + router.count_unit_slack * max(0, n - 1))
            if (load.judgment.status is JudgmentStatus.COMPLETE or abs(drop - billed) <= gate):
                rejected[i] = "verified_first_take"
                continue
        # 별도 취출 크기에 못 미치는 보조 채널도 층 합계에는 포함한다.
        # 순증가 +145g을 +192.5g 하나로만 읽어 200g 반납으로 바꾸지 않는다.
        # 큰 음수 채널이 있으면 독립 취출/반납 가능성을 보존해 양수만 검사한다.
        mixed_take = any(c.delta_grams <= -small for c in lc.values())
        load_weight = sum(positives) if mixed_take else sum(c.delta_grams for c in lc.values())
        return_amounts = (*positives, load_weight) if mixed_take else (load_weight,)
        if any(1 <= round(amount / unit) <= 12
               and abs(amount - round(amount / unit) * unit) <= return_tolerance(profile)
               for amount in return_amounts for unit in units):
            rejected[i] = "plausible_return_weight"
            continue
        if (take.delta_weight >= -small or lc.keys() != tc.keys()
                or any(c.delta_grams >= small for c in tc.values())
                or not all(_continuous(lc[cid], tc[cid], profile.final_stability_span_grams,
                                       cfg.replay_s)
                           for cid in lc)
                or any(c.delta_grams >= small and tc[cid].delta_grams >= 0
                       for cid, c in lc.items())):
            rejected[i] = "channel_continuity"
            continue
        deltas = {cid: lc[cid].delta_grams + tc[cid].delta_grams for cid in sorted(lc)}
        if any(d >= small for d in deltas.values()):
            rejected[i] = "remaining_positive_channel"
            continue
        active = [cid for cid, d in deltas.items() if d]
        counted = [cid for cid, d in deltas.items() if d <= -small]
        noise = sum(abs(d) for d in deltas.values() if abs(d) < small)
        net = load.delta_weight + take.delta_weight
        if not counted or net >= -small or noise >= small:
            rejected[i] = "unexplained_channel_weight"
            continue
        stable = tuple(tc[cid].end_median - lc[cid].start_median for cid in active)
        if (any(tc[cid].end_median - lc[cid].start_median >= 0 for cid in counted)
                or abs(sum(deltas.values()) - net) > profile.count_gate
                or abs(sum(stable) - net) > profile.count_gate):
            rejected[i] = "stable_weight_conflict"
            continue
        m = take.freezer_movement
        # 원본 관측은 로그에 남긴다. 보정 배열을 원시 채널 관측으로 재사용하지 않는다.
        adjusted = replace(
            take, delta_weight=net, freezer_return=None,
            segments=tuple(sorted((*load.segments, *take.segments), key=lambda s: s.end_ts)),
            change_timestamps=tuple(sorted(set(
                (*load.change_timestamps, *take.change_timestamps)))),
            freezer_movement=replace(
                m, channel_deltas=tuple(deltas[cid] for cid in active),
                stable_channel_deltas=stable, channel_weights=()),
        )
        judgment = _rejudge(adjusted, take.vision_candidates, profile, products, router)
        if len(judgment.products) != 1:
            rejected[i] = "no_single_supported_identity"
            continue
        pc = judgment.products[0]
        p, n = pc.product, pc.count
        candidate = next((c for c in take.vision_candidates if c.class_id == p.class_id), None)
        supported = any(w.class_id == p.class_id and w.votes >= 2 and w.observations >= 3
                        and 0 <= w.first < w.last and math.isfinite(w.confidence)
                        and 0 < w.confidence <= 1 for w in m.take_windows)
        if (not supported or candidate is None or candidate.vote_count < 3
                or candidate.head_votes >= CARRIED_IN_MIN_HEAD
                or not math.isfinite(candidate.confidence) or candidate.confidence <= 0
                or not math.isfinite(p.unit_weight) or p.unit_weight <= 0
                or not 1 <= n <= min(12, p.stock_qty)
                or not 0 < load_weight < p.unit_weight / 2):
            rejected[i] = "take_evidence_or_load_size"
            continue
        counts = [round(-deltas[cid] / p.unit_weight) for cid in counted]
        near = router.freezer_near_factor
        slack = router.count_unit_slack
        if (sum(counts) != n or any(count < 1 or abs(-deltas[cid] - count * p.unit_weight)
                > near * (profile.count_gate + slack * (count - 1))
                for cid, count in zip(counted, counts, strict=True))
                or abs(-net - n * p.unit_weight) > near * (profile.count_gate + slack * (n - 1))):
            rejected[i] = "channel_count_gate"
            continue
        adjusted = replace(adjusted, judgment=replace(
            judgment, status=JudgmentStatus.PARTIAL, strategy="freezer_channel_load_adjusted",
            reason="freezer_channel_load_adjusted:" + judgment.reason))
        proposals[i] = (j, adjusted, load_weight, counted)

    # 실제 반납/연결 불가 양수 하나가 있으면 그것에 의존하는 제안도 모두 철회한다.
    # 동시 층들의 순서나 한 제안의 부분 적용 결과로 승인 여부가 달라지지 않는다.
    accepted = set(proposals)
    while True:
        blocked = set()
        for i in accepted:
            j, adjusted, _, _ = proposals[i]
            for k, other in enumerate(original):
                if k in (i, j) or other.ts > _end(adjusted):
                    continue
                if not _possible_return(other, profiles.get(other.zone, default)):
                    continue
                if _return_direction(other) or k not in accepted:
                    blocked.add(i)
                    rejected[i] = f"return_boundary:zone{other.zone}@{other.ts:.3f}"
                    break
        if not blocked:
            break
        accepted -= blocked

    for i in sorted(accepted):
        j, adjusted, load_weight, counted = proposals[i]
        load = original[i]
        out[i] = replace(load, delta_weight=0.0, segments=(), vision_candidates=(),
                         freezer_movement=None, freezer_return=None,
                         judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                                                 reason="freezer_channel_load_folded"))
        out[j] = adjusted
        changed.add(load.zone)
        pc = adjusted.judgment.products[0]
        notes.append(f"zone{load.zone}:freezer_channel_load_folded:load={load_weight:+.1f}g:"
                     f"net={adjusted.delta_weight:+.1f}g:channels={','.join(map(str, counted))}:"
                     f"class{pc.product.class_id}x{pc.count}")
    for i, reason in sorted(rejected.items()):
        load = original[i]
        notes.append(f"zone{load.zone}:freezer_channel_load_rejected:ts={load.ts:.3f}:{reason}")
    return out, changed
