"""냉동 취출 정체성 보존 — 2026-11-30 실기 검토.

전체 영상·취출 방향이 지지하는 상품을 작은 상품 ×N으로 바꾸던 경우를
PARTIAL로 보존한다. 기본 COMPLETE 게이트와 원본 이벤트는 바꾸지 않는다.
프레임 시각을 무게 시각으로 환산하지 않는다.
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace

from crk_model.core.profiles import SensorProfile, product_size_floor
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    VisionCandidate,
)
from crk_model.ledger.cross_zone import (
    CARRIED_IN_MIN_HEAD,
    CrossZonePenaltyConfig,
    windows_mutually_overlap,
)
from crk_model.ledger.events import TriggerEvent

_SEEN_VOTES = 3


def _qualified(c: VisionCandidate, min_confidence: float) -> bool:
    return (c.vote_count >= _SEEN_VOTES and c.head_votes < CARRIED_IN_MIN_HEAD
            and math.isfinite(c.confidence) and c.confidence >= min_confidence)


def _single_stable_drop(e: TriggerEvent, profile: SensorProfile) -> float | None:
    m = e.freezer_movement
    if (profile.weight_is_discriminative or e.status != "ok" or e.delta_weight >= 0
            or m is None or not m.stabilized or not m.channel_deltas
            or len(m.channel_deltas) != len(m.stable_channel_deltas)):
        return None
    if not all(math.isfinite(d) for d in (*m.channel_deltas, *m.stable_channel_deltas)):
        return None
    floor = profile.min_trigger_delta_grams or profile.min_weight_change_grams
    major = [i for i, d in enumerate(m.channel_deltas) if abs(d) >= floor]
    if len(major) != 1:
        return None  # 두 상품 채널·취출/반납 혼합은 이 규칙의 대상이 아니다.
    i = major[0]
    if (m.channel_deltas[i] >= 0 or m.stable_channel_deltas[i] >= 0
            or abs(m.channel_deltas[i] - m.stable_channel_deltas[i]) > profile.count_gate
            or any(abs(d) >= floor for j, d in enumerate(m.stable_channel_deltas) if j != i)):
        return None
    return -m.channel_deltas[i]


def channel_supported_partial(
    events: Sequence[TriggerEvent], profile: SensorProfile, product: ActiveProduct, count: int,
    *, count_unit_slack: float = 5.0, min_confidence: float = 0.8,
    near_factor: float = 2.0,
) -> bool:
    """영상 1위·유일 취출 방향·안정 채널이 지지한 near-gate 청구를 CLOSE에서 유지.

    이미 있는 한 번의 청구만 확인한다. 다른 취출/반납이 있으면 그 층의 재판정을
    막지 않는다. 단순 identity PARTIAL이나 근거 없는 ×N을 확정하는 규칙이 아니다.
    """
    claims = [e for e in events if e.judgment.products]
    if len(claims) != 1 or not 1 <= count <= product.stock_qty:
        return False
    e = claims[0]
    j, m = e.judgment, e.freezer_movement
    drop = _single_stable_drop(e, profile)
    if (drop is None or j.status is not JudgmentStatus.PARTIAL or "near_gate" not in j.reason
            or len(j.products) != 1 or j.products[0].product.product_id != product.product_id
            or j.products[0].count != count):
        return False
    if any(other is not e and (other.status != "ok"
                              or other.judgment.reason != "below_min_weight_change")
           for other in events):
        return False
    ranked = sorted(e.vision_candidates, key=lambda c: -c.vote_count)
    if (not ranked or ranked[0].class_id != product.class_id
            or not _qualified(ranked[0], min_confidence)
            or (len(ranked) > 1 and ranked[0].vote_count <= ranked[1].vote_count)
            or {c.class_id for c in m.take_candidates if c.vote_count >= _SEEN_VOTES}
            != {product.class_id}):
        return False
    # 트리거 near-gate와 같은 폭이며 별도 허용오차를 늘리지 않는다.
    near = near_factor * (profile.count_gate + count_unit_slack * (count - 1))
    return abs(drop - product.unit_weight * count) <= near


def recover_take_supported_combo(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile],
    default: SensorProfile, products: Sequence[ActiveProduct], notes: list[str], *,
    count_unit_slack: float = 5.0, min_confidence: float = 0.8,
) -> tuple[list[TriggerEvent], set[int]]:
    """단일 상품 채널의 ×N이 안정 실측에 안 맞으면 두 취출 후보의 유일 조합 확인.

    한 층만 크게 변했고 두 종류 모두 취출 근거가 있어야 한다. 세그먼트 재시도로
    COMPLETE가 됐더라도 안정 채널과 안 맞으면 대안을 기각한 증거로 쓰지 않는다.
    같은 SKU ×N도 비교하며 기본 개수 게이트를 넓히지 않는다.
    """
    affected = {e.zone for e in events
                if abs(e.delta_weight) >= (profiles.get(e.zone, default).min_trigger_delta_grams
                                          or profiles.get(e.zone, default).min_weight_change_grams)}
    by_class = {p.class_id: p for p in products if p.class_id > 0 and p.stock_qty > 0
                and math.isfinite(p.unit_weight) and p.unit_weight > count_unit_slack}
    floor = product_size_floor(p.unit_weight for p in products)
    out, preserved = [], set()
    for e in events:
        profile = profiles.get(e.zone, default)
        drop = _single_stable_drop(e, profile)
        claims = e.judgment.products
        if (drop is None or affected != {e.zone} or len(claims) != 1 or claims[0].count < 2
                or any(s.delta_grams >= floor for s in e.segments)):
            out.append(e)
            continue
        m = e.freezer_movement
        take_ids = {c.class_id for c in m.take_candidates if c.vote_count >= _SEEN_VOTES}
        full = {c.class_id: c for c in e.vision_candidates}
        if (len(take_ids) != 2 or claims[0].product.class_id not in take_ids
                or any(cid not in by_class or cid not in full
                       or not _qualified(full[cid], min_confidence) for cid in take_ids)
                or max(e.vision_candidates, key=lambda c: c.vote_count).class_id not in take_ids):
            out.append(e)
            continue
        stable_drop = -min(m.stable_channel_deltas)
        pc = claims[0]
        old_gate = profile.count_gate + count_unit_slack * (pc.count - 1)
        if any(abs(d - pc.product.unit_weight * pc.count) <= old_gate
               for d in (drop, stable_drop)):
            out.append(e)
            continue  # 원래 같은 상품 여러 개가 안정 채널로 설명되면 유지한다.
        a, b = (by_class[cid] for cid in sorted(take_ids))
        budget = max(drop, stable_drop) + profile.count_gate - count_unit_slack
        limits = [min(p.stock_qty, max(0, math.floor(budget / (p.unit_weight - count_unit_slack))))
                  for p in (a, b)]
        fits = []
        for na in range(limits[0] + 1):
            for nb in range(limits[1] + 1):
                n = na + nb
                gate = profile.count_gate + count_unit_slack * (n - 1)
                if n and any(abs(d - a.unit_weight * na - b.unit_weight * nb) <= gate
                             for d in (drop, stable_drop)):
                    fits.append((na, nb))
                    if len(fits) > 1:
                        break
            if len(fits) > 1:
                break
        if len(fits) != 1 or not all(fits[0]):
            out.append(e)
            continue
        na, nb = fits[0]
        gate = profile.count_gate + count_unit_slack * (na + nb - 1)
        if any(abs(d - a.unit_weight * na - b.unit_weight * nb) > gate
               for d in (drop, stable_drop)):
            out.append(e)
            continue
        reason = "freezer_take_supported_combo"
        out.append(replace(e, judgment=JudgmentResult(
            JudgmentStatus.PARTIAL, (ProductCount(a, na), ProductCount(b, nb)),
            min(full[cid].confidence for cid in take_ids) * 0.6,
            reason=reason + ":" + e.judgment.reason, strategy=reason,
        )))
        preserved.add(e.zone)
        notes.append(f"zone{e.zone}:{reason}:class{a.class_id}x{na},class{b.class_id}x{nb}:"
                     f"channel={drop:.1f}g:rejected=class{pc.product.class_id}x{pc.count}")
    return out, preserved


def preserve_take_identity(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile],
    default: SensorProfile, products: Sequence[ActiveProduct], notes: list[str], *,
    count_unit_slack: float = 5.0, min_confidence: float = 0.8,
) -> tuple[list[TriggerEvent], set[int]]:
    """더 강한 비전 상품의 근접 개수 가설을 다른 상품 ×N보다 먼저 보존한다.

    안정 채널 하나, 영상 단독 1위, 취출 방향 ≥3표, carried-in 아님을 요구한다.
    이미 선택된 다른 SKU 하나의 다개 청구보다 개수가 적어야 한다. 기본 개수
    게이트는 실패했지만 개당 기존 근접 폭(2×gate) 안인 경우만 PARTIAL이다.
    이 폭으로 COMPLETE·유일 적합 후보를 늘리지 않는다.
    """
    by_class = {p.class_id: p for p in products
                if p.class_id > 0 and p.stock_qty > 0
                and math.isfinite(p.unit_weight) and p.unit_weight > 0}
    out, preserved = [], set()
    for e in events:
        profile = profiles.get(e.zone, default)
        drop = _single_stable_drop(e, profile)
        claims = e.judgment.products
        ranked = sorted(e.vision_candidates, key=lambda c: -c.vote_count)
        if (drop is None or len(claims) != 1 or claims[0].count < 2 or not ranked
                or (len(ranked) > 1 and ranked[0].vote_count <= ranked[1].vote_count)):
            out.append(e)
            continue
        top = ranked[0]
        product = by_class.get(top.class_id)
        m = e.freezer_movement
        if (product is None or top.class_id == claims[0].product.class_id
                or top.vote_count < _SEEN_VOTES or top.head_votes >= CARRIED_IN_MIN_HEAD
                or not math.isfinite(top.confidence) or top.confidence < min_confidence
                or not any(c.class_id == top.class_id and c.vote_count >= _SEEN_VOTES
                           for c in m.take_candidates)):
            out.append(e)
            continue
        count = round(drop / product.unit_weight)
        residual = abs(drop - count * product.unit_weight)
        gate = profile.count_gate + count_unit_slack * max(0, count - 1)
        near = 2.0 * profile.count_gate * count
        if (not 1 <= count <= product.stock_qty or count >= claims[0].count
                or not gate < residual <= near):
            out.append(e)
            continue
        confidence = top.confidence * 0.6  # 기존 near-gate PARTIAL과 같은 감쇠
        notes.append(f"zone{e.zone}:freezer_vision_count_preserved:"
                     f"class{top.class_id}x{count}:"
                     f"rejected=class{claims[0].product.class_id}x{claims[0].count}:"
                     f"channel={drop:.1f}g:residual={residual:.1f}g:limit={near:.1f}g")
        out.append(replace(e, judgment=JudgmentResult(
            JudgmentStatus.PARTIAL, (ProductCount(product, count),), confidence,
            reason="freezer_vision_count_preserved:" + e.judgment.reason,
            strategy="freezer_vision_count_preserved",
        )))
        preserved.add(e.zone)
    return out, preserved


def recover_unassigned_trays(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile],
    default: SensorProfile, products: Sequence[ActiveProduct], notes: list[str], *,
    count_unit_slack: float = 5.0, min_confidence: float = 0.8,
) -> tuple[list[TriggerEvent], set[int]]:
    """두 트레이의 정체성 충돌로 비청구가 된 경우 층 합산을 한 번 검증한다.

    한 층만 크게 변한 세션, 안정된 음수 트레이 둘, 자격 후보 두 종류에 한한다.
    같은 SKU ×N도 포함한 모든 적합 조합 중 유일한 해가 두 종류일 때만 PARTIAL이다.
    SKU를 트레이에 배정하지 않고, 각 SKU를 한 개씩 꺼냈다고 가정하지도 않는다.
    """
    by_class = {p.class_id: p for p in products
                if p.class_id > 0 and p.stock_qty > 0
                and math.isfinite(p.unit_weight) and p.unit_weight > 0}
    affected = {e.zone for e in events
                if abs(e.delta_weight) >= (profiles.get(e.zone, default).min_trigger_delta_grams
                                          or profiles.get(e.zone, default).min_weight_change_grams)}
    floor = product_size_floor(p.unit_weight for p in products)
    out, preserved = [], set()
    for e in events:
        profile = profiles.get(e.zone, default)
        m = e.freezer_movement
        if (profile.weight_is_discriminative or e.status != "ok"
                or not math.isfinite(e.delta_weight) or e.delta_weight >= 0
                or e.judgment.products or e.judgment.status is not JudgmentStatus.NO_DETECTION
                or e.judgment.reason.count("vision_first_identity_partial") < 2
                or not e.judgment.strategy.startswith("multi_tray[")
                or affected != {e.zone} or m is None):
            out.append(e)
            continue
        prefix = f"zone{e.zone}:freezer_multi_tray_unresolved:"
        if (not m.stabilized or len(m.channel_deltas) != 2
                or len(m.stable_channel_deltas) != 2):
            notes.append(prefix + "stable_channel_evidence_missing")
            out.append(e)
            continue
        small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
        if (not all(math.isfinite(d) and d <= -small
                    for d in (*m.channel_deltas, *m.stable_channel_deltas))
                or any(abs(a - b) > profile.count_gate for a, b in
                       zip(m.channel_deltas, m.stable_channel_deltas, strict=True))
                or abs(sum(m.channel_deltas) - e.delta_weight) > profile.count_gate
                or abs(sum(m.stable_channel_deltas) - e.delta_weight) > profile.count_gate
                or any(s.delta_grams >= floor for s in e.segments)):
            notes.append(prefix + "channel_or_mixed_weight_conflict")
            out.append(e)
            continue
        # 다른 종류의 강한 후보를 무게 계산 전에 숨겨 유일한 해를 만들지 않는다.
        candidates = [c for c in e.vision_candidates if c.vote_count >= _SEEN_VOTES]
        if (len(candidates) != 2 or len({c.class_id for c in candidates}) != 2
                or any(c.class_id not in by_class or c.head_votes >= CARRIED_IN_MIN_HEAD
                       or not math.isfinite(c.confidence) or c.confidence < min_confidence
                       for c in candidates)
                or not any(c.class_id in {v.class_id for v in candidates}
                           and c.vote_count >= _SEEN_VOTES for c in m.take_candidates)):
            notes.append(prefix + "ambiguous_vision_candidates")
            out.append(e)
            continue
        a, b = (by_class[c.class_id] for c in candidates)
        if min(a.unit_weight, b.unit_weight) <= count_unit_slack:
            notes.append(prefix + "weight_resolution_insufficient")
            out.append(e)
            continue
        fits = []
        # expected <= target + gate + slack*(n-1)에서 가능한 개수의 상한을 구한다.
        # 0도 포함해 같은 SKU만으로 설명되는 경우를 빠뜨리지 않는다.
        budget = -e.delta_weight + profile.count_gate - count_unit_slack
        limits = [min(p.stock_qty, max(0, math.floor(budget / (p.unit_weight - count_unit_slack))))
                  for p in (a, b)]
        for na in range(limits[0] + 1):
            for nb in range(limits[1] + 1):
                count = na + nb
                if count and abs(-e.delta_weight - a.unit_weight * na - b.unit_weight * nb) \
                        <= profile.count_gate + count_unit_slack * (count - 1):
                    fits.append((na, nb))
                    if len(fits) > 1:
                        break
            if len(fits) > 1:
                break
        if len(fits) != 1 or not all(fits[0]):
            notes.append(prefix + ("weight_no_fit" if not fits else "count_ambiguous"))
            out.append(e)
            continue
        na, nb = fits[0]
        notes.append(f"zone{e.zone}:freezer_multi_tray_zone_resolved:"
                     f"class{a.class_id}x{na},class{b.class_id}x{nb}")
        out.append(replace(e, judgment=JudgmentResult(
            JudgmentStatus.PARTIAL, (ProductCount(a, na), ProductCount(b, nb)),
            min(c.confidence for c in candidates) * 0.6,
            reason="freezer_multi_tray_zone_resolved:" + e.judgment.reason,
            strategy="freezer_multi_tray_zone_resolved",
        )))
        preserved.add(e.zone)
    return out, preserved


def _negative_interval(e: TriggerEvent) -> tuple[float, float] | None:
    segments = [s for s in e.segments if s.delta_grams < 0]
    if not segments or any(not (math.isfinite(s.start_ts) and math.isfinite(s.end_ts)
                               and s.start_ts <= s.end_ts) for s in segments):
        return None
    return min(s.start_ts for s in segments), max(s.end_ts for s in segments)


def resolve_shared_take_order(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile],
    default: SensorProfile, products: Sequence[ActiveProduct], notes: list[str],
    cfg: CrossZonePenaltyConfig, *, min_confidence: float = 0.8,
) -> tuple[list[TriggerEvent], set[int]]:
    """겹친 영상의 두 SKU 관측 순서와 분리된 하강 순서로 두 층의 청구를 연결한다.

    앞 층 1개·뒤 층 다개 가설을 각각 안정 채널로 검증한다. 뒤 층이 특정 복구
    전략을 먼저 거쳤는지와 무관하게 같은 두 SKU의 뒤바뀐 배정을 함께 고친다.
    두 SKU가 같은 무게대이고 각각 개당 기존 근접 폭(2×gate) 안이어야 한다.
    순서를 무게 시각과 직접 매핑하거나 박스 관측 수를 상품 개수로 세지 않는다.
    """
    if not cfg.enabled:
        return list(events), set()
    by_class = {p.class_id: p for p in products
                if p.class_id > 0 and p.stock_qty > 0
                and math.isfinite(p.unit_weight) and p.unit_weight > 0}
    pairs: list[tuple[int, int, ActiveProduct, ActiveProduct, int]] = []
    floor = product_size_floor(p.unit_weight for p in products)
    significant = [e for e in events
                   if abs(e.delta_weight) >= (
                       profiles.get(e.zone, default).min_trigger_delta_grams
                       or profiles.get(e.zone, default).min_weight_change_grams)]
    for later_i, later in enumerate(events):
        later_profile = profiles.get(later.zone, default)
        later_drop = _single_stable_drop(later, later_profile)
        if (len(later.judgment.products) != 1 or later.judgment.products[0].count < 2
                or later_drop is None):
            continue
        m = later.freezer_movement
        order = m.take_order
        if len(order) != 2 or len(set(order)) != 2:
            continue
        first, last = order
        if (first not in by_class or last not in by_class
                or later.judgment.products[0].product.class_id not in order):
            continue
        product, last_product = by_class[first], by_class[last]
        count = round(later_drop / last_product.unit_weight)
        if (count != later.judgment.products[0].count or not 2 <= count <= last_product.stock_qty
                or abs(later_drop - count * last_product.unit_weight)
                > 2.0 * later_profile.count_gate * count):
            continue
        for earlier_i, earlier in enumerate(events):
            profile = profiles.get(earlier.zone, default)
            drop = _single_stable_drop(earlier, profile)
            em = earlier.freezer_movement
            if (earlier.zone == later.zone or drop is None or em.take_order != order
                    or len(earlier.judgment.products) != 1
                    or earlier.judgment.products[0].product.class_id not in order
                    or earlier.judgment.products[0].count != 1
                    or not windows_mutually_overlap(earlier, later, cfg)):
                continue
            before, after = _negative_interval(earlier), _negative_interval(later)
            if before is None or after is None or before[1] >= after[0]:
                continue
            if (abs(product.unit_weight - last_product.unit_weight)
                    > min(profile.count_gate, later_profile.count_gate)
                    or abs(drop - product.unit_weight) > 2.0 * profile.count_gate):
                continue
            if not all(
                any(c.class_id == cid and _qualified(c, min_confidence)
                    for c in event.vision_candidates)
                for event in (earlier, later) for cid in order
            ) or any({c.class_id for c in movement.take_candidates if c.vote_count >= _SEEN_VOTES}
                     != set(order) for movement in (em, m)):
                continue
            # 반납으로 끝나는 동작이나 같은 층의 다른 상품 크기 동작과 섞지 않는다.
            if any(s.delta_grams >= floor and s.start_ts >= interval[0]
                   for event, interval in ((earlier, before), (later, after))
                   for s in event.segments):
                continue
            if any(other is not earlier and other is not later
                   and other.zone in (earlier.zone, later.zone)
                   and other.ts <= after[1] for other in significant):
                continue
            if (earlier.judgment.products[0].product.class_id == first
                    and later.judgment.products[0].product.class_id == last):
                continue
            pairs.append((earlier_i, later_i, product, last_product, count))
    # 대응이 여럿이면 순서만으로 배정하지 않는다.
    usage = Counter(i for a, b, *_ in pairs for i in (a, b))
    out, preserved = list(events), set()
    for a, b, product, last_product, count in pairs:
        if usage[a] != 1 or usage[b] != 1:
            continue
        for i, p, n in ((a, product, 1), (b, last_product, count)):
            e = events[i]
            candidate = next(c for c in e.vision_candidates if c.class_id == p.class_id)
            out[i] = replace(e, judgment=JudgmentResult(
                JudgmentStatus.PARTIAL, (ProductCount(p, n),), candidate.confidence * 0.6,
                reason="freezer_shared_take_order:" + e.judgment.reason,
                strategy="freezer_shared_take_order",
            ))
            notes.append(f"zone{e.zone}:freezer_shared_take_order:"
                         f"class{p.class_id}x{n}:ordered_zones={events[a].zone},{events[b].zone}")
            preserved.add(e.zone)
    return out, preserved
