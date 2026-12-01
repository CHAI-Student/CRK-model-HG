"""같은 층의 독립 취출 묶음이 전량 돌아온 구간을 트레이 분해 전에 확인한다.

청구 SKU가 잘못 붙었거나 반납 하중이 여러 채널로 나뉘어도 원래의 층 단위
관측으로 검증한다. 순무게만 0인 교환/다른 층 이동은 이 경로로 상쇄하지 않는다.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from crk_model.core.profiles import SensorProfile, return_tolerance
from crk_model.core.types import JudgmentResult, JudgmentStatus, VisionCandidate
from crk_model.ledger.cross_zone import CARRIED_IN_MIN_HEAD, CrossZonePenaltyConfig
from crk_model.ledger.events import TriggerEvent
from crk_model.ledger.freezer_channel_load import _channels, _continuous, _end, _small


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
