"""처음 취출에 동반된 작은 하중을 물리 채널의 공유 안정 구간으로 연결한다.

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
from crk_model.ledger.cross_zone import CARRIED_IN_MIN_HEAD, _rejudge
from crk_model.ledger.events import ChannelWeightEvidence, TriggerEvent


def _end(event: TriggerEvent) -> float:
    return max((event.ts, *event.change_timestamps, *(s.end_ts for s in event.segments)))


def _return_direction(event: TriggerEvent) -> bool:
    return bool(
        (event.freezer_return and event.freezer_return.source == "return_direction")
        or (event.freezer_movement and any(
            c.vote_count >= 3 for c in event.freezer_movement.return_candidates)))


def _channels(
    event: TriggerEvent, profile: SensorProfile,
) -> dict[int, ChannelWeightEvidence]:
    m = event.freezer_movement
    limit = profile.final_stability_span_grams
    if (event.status != "ok" or not math.isfinite(event.delta_weight)
            or m is None or not m.stabilized or not m.channel_weights or limit is None
            or _return_direction(event)):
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


def _continuous(a: ChannelWeightEvidence, b: ChannelWeightEvidence, limit: float) -> bool:
    # 서로 다른 채널의 배열 인덱스나 카메라 시간창으로 동일 동작을 추정하지 않는다.
    # 앞 끝점과 뒤 시작점의 안정 샘플 시간대가 실제로 겹쳐야 한다.
    return (a.channel == b.channel and a.start_ts < b.start_ts and a.end_ts < b.end_ts
            and max(a.end_start_ts, b.start_ts) <= min(a.end_ts, b.start_end_ts)
            and abs(a.end_median - b.start_median) <= limit)


def fold_channel_load(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    products: Sequence[ActiveProduct], notes: list[str], *, router: JudgmentRouter,
) -> tuple[list[TriggerEvent], set[int]]:
    """첫 작은 양수 하중 + 다음 감소를 같은 채널 기준으로 한 번만 재판정한다.

    앞선 취출(미청구 포함), 반납 방향, 중간 반납 가능 동작, 이미 검증된 첫
    취출이 있으면 기존 처리를 유지한다. 연결 실패 시 기존 후보/판정은 불변이다.
    """
    original = sorted(events, key=lambda e: e.ts)
    out = list(original)
    changed: set[int] = set()
    units = [p.unit_weight for p in products if math.isfinite(p.unit_weight) and p.unit_weight > 0]
    for i, load in enumerate(out):
        profile = profiles.get(load.zone, default)
        small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
        if profile.weight_is_discriminative or not units:
            continue
        lc = _channels(load, profile)
        positives = [c.delta_grams for c in lc.values() if c.delta_grams > 0]
        if not positives or sum(positives) < small:
            continue
        # 최초 동작만 보정한다. 다른 층의 미청구 취출도 반납 가능한 이력이다.
        if any(e is not original[i] and e.ts <= load.ts and (
                e.delta_weight <= -(profiles.get(e.zone, default).min_trigger_delta_grams
                                     or profiles.get(e.zone, default).min_weight_change_grams)
                or (e.ts < load.ts and e.delta_weight >= (
                    profiles.get(e.zone, default).min_trigger_delta_grams
                    or profiles.get(e.zone, default).min_weight_change_grams))
                or _return_direction(e)) for e in original):
            continue
        if load.judgment.products:
            n = sum(pc.count for pc in load.judgment.products)
            billed = sum(pc.count * pc.product.unit_weight for pc in load.judgment.products)
            drop = -sum(c.delta_grams for c in lc.values() if c.delta_grams < 0)
            gate = router.freezer_near_factor * (
                profile.count_gate + router.count_unit_slack * max(0, n - 1))
            if (load.judgment.status is JudgmentStatus.COMPLETE or abs(drop - billed) <= gate):
                continue
        # 등록 상품 한 개 또는 여러 개의 반납에 맞는 증가량은 흡수하지 않는다.
        if any(1 <= round(amount / unit) <= 12
               and abs(amount - round(amount / unit) * unit) <= return_tolerance(profile)
               for amount in (*positives, sum(positives)) for unit in units):
            continue
        j = next((j for j in range(i + 1, len(out)) if out[j].zone == load.zone), None)
        if j is None:
            continue
        take = out[j]
        tc = _channels(take, profile)
        if (take.delta_weight >= -small or lc.keys() != tc.keys()
                or any(c.delta_grams > 0 for c in tc.values())
                or not all(_continuous(lc[cid], tc[cid], profile.final_stability_span_grams)
                           for cid in lc)
                or any(c.delta_grams > 0 and tc[cid].delta_grams >= 0
                       for cid, c in lc.items())):
            continue
        # 합산은 앞선 취출을 뒤 시점으로 옮기므로 중간의 다른 층 반납도 넘지 않는다.
        if any(e is not original[i] and e is not original[j] and load.ts < e.ts <= _end(take)
               and (e.delta_weight >= (profiles.get(e.zone, default).min_trigger_delta_grams
                                      or profiles.get(e.zone, default).min_weight_change_grams)
                    or _return_direction(e)) for e in original):
            continue
        deltas = {cid: lc[cid].delta_grams + tc[cid].delta_grams for cid in sorted(lc)}
        if any(d > 0 for d in deltas.values()):
            continue
        active = [cid for cid, d in deltas.items() if d < 0]
        net = load.delta_weight + take.delta_weight
        if not active or net >= -small:
            continue
        stable = tuple(tc[cid].end_median - lc[cid].start_median for cid in active)
        if (any(d >= 0 for d in stable)
                or abs(sum(deltas.values()) - net) > profile.count_gate
                or abs(sum(stable) - net) > profile.count_gate):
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
                or not 1 <= n <= min(12, p.stock_qty) or sum(positives) >= p.unit_weight / 2):
            continue
        counts = [round(-deltas[cid] / p.unit_weight) for cid in active]
        near = router.freezer_near_factor
        slack = router.count_unit_slack
        if (sum(counts) != n or any(count < 1 or abs(-deltas[cid] - count * p.unit_weight)
                > near * (profile.count_gate + slack * (count - 1))
                for cid, count in zip(active, counts, strict=True))
                or abs(-net - n * p.unit_weight) > near * (profile.count_gate + slack * (n - 1))):
            continue
        out[i] = replace(load, delta_weight=0.0, segments=(), vision_candidates=(),
                         freezer_movement=None, freezer_return=None,
                         judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                                                 reason="freezer_channel_load_folded"))
        out[j] = replace(adjusted, judgment=replace(
            judgment, status=JudgmentStatus.PARTIAL, strategy="freezer_channel_load_adjusted",
            reason="freezer_channel_load_adjusted:" + judgment.reason))
        changed.add(load.zone)
        notes.append(f"zone{load.zone}:freezer_channel_load_folded:load={sum(positives):+.1f}g:"
                     f"net={net:+.1f}g:channels={','.join(map(str, active))}:class{p.class_id}x{n}")
    return out, changed
