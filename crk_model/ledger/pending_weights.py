"""반납 대기 구간의 확인된 채널을 보존하고 겹친 관측은 한 번만 정산한다.

관측 시간이 실제로 겹치고 같은 채널의 원시 값이 일치할 때만 연결한다.
대기량을 시간 경과만으로 확정하지 않으며, 상품 번호/등록무게로 연결하지 않는다.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from crk_model.core.profiles import SensorProfile
from crk_model.core.types import (
    ActiveProduct,
    ChannelWeightEvent,
    JudgmentResult,
    JudgmentStatus,
    WeightSegment,
)
from crk_model.judgment.router import JudgmentRouter
from crk_model.ledger.cross_zone import _rejudge
from crk_model.ledger.events import FreezerReturnEvidence, LoadcellEvidence, TriggerEvent


def _valid(e: TriggerEvent) -> bool:
    w = e.loadcell_evidence
    if e.status != "ok" or w is None or len(w.samples) < 6:
        return False
    n = len(w.samples[0].values)
    channels = [c.channel for c in (*w.events, *w.pending_returns)]
    return (n > 0 and len(channels) == len(set(channels))
            and math.isfinite(w.stabilization_wait_s) and w.stabilization_wait_s >= 0
            and all(0 <= c < n for c in channels)
            and math.isfinite(e.delta_weight)
            and math.isfinite(w.observed_delta_weight)
            and all(math.isfinite(c.delta_grams) for c in (*w.events, *w.pending_returns))
            and all(c.delta_grams > 0 and not c.segments for c in w.pending_returns)
            and abs(sum(c.delta_grams for c in w.events) - e.delta_weight) < 1e-6
            and abs(w.observed_delta_weight - e.delta_weight
                    - sum(c.delta_grams for c in w.pending_returns)) < 1e-6
            and all(len(s.values) == n and math.isfinite(s.ts)
                    and all(math.isfinite(v) for v in s.values) for s in w.samples)
            and all(a.ts < b.ts for a, b in zip(w.samples, w.samples[1:], strict=False)))


def _shared(a: LoadcellEvidence, b: LoadcellEvidence, channel: int) -> list[float]:
    before = {s.ts: s.values[channel] for s in a.samples}
    shared = [(before[s.ts], s.values[channel]) for s in b.samples if s.ts in before]
    # 같은 시각의 값이 다르면 동일 관측으로 취급하지 않는다.
    if not shared or any(x != y for x, y in shared):
        return []
    return [x for x, _ in shared]


def _repeated_prefix(
    a: LoadcellEvidence, ac: ChannelWeightEvent,
    b: LoadcellEvidence, bc: ChannelWeightEvent,
) -> bool:
    """동일한 앞부분을 확인한다. 뒤에 추가된 독립 변화는 보존한다."""
    if ac.channel != bc.channel or not ac.segments or len(ac.segments) > len(bc.segments):
        return False
    prefix = bc.segments[:len(ac.segments)]
    if len(ac.segments) == len(bc.segments):
        if not math.isclose(ac.delta_grams, bc.delta_grams, abs_tol=1e-6):
            return False
    elif not math.isclose(ac.delta_grams, sum(s.delta_grams for s in prefix), abs_tol=1e-6):
        return False  # 안정값 보정과 구간 합이 다르면 중간 기준을 추정하지 않는다.
    shared = _shared(a, b, ac.channel)
    if len(set(shared)) < 2:
        return False  # 같은 무게의 안정 구간만 겹치면 별개 동작을 구별할 수 없다.
    return all(
        math.isclose(x.delta_grams, y.delta_grams, abs_tol=1e-6)
        and max(x.start_ts, y.start_ts) <= min(x.end_ts, y.end_ts)
        for x, y in zip(ac.segments, prefix, strict=True)
    )


def _confirmation(
    a: LoadcellEvidence, pending: ChannelWeightEvent, b: LoadcellEvidence,
    channels: Sequence[ChannelWeightEvent], profile: SensorProfile,
) -> str | None:
    """후속에 증가가 포함됐는지, 증가 후 값에서 시작해 안정됐는지 구별한다."""
    ch = pending.channel
    if (len(a.samples[0].values) != len(b.samples[0].values)
            or ch >= len(b.samples[0].values) or not _shared(a, b, ch)):
        return None
    if any(p.channel == ch for p in b.pending_returns):
        return None
    start = [s.values[ch] for s in a.samples[:3]]
    after = a.samples[-1].values[ch]
    tail = [s.values[ch] for s in b.samples[-3:]]
    limit = profile.final_stability_span_grams or profile.tolerance_grams
    stable_start = len(b.samples) - 1
    while stable_start > 0 and abs(b.samples[stable_start - 1].values[ch] - after) <= limit:
        stable_start -= 1
    if (max(start) - min(start) > limit or max(tail) - min(tail) > limit
            or b.samples[-1].ts <= a.samples[-1].ts
            or b.samples[-1].ts - b.samples[stable_start].ts < a.stabilization_wait_s
            or abs(after - sorted(start)[1] - pending.delta_grams) > limit
            or any(abs(v - after) > limit for v in tail)):
        return None
    counted = next((c for c in channels if c.channel == ch), None)
    if counted is not None:
        return ("included" if abs(counted.delta_grams - pending.delta_grams) <= limit
                else None)
    # 증가 후 값에서 시작한 창은 같은 원시 관측과 후속 안정 구간이 모두 필요하다.
    # 앞 창의 단일 증가만 복원한다. 중간에 다른 동작이 있으면 추정하지 않는다.
    values = [s.values[ch] for s in a.samples]
    base = sorted(start)[1]
    after_start = next((i for i, v in enumerate(values) if abs(v - after) <= limit), None)
    simple = (after_start is not None and after_start >= 3
              and all(abs(v - base) <= limit for v in values[:after_start])
              and all(abs(v - after) <= limit for v in values[after_start:]))
    if simple and all(abs(s.values[ch] - after) <= limit for s in b.samples):
        return "baseline"
    return None


def reconcile_pending_weights(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    products: Sequence[ActiveProduct], notes: list[str], *, router: JudgmentRouter,
) -> tuple[list[TriggerEvent], set[int]]:
    """대기 관측이 있는 세션만 처리한다. 원본 이벤트/관측은 불변이다."""
    if not any(e.loadcell_evidence and e.loadcell_evidence.pending_returns for e in events):
        return list(events), set()
    out: list[TriggerEvent] = []
    history: list[tuple[TriggerEvent, tuple[ChannelWeightEvent, ...], bool]] = []
    pending: list[tuple[TriggerEvent, ChannelWeightEvent]] = []
    review: set[int] = set()
    # 긴 재수집 창의 시작 시각이 앞서도, 먼저 끝난 관측을 기준으로 중복을 확인한다.
    for e in sorted(events, key=lambda e: (
        e.loadcell_evidence.samples[-1].ts if e.loadcell_evidence
        and e.loadcell_evidence.samples else e.ts, e.ts,
        e.seq if e.seq is not None else -1,
    )):
        w = e.loadcell_evidence
        profile = profiles.get(e.zone, default)
        if not _valid(e):
            out.append(e)
            if w and w.pending_returns:
                review.add(e.zone)
                notes.append(f"zone{e.zone}:pending_return_unresolved:invalid_observation")
            continue
        channels = list(w.events)
        connected = bool(w.pending_returns)
        for prev, accepted, related in history:
            a = prev.loadcell_evidence
            if (prev.zone != e.zone or prev.session_id != e.session_id
                    or len(a.samples[0].values) != len(w.samples[0].values)
                    or not (related or connected)):
                continue
            for old in accepted:
                for index, c in enumerate(channels):
                    if not _repeated_prefix(a, old, w, c):
                        continue
                    connected = True
                    rest = replace(c, delta_grams=c.delta_grams - old.delta_grams,
                                   segments=c.segments[len(old.segments):])
                    if rest.segments or rest.delta_grams:
                        channels[index] = rest
                    else:
                        channels.pop(index)
                    notes.append(f"zone{e.zone}:pending_overlap_counted_once:"
                                 f"ch{c.channel}:{old.delta_grams:+.1f}g:ts={e.ts:.3f}")
                    break
        added = False
        recovered_candidates = ()
        remaining = []
        for prev, p in pending:
            if prev.zone != e.zone or prev.session_id != e.session_id:
                remaining.append((prev, p))
                continue
            mode = _confirmation(prev.loadcell_evidence, p, w, channels, profile)
            if mode is None:
                remaining.append((prev, p))
                continue
            connected = True
            if mode == "baseline":
                a = prev.loadcell_evidence
                limit = profile.final_stability_span_grams or profile.tolerance_grams
                first = next(i for i, s in enumerate(a.samples)
                             if abs(s.values[p.channel] - a.samples[-1].values[p.channel]) <= limit)
                change = ChannelWeightEvent(p.channel, p.delta_grams, (
                    WeightSegment(a.samples[first - 1].ts, a.samples[first].ts, p.delta_grams),
                ))
                channels.append(change)
                # 증가 전후를 가진 원시 창도 연결한다. 더 긴 후속 창에서 재등장해도 1회다.
                history.append((prev, (change,), True))
                added = True
                prior_movement = prev.freezer_movement
                recovered_candidates += (
                    prior_movement.return_candidates
                    if prior_movement and prior_movement.return_candidates
                    else prev.vision_candidates
                )
            notes.append(f"zone{e.zone}:pending_return_confirmed:ch{p.channel}:"
                         f"{p.delta_grams:+.1f}g:{mode}:ts={e.ts:.3f}")
        pending = remaining
        pending.extend((e, p) for p in w.pending_returns)
        if connected:
            review.add(e.zone)
        revised = e
        if tuple(channels) != w.events:
            delta = sum(c.delta_grams for c in channels)
            segments = tuple(sorted((s for c in channels for s in c.segments),
                                    key=lambda s: s.start_ts))
            movement = e.freezer_movement
            if movement is not None:
                movement = replace(movement, channel_deltas=tuple(c.delta_grams for c in channels),
                                   stable_channel_deltas=(), channel_weights=())
            # 순변화가 변했으므로 과거 상품 판정을 그대로 재사용하지 않는다.
            revised = replace(e, delta_weight=delta, segments=segments,
                              freezer_movement=movement, freezer_return=None)
            gate = profile.min_trigger_delta_grams or profile.min_weight_change_grams
            if delta >= gate and not profile.weight_is_discriminative:
                returning = movement.return_candidates if movement else ()
                revised = replace(revised, freezer_return=FreezerReturnEvidence(
                    tuple(returning or recovered_candidates or e.vision_candidates),
                    not w.pending_returns,
                    "return_direction" if returning else "video",
                ))
            negative = [c for c in channels if c.delta_grams <= -gate]
            # 중복을 뺀 창에도 새 취출과 반납이 함께 있을 수 있다. 순합이 0이어도
            # 남은 음수 채널을 기존 라우터로 판정해 뒤의 트레이 분해에 전달한다.
            target = replace(revised, delta_weight=sum(c.delta_grams for c in negative),
                             segments=tuple(s for c in negative for s in c.segments))
            judgment = (_rejudge(target, e.vision_candidates, profile, products, router)
                        if negative else JudgmentResult(JudgmentStatus.NO_DETECTION))
            revised = replace(revised, judgment=replace(
                judgment, reason="pending_weight_reconciled:" + judgment.reason,
                strategy="pending_weight_reconciled"))
            if added:
                notes.append(f"zone{e.zone}:pending_return_baseline_recovered:ts={e.ts:.3f}")
        history.append((e, tuple(channels), connected))
        out.append(revised)
    for e, p in pending:
        review.add(e.zone)
        notes.append(f"zone{e.zone}:pending_return_unresolved:ch{p.channel}:"
                     f"{p.delta_grams:+.1f}g:ts={e.ts:.3f}")
    return sorted(out, key=lambda e: e.ts), review
