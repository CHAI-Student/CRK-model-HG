"""취출 구간의 종류 근거로 여러 음수 채널을 함께 판정한다.

채널당 독립 영상 1위 배정과 CLOSE 수량 스냅 사이의 공통 중재다.
반납/혼합 분해 뒤에 실행하고, 이후 시간순 반납 차감은 그대로 허용한다.
관측 구간 수를 상품 개수로 사용하지 않는다.
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from itertools import product as combinations

from crk_model.core.profiles import SensorProfile
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    TakeWindow,
)
from crk_model.ledger.events import TriggerEvent

_MAX_ITEMS = 12
_MAX_ASSIGNMENTS = 4096


def _independent(classes, windows: Sequence[TakeWindow]) -> bool:
    """서로 다른 종류가 같은 카메라의 분리된 이동 구간에 있어야 한다."""
    for camera in {w.camera for w in windows}:
        choices = [[w for w in windows if w.camera == camera and w.class_id == cid]
                   for cid in sorted(classes)]
        if not all(choices) or math.prod(map(len, choices)) > _MAX_ASSIGNMENTS:
            continue
        for selected in combinations(*choices):
            ordered = sorted(selected, key=lambda w: w.first)
            if all(a.last < b.first for a, b in zip(ordered, ordered[1:], strict=False)):
                return True
    return False


def _fits(actual: float, expected: float, count: int, profile: SensorProfile, slack: float) -> bool:
    return abs(actual - expected) <= profile.count_gate + slack * (count - 1)


def _allocation(e: TriggerEvent, profile: SensorProfile, products: Mapping[int, ActiveProduct],
                windows: Sequence[TakeWindow], slack: float) -> dict[int, int] | None:
    m = e.freezer_movement
    assert m is not None
    small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
    channels = [(a, b) for a, b in zip(m.channel_deltas, m.stable_channel_deltas, strict=True)
                if abs(a) >= small]
    choices = []
    for a, b in channels:
        choices.append([(cid, n) for cid, p in products.items()
                        for n in range(1, min(p.stock_qty, _MAX_ITEMS) + 1)
                        if _fits(-a, p.unit_weight * n, n, profile, slack)
                        and _fits(-b, p.unit_weight * n, n, profile, slack)])
    solutions = set()
    if all(choices):
        if math.prod(map(len, choices)) > _MAX_ASSIGNMENTS:
            return None
        for assignment in combinations(*choices):
            counts = Counter()
            for cid, n in assignment:
                counts[cid] += n
            if (sum(counts.values()) > _MAX_ITEMS
                    or any(n > products[cid].stock_qty for cid, n in counts.items())):
                continue
            expected = sum(products[cid].unit_weight * n for cid, n in counts.items())
            if (not _fits(-e.delta_weight, expected, sum(counts.values()), profile, slack)
                    or not _fits(-sum(m.stable_channel_deltas), expected,
                                 sum(counts.values()), profile, slack)):
                continue
            if len(counts) >= 2 and _independent(counts, windows):
                solutions.add(tuple(sorted(counts.items())))
        # 같은 종류 반복보다 분리된 종류 근거를 설명하는 배정을 우선한다. 동률은 보류.
        if solutions:
            coverage = max(len(s) for s in solutions)
            solutions = {s for s in solutions if len(s) == coverage}
    else:
        # 개별 채널이 맞지 않을 때만 층 합계를 검증한다. 무게로 후보를 솎지 않는다.
        if not 2 <= len(products) <= 4 or not _independent(products, windows):
            return None
        ids = sorted(products)
        ranges = [range(1, min(products[cid].stock_qty, _MAX_ITEMS) + 1) for cid in ids]
        if math.prod(map(len, ranges)) > _MAX_ASSIGNMENTS:
            return None
        for ns in combinations(*ranges):
            count = sum(ns)
            expected = sum(products[cid].unit_weight * n for cid, n in zip(ids, ns, strict=True))
            if (count <= _MAX_ITEMS and _fits(-e.delta_weight, expected, count, profile, slack)
                    and _fits(-sum(m.stable_channel_deltas), expected, count, profile, slack)):
                solutions.add(tuple(zip(ids, ns, strict=True)))
    return dict(next(iter(solutions))) if len(solutions) == 1 else None


def resolve_take_windows(
    events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile],
    default: SensorProfile, products: Sequence[ActiveProduct], notes: list[str], *,
    count_unit_slack: float = 5.0,
) -> tuple[list[TriggerEvent], set[int]]:
    """새 이동 근거가 없는 구 기록·냉장·반납·혼합 합성 이벤트는 기존 경로 유지."""
    by_class = {p.class_id: p for p in products if p.class_id > 0 and p.stock_qty > 0
                and math.isfinite(p.unit_weight) and p.unit_weight > 0}
    out, preserved = [], set()
    for e in events:
        prof = profiles.get(e.zone, default)
        m = e.freezer_movement
        small = prof.min_trigger_delta_grams or prof.min_weight_change_grams
        if (prof.weight_is_discriminative or e.status != "ok" or e.delta_weight >= 0
                or not math.isfinite(e.delta_weight) or e.freezer_return is not None
                or m is None or not m.stabilized or not m.take_windows
                or e.judgment.status not in (JudgmentStatus.COMPLETE, JudgmentStatus.PARTIAL,
                                              JudgmentStatus.NO_DETECTION)
                or not 2 <= len(m.channel_deltas) <= 4
                or len(m.channel_deltas) != len(m.stable_channel_deltas)
                or not all(math.isfinite(d) for d in (*m.channel_deltas, *m.stable_channel_deltas))
                or sum(d <= -small for d in m.channel_deltas) < 2
                or any(d >= small for d in (*m.channel_deltas, *m.stable_channel_deltas))
                or any(abs(a - b) > prof.count_gate for a, b in
                       zip(m.channel_deltas, m.stable_channel_deltas, strict=True))
                or abs(sum(m.channel_deltas) - e.delta_weight) > prof.count_gate
                or abs(sum(m.stable_channel_deltas) - e.delta_weight) > prof.count_gate):
            out.append(e)
            continue
        # 반납 대상인 이전 취출 이력이 있으면 혼합 가능성을 새 구매로 덮지 않는다.
        prior = {pc.product.class_id for other in events if other.ts < e.ts
                 for pc in other.judgment.products}
        if (prior & {c.class_id for c in m.return_candidates if c.vote_count >= 3}
                and any(s.delta_grams >= small for s in e.segments)):
            out.append(e)
            continue
        candidates = {c.class_id: c for c in e.vision_candidates
                      if c.vote_count >= 2 and math.isfinite(c.confidence) and c.confidence > 0}
        windows = [w for w in m.take_windows if w.class_id in candidates
                   and w.class_id in by_class and w.votes >= 2 and w.observations >= 3
                   and w.first >= 0 and w.last > w.first
                   and math.isfinite(w.confidence) and 0 < w.confidence <= 1]
        pool = {w.class_id: by_class[w.class_id] for w in windows}
        if not pool or len(pool) > 6:
            out.append(e)
            continue
        allocation = _allocation(e, prof, pool, windows, count_unit_slack)
        reason = "freezer_take_window_allocation"
        if allocation is None and not e.judgment.products:
            # 두 PARTIAL이 충돌해도 새 취출 관측이 충분한 종류까지 모두 지우지 않는다.
            # 확인된 종류 한 개만 남기고 설명되지 않은 감소는 review로 남긴다.
            ranked = sorted(e.vision_candidates, key=lambda c: (-c.vote_count, -c.confidence))
            top = ranked[0] if ranked else None
            # 다른 층에서 같은 영상의 1위가 이미 취출된 경우, 이 층의 양쪽
            # 카메라가 본 별도 취출과 안정된 층 무게가 유일하게 맞는지 확인한다.
            # 채널 각각의 작은 오차가 아니라 원래 층 전체 측정을 그대로 쓴다.
            if (top is not None and e.judgment.reason.count("vision_first_identity_partial") >= 2
                    and any(other.session_id == e.session_id and other.zone != e.zone
                            and other.status == "ok"
                            and other.judgment.status is JudgmentStatus.COMPLETE
                            and any(pc.product.class_id == top.class_id
                                    for pc in other.judgment.products)
                            and abs(other.ts - e.ts) <= 1.0 for other in events)):
                directional = {c.class_id for c in m.take_candidates if c.vote_count >= 3}
                supported = []
                for c in ranked[1:]:
                    if (c.class_id not in pool or c.class_id not in directional
                            or c.vote_count < 3 or c.head_votes or not math.isfinite(c.confidence)
                            or c.confidence < .8
                            or abs(-e.delta_weight - pool[c.class_id].unit_weight)
                            > 2 * prof.count_gate):
                        continue
                    cameras = {w.camera for w in windows if w.class_id == c.class_id
                               and w.votes >= 3}
                    if len(cameras) >= 2:
                        supported.append(c.class_id)
                if len(supported) == 1:
                    allocation = {supported[0]: 1}
                    reason = "freezer_take_window_other_zone_identity"
            if (e.judgment.reason.count("vision_first_identity_partial") >= 2
                    and allocation is None
                    and not any(other.zone == e.zone and other.ts < e.ts
                                and abs(other.delta_weight) >= small for other in events)
                    and top is not None and top.class_id in pool and top.vote_count >= 3
                    and (len(ranked) == 1 or top.vote_count > ranked[1].vote_count)
                    and any(w.class_id == top.class_id and w.votes >= 3 for w in windows)
                    and -e.delta_weight >= pool[top.class_id].unit_weight - prof.count_gate):
                allocation = {top.class_id: 1}
                reason = "freezer_take_identity_minimum"
        if allocation is None:
            out.append(e)
            continue
        existing = {pc.product.class_id: pc.count for pc in e.judgment.products}
        if allocation == existing:
            out.append(e)
            continue
        counts = tuple(ProductCount(pool[cid], n) for cid, n in sorted(allocation.items()))
        out.append(replace(e, judgment=JudgmentResult(
            JudgmentStatus.PARTIAL, counts,
            min(candidates[cid].confidence for cid in allocation) * 0.6,
            reason=reason, strategy=reason,
        )))
        preserved.add(e.zone)
        notes.append(f"zone{e.zone}:{reason}:" + ",".join(
            f"class{cid}x{n}" for cid, n in sorted(allocation.items())))
    return out, preserved
