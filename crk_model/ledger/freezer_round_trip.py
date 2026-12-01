"""같은 층의 독립 취출 묶음이 전량 돌아온 구간을 트레이 분해 전에 확인한다.

청구 SKU가 잘못 붙었거나 반납 하중이 여러 채널로 나뉘어도 원래의 층 단위
관측으로 검증한다. 순무게만 0인 교환/다른 층 이동은 이 경로로 상쇄하지 않는다.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from statistics import median

from crk_model.core.profiles import SensorProfile, return_tolerance
from crk_model.core.types import JudgmentResult, JudgmentStatus, VisionCandidate
from crk_model.ledger.cross_zone import CARRIED_IN_MIN_HEAD, CrossZonePenaltyConfig
from crk_model.ledger.events import TriggerEvent
from crk_model.ledger.freezer_channel_load import _channels, _continuous, _end, _small


def _samples(event: TriggerEvent, limit: float):
    """원시 관측의 시작/끝과 공유 시각을 검사한다. 영점이나 안정값을 만들지 않는다."""
    raw = event.loadcell_evidence
    m = event.freezer_movement
    if (event.status != "ok" or m is None or not m.stabilized
            or raw is None or raw.pending_returns or len(raw.samples) < 5):
        return None
    samples = raw.samples
    width = len(samples[0].values)
    if (width < 2 or any(len(s.values) != width or not all(math.isfinite(v) for v in (
            s.ts, *s.values)) for s in samples)
            or any(a.ts >= b.ts for a, b in zip(samples, samples[1:], strict=False))
            or len({c.channel for c in raw.events}) != len(raw.events)
            or any(not 0 <= c.channel < width or not math.isfinite(c.delta_grams)
                   for c in raw.events)
            or not math.isclose(sum(c.delta_grams for c in raw.events), event.delta_weight,
                                abs_tol=1e-6)):
        return None
    edges = []
    # 열림 직후에는 초기 평탄부가 두 샘플뿐일 수 있다. 끝은 세 샘플 모두 확인한다.
    for group in (samples[:2], samples[-3:]):
        if any(max(s.values[c] for s in group) - min(s.values[c] for s in group) > limit
               for c in range(width)):
            return None
        edges.append(tuple(median(s.values[c] for s in group) for c in range(width)))
    if abs(sum(edges[1]) - sum(edges[0]) - event.delta_weight) > limit:
        return None
    return {s.ts: s.values for s in samples}, edges


def fold_interleaved_channel_round_trip(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    notes: list[str], *, count_unit_slack: float = 5.0,
) -> tuple[list[TriggerEvent], set[int]]:
    """첫 하중·취출·반납 사이 다른 트레이에서 꺼낸 상품은 남긴다.

    같은 층 원시 수집 구간들이 실제 공유 샘플로 연결되고, 왕복 채널과 남겨 둘
    취출 채널이 분리된 경우에만 적용한다. 층 합계와 처음/끝 측정값을 모두 검증한다.
    """
    original = sorted(events, key=lambda e: e.ts)
    out, changed = list(original), set()
    for zone in sorted({e.zone for e in original}):
        p = profiles.get(zone, default)
        if p.weight_is_discriminative or p.final_stability_span_grams is None:
            continue
        small = _small(p)
        indices = [i for i, e in enumerate(original) if e.zone == zone and _significant(e, p)]
        if len(indices) < 4:
            continue
        a, b = indices[:2]
        load, take = original[a], original[b]
        if (load.delta_weight < small or take.delta_weight > -small
                or load.judgment.products or not take.judgment.products
                or any(e.delta_weight <= -small for e in original[:a])):
            continue
        observations = [_samples(original[k], p.final_stability_span_grams) for k in (a, b)]
        if not all(observations):
            continue
        if load.session_id != take.session_id:
            continue
        if any(not (shared := left[0].keys() & right[0].keys())
               or any(left[0][ts] != right[0][ts] for ts in shared)
               for left, right in zip(observations, observations[1:], strict=False)):
            continue
        def major(e, threshold=small):
            return {c.channel for c in e.loadcell_evidence.events
                    if abs(c.delta_grams) >= threshold}
        channel = major(take)
        if len(channel) != 1 or major(load) != channel:
            continue
        m = take.freezer_movement
        lm = load.freezer_movement
        if m is None or lm is None:
            continue
        fresh = _visible([c for c in (*m.take_candidates, *lm.take_candidates)
                          if c.head_votes < CARRIED_IN_MIN_HEAD])
        middle = []
        for position, k in enumerate(indices[2:], 2):
            e = original[k]
            observation = _samples(e, p.final_stability_span_grams)
            if observation is None or e.session_id != take.session_id:
                break
            shared = observations[-1][0].keys() & observation[0].keys()
            if (not shared or any(observations[-1][0][ts] != observation[0][ts]
                                  for ts in shared)):
                break
            observations.append(observation)
            if e.delta_weight < -small:
                n = sum(pc.count for pc in e.judgment.products)
                expected = sum(pc.count * pc.product.unit_weight for pc in e.judgment.products)
                if (not n or major(e) & channel or e.freezer_movement is None
                        or any(c.delta_grams >= small for c in e.loadcell_evidence.events)
                        or abs(-e.delta_weight - expected)
                        > 2 * (p.count_gate + count_unit_slack * (n - 1))):
                    break
                middle.append(k)
                continue
            if (not middle or e.delta_weight < small or major(e) != channel
                    or e.freezer_return is None or not e.freezer_return.stabilized
                    or not fresh & _visible(e.vision_candidates)
                    or any(c.delta_grams <= -small for c in e.loadcell_evidence.events)):
                break
            net = load.delta_weight + take.delta_weight + e.delta_weight
            physical = (sum(observations[position][1][1]) - sum(observations[0][1][0])
                        - sum(original[j].delta_weight for j in middle))
            if (abs(net) > return_tolerance(p) or abs(physical) > return_tolerance(p)
                    or abs(net - physical) > p.count_gate):
                break
            for j in (a, b, k):
                out[j] = replace(original[j], delta_weight=net if j == k else 0.0,
                                 segments=(), freezer_movement=None, freezer_return=None,
                                 loadcell_evidence=None, vision_candidates=(),
                                 judgment=JudgmentResult(
                                     JudgmentStatus.NO_DETECTION,
                                     reason="freezer_channel_round_trip",
                                     strategy="freezer_channel_round_trip"))
            changed.add(zone)
            notes.append(f"zone{zone}:freezer_channel_round_trip:net={net:+.1f}g:"
                         f"physical={physical:+.1f}g:kept_takes={len(middle)}")
            break
    return out, changed


def _visible(candidates: Sequence[VisionCandidate]) -> set[int]:
    return {c.class_id for c in candidates if c.class_id > 0 and c.vote_count >= 3
            and math.isfinite(c.confidence) and 0 < c.confidence <= 1}


def _significant(e: TriggerEvent, p: SensorProfile) -> bool:
    small = _small(p)
    return (e.status != "ok" or not math.isfinite(e.delta_weight)
            or abs(e.delta_weight) >= small
            or any(abs(s.delta_grams) >= small for s in e.segments)
            or bool(e.freezer_movement and any(
                abs(d) >= small for d in e.freezer_movement.channel_deltas)))


def fold_same_floor_round_trips(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile], default: SensorProfile,
    notes: list[str], cfg: CrossZonePenaltyConfig,
) -> tuple[list[TriggerEvent], set[int]]:
    """안정된 최초 취출 + 이어진 반납들만 전량 복원을 검증해 한 번 상쇄한다.

같은 층의 앞선 미해결 동작, 구간 중 다른 층 동작, 샘플 단절, 다른 상품만 보인
반납은 제외한다. 원본은 불변이고 복사본에는 합산 잔차를 그대로 남긴다.
"""
    original = sorted(events, key=lambda e: e.ts)
    out = list(original)
    consumed: set[int] = set()
    changed: set[int] = set()
    for i, take in enumerate(original):
        p = profiles.get(take.zone, default)
        if (i in consumed or p.weight_is_discriminative or take.delta_weight >= -_small(p)
                or any(k not in consumed and e.zone == take.zone and e.ts <= take.ts
                       and _significant(e, p) for k, e in enumerate(original) if k != i)):
            continue
        tc = _channels(take, p, allow_return_direction=True)
        m = take.freezer_movement
        if not tc or m is None:
            continue
        fresh = _visible([c for c in take.vision_candidates
                          if c.head_votes < CARRIED_IN_MIN_HEAD])
        supported = fresh & {w.class_id for w in m.take_windows
                             if w.votes >= 3 and w.observations >= 3 and 0 <= w.first < w.last
                             and math.isfinite(w.confidence) and 0 < w.confidence <= 1}
        if not supported:
            continue
        # 별개 두 종류의 취출이 확인되면 그 종류 모두 반납에서 관측돼야 한다.
        separate = {cid for pair in m.take_pairs if pair.observations >= 2
                    for cid in (pair.first_class, pair.second_class)}
        if len(take.judgment.products) > 1:
            separate |= {pc.product.class_id for pc in take.judgment.products}
        chain = [i]
        previous = tc
        net = take.delta_weight
        stable_net = sum(c.end_median - c.start_median for c in tc.values())
        returned_classes: set[int] = set()
        return_direction_classes: set[int] = set()
        for j in range(i + 1, len(original)):
            ret = original[j]
            rp = profiles.get(ret.zone, default)
            if not _significant(ret, rp):
                continue
            # 원래의 트리거만 검사한다. 합성 트레이 반납을 독립 동작으로 쓰지 않는다.
            if ret.zone != take.zone or ret.delta_weight < _small(p) or j in consumed:
                break
            rc = _channels(ret, p, allow_return_direction=True)
            evidence = ret.freezer_return
            if (not rc or rc.keys() != tc.keys() or evidence is None or not evidence.stabilized
                    or not all(_continuous(previous[cid], rc[cid],
                                           p.final_stability_span_grams, cfg.replay_s)
                               for cid in tc)):
                break
            visible = _visible(ret.vision_candidates)
            directional = (_visible(evidence.candidates)
                           if evidence.source == "return_direction" else set())
            if not directional & supported:
                break
            # 다른 상품의 새로운 취출이 명시적으로 보이면 교환 가능성을 남긴다.
            rm = ret.freezer_movement
            new_take = _visible([c for c in rm.take_candidates
                                 if c.head_votes < CARRIED_IN_MIN_HEAD]) - fresh
            if new_take or any(d <= -_small(p) for d in rm.channel_deltas):
                break
            returned_classes |= visible | directional
            return_direction_classes |= directional
            chain.append(j)
            net += ret.delta_weight
            stable_net += sum(c.end_median - c.start_median for c in rc.values())
            previous = rc
            tol = return_tolerance(p)
            final_net = sum(rc[cid].end_median - tc[cid].start_median for cid in tc)
            # BOCPD 합·각 안정 구간 합·실제 처음/끝 총하중이 모두 복원돼야 한다.
            # 트레이가 바뀐 반납을 허용하되 층끼리 하중을 상쇄하지 않는다.
            if net > tol or stable_net > tol:
                break
            if (abs(net) > tol or abs(stable_net) > tol or abs(final_net) > tol
                    or abs(stable_net - net) > p.count_gate
                    or abs(final_net - stable_net) > p.count_gate
                    or not separate <= returned_classes):
                continue
            end = max(_end(original[k]) for k in chain)
            if any(k not in chain and k not in consumed and take.ts <= other.ts <= end
                   and _significant(other, profiles.get(other.zone, default))
                   for k, other in enumerate(original)):
                break
            for k in chain:
                e = original[k]
                out[k] = replace(
                    e, delta_weight=net if k == j else 0.0, segments=(),
                    vision_candidates=(), freezer_movement=None, freezer_return=None,
                    judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                                            strategy="freezer_same_floor_round_trip",
                                            reason="freezer_same_floor_round_trip"),
                )
            consumed.update(chain)
            changed.add(take.zone)
            shared = ",".join(map(str, sorted(supported & return_direction_classes)))
            notes.append(f"zone{take.zone}:freezer_same_floor_round_trip:"
                         f"take={take.delta_weight:+.1f}g:return={net-take.delta_weight:+.1f}g:"
                         f"net={net:+.1f}g:stable={final_net:+.1f}g:"
                         f"shared_direction={shared}")
            break
    return out, changed
