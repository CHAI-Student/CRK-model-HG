"""close-time 단일 글로벌 정산기 (D5, L6, QA Q6·Q7).

반품 복구 3계층 + freezer close resolver(4층)를 하나의 정산기로 통합.
냉장 매칭 우선순위: 동존 즉시 > net-delta > 교차존.
냉동 교차존 반납은 시간순 취출 이력과 먼저 매칭하고, 이동량을 net에 보정한다.

불변식:
- I11: finalize 멱등 — 같은 session_id는 항상 같은 결과 객체.
- I14: 반품 정산이 존별 count를 음수로 만들 수 없음 (환수 > 청구 금지).
- I13: 에러 trigger 존재 시 무성 확정 금지 — ErrorSessionPolicy로만 처리.
- I3: freezer close 재solve도 개수 게이트 통과 필수, 실패 시 증분 결과 유지.
- I8: 모든 보정은 notes에 사유 코드로 기록.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence

from crk_model.core.policy import ErrorSessionPolicy
from crk_model.core.profiles import (
    REFRIGERATOR,
    SensorProfile,
    product_size_floor,
    return_tolerance,
)
from crk_model.core.types import (
    ActiveProduct,
    FinalizedSettlement,
    InterimSummary,
    JudgmentStatus,
    ProductCount,
    ZoneBasket,
)
from crk_model.judgment.router import JudgmentRouter
from crk_model.ledger.cross_zone import (
    CrossZonePenaltyConfig,
    apply_cross_zone_penalty,
)
from crk_model.ledger.events import EventLog, TriggerEvent
from crk_model.ledger.freezer_carried_out import (
    adopt_carried_out_identity,
    ghost_exempt_classes,
)
from crk_model.ledger.freezer_carried_over import suppress_carried_over_partials
from crk_model.ledger.freezer_channel_load import fold_channel_load
from crk_model.ledger.freezer_close_checks import (
    channel_verified_complete,
    fold_contact_release,
    masked_movement_zones,
    recover_partial_count,
    split_tray_movements,
    suppress_partial_fingerprint_duplicates,
    suppress_unsupported_multi_counts,
)
from crk_model.ledger.freezer_episode import (
    fold_initial_load,
    fold_unmatched_tray_load,
    is_return_boundary,
    recover_unbilled_take,
)
from crk_model.ledger.freezer_movements import resolve_mixed_movements
from crk_model.ledger.freezer_returns import (
    ReturnMatch,
    TakeLot,
    UnbilledTake,
    cancel_unbilled_take,
    consume_take,
    match_movement_return,
    match_same_floor_return,
    match_same_floor_take_bundle,
    match_session_weight_return,
    match_two_visible_returns,
    record_take_measured,
)
from crk_model.ledger.freezer_round_trip import (
    fold_interleaved_channel_round_trip,
    fold_same_floor_round_trips,
)
from crk_model.ledger.freezer_take_windows import resolve_take_windows
from crk_model.ledger.freezer_vision_identity import (
    channel_supported_partial,
    preserve_take_identity,
    recover_carried_take_identity,
    recover_return_supported_take,
    recover_take_supported_combo,
    recover_unassigned_trays,
    resolve_shared_take_order,
)
from crk_model.ledger.ghost_ledger import (
    GhostLedgerConfig,
    apply_ghost_demotion,
    detect_ghosts,
    weight_backed_zones,
)
from crk_model.ledger.pending_weights import reconcile_pending_weights


class _Basket:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.products: dict[str, ActiveProduct] = {}

    def add(self, product: ActiveProduct, count: int = 1) -> None:
        self.products[product.product_id] = product
        self.counts[product.product_id] = self.counts.get(product.product_id, 0) + count

    def remove_one(self, product_id: str) -> bool:
        if self.counts.get(product_id, 0) <= 0:
            return False  # I14: 음수 금지
        self.counts[product_id] -= 1
        return True

    def set_count(self, product_id: str, count: int) -> None:
        assert count >= 0  # I14
        self.counts[product_id] = count

    def weight(self) -> float:
        return sum(self.products[pid].unit_weight * c for pid, c in self.counts.items())

    def items(self) -> list[tuple[ActiveProduct, int]]:
        return [(self.products[pid], c) for pid, c in self.counts.items() if c > 0]

    def to_zone(
        self,
        zone: int,
        weight_delta: float = 0.0,
        trigger_count: int = 0,
        notes: tuple[str, ...] = (),
        confidence: float = 0.0,
        status: str = JudgmentStatus.COMPLETE.value,
    ) -> ZoneBasket:
        return ZoneBasket(
            zone=zone,
            products=tuple(
                ProductCount(p, c)
                for p, c in sorted(self.items(), key=lambda t: t[0].product_id)
            ),
            weight_delta=weight_delta,
            trigger_count=trigger_count,
            notes=notes,
            confidence=confidence,
            status=status,
        )


def _ok_events(events: Iterable[TriggerEvent]) -> list[TriggerEvent]:
    return [
        e
        for e in events
        if e.status == "ok" and e.judgment.status is not JudgmentStatus.ERROR
    ]


def _profile(
    profiles: Mapping[int, SensorProfile],
    zone: int,
    default: SensorProfile = REFRIGERATOR,
) -> SensorProfile:
    # zone 미지정 시 폴백 — MODEL__MACHINE__CABINET_TYPE 이식: 판정(pipeline)과
    # 정산(settle)의 tolerance/count gate 단일 소스 원칙을 지키기 위해 호출측
    # (ModelService → CloseSettler/MultiZoneGateway)이 기기 단위 기본 프로파일을
    # 주입한다. 기본값 REFRIGERATOR는 기존 동작과의 하위호환.
    return profiles.get(zone, default)


def _event_end_ts(event: TriggerEvent) -> float:
    return max((event.ts, *event.change_timestamps,
                *(s.end_ts for s in event.segments)))


def _notes_for_zone(notes: Sequence[str], zone: int) -> tuple[str, ...]:
    """OPS 로그용 근사 매칭: note 문자열이 `zone{N}:` 또는 `zone{N}->`로 시작하는
    패턴에 걸리는 것만 해당 zone에 귀속시킨다. `zone{N}` 뒤에 경계 구분자
    (`:` 또는 `->`)까지 확인해 zone=1이 zone=11에 오매칭되지 않게 한다.
    cross_zone_return(`zone{origin}->zone{dest}:...`)은 origin(반품 시작 zone)
    표기가 항상 문자열 맨 앞에 오므로, 이 매칭 방식은 origin 쪽에만 귀속시킨다
    (도착 zone 쪽 완전 매칭은 하지 않음 — 근사 처리, 최종 보고에 근거 명시)."""
    pattern = re.compile(rf"zone{zone}(?::|->)")
    return tuple(n for n in notes if pattern.search(n))


# 냉동 "청구 없이 빠진 무게" 문턱 (2026-11-25). 파일럿 최소 순 delta
# (FREEZER.min_trigger_delta_grams=50g)와 같은 값 — 이 미만은 비전도 돌리지 않는
# 흔들림이라 무시한다. 프로파일에 값이 없으면 같은 50g.
_UNBILLED_DROP_DEFAULT_G = 50.0


def _unbilled_drop_threshold(prof: SensorProfile) -> float:
    return prof.min_trigger_delta_grams or _UNBILLED_DROP_DEFAULT_G


def _unbilled_weight_drop(
    zone: int,
    events: Sequence[TriggerEvent],
    basket: _Basket | None,
    prof: SensorProfile,
    net_adjustment: float,
) -> float | None:
    """청구 없이 빠진 무게(g). 냉동 한정, 해당 없으면 None.

    문턱(50g) 이상 빠졌는데 청구 상품이 없는 판정(상품 없는 PARTIAL·NO_DETECTION)이
    있고, 반납·층간 이동까지 반영한 층 순변화가 청구 무게보다 문턱 이상 더 빠졌을 때만
    값을 돌려준다. 같은 층 반납으로 순변화가 문턱 안에 들어오면 무시한다."""
    if prof.weight_is_discriminative:
        return None
    threshold = _unbilled_drop_threshold(prof)
    zone_events = [e for e in events if e.zone == zone]
    if not any(e.delta_weight <= -threshold and (
        not e.judgment.products or e.judgment.strategy == "freezer_take_identity_minimum"
    ) for e in zone_events):
        return None
    net = sum(e.delta_weight for e in zone_events) + net_adjustment
    unexplained = -net - (basket.weight() if basket is not None else 0.0)
    return unexplained if unexplained >= threshold else None


def pass_same_zone(
    events: Sequence[TriggerEvent],
    profiles: Mapping[int, SensorProfile],
    default_profile: SensorProfile = REFRIGERATOR,
) -> tuple[dict[int, _Basket], list[tuple[int, float]]]:
    """1층: 동존 즉시 복구 — removal은 판정 품목 축적, return은 무게 매칭 차감."""
    baskets, unmatched, _, _, _ = _pass_returns(events, profiles, default_profile)
    return baskets, unmatched


def _pass_returns(
    events: Sequence[TriggerEvent],
    profiles: Mapping[int, SensorProfile],
    default_profile: SensorProfile,
    *,
    freezer_cross_zone: bool = False,
    notes: list[str] | None = None,
    take_floor: float = float("inf"),
    count_unit_slack: float = 5.0,
    near_factor: float = 2.0,
) -> tuple[dict[int, _Basket], list[tuple[int, float]], dict[int, float], set[int], set[int]]:
    """시간순 반납 매칭. 냉동 이동량은 출발 존에 +, 반납 존에 -로 보존한다.

    보정 net = 관측 net + 타 존으로 반납한 무게 - 타 존에서 반납받은 무게.
    원본 이벤트/보고용 weight_delta는 유지한다. 잠정 집계는 동존만 사용한다.
    """
    baskets: dict[int, _Basket] = defaultdict(_Basket)
    unmatched: list[tuple[int, float]] = []
    net_adjustments: dict[int, float] = defaultdict(float)
    protected: set[int] = set()
    review: set[int] = set()
    take_lots: list[TakeLot] = []
    unbilled: list[UnbilledTake] = []
    for e in sorted(events, key=lambda e: e.ts):
        b = baskets[e.zone]
        prof = _profile(profiles, e.zone, default_profile)
        tol = return_tolerance(prof)  # 냉동 25g (2026-11-26), 그 외 tolerance_grams
        if (e.freezer_return is not None and e.delta_weight > 0
                and not prof.weight_is_discriminative):
            eligible = [lot for lot in take_lots
                        if freezer_cross_zone or lot.zone == e.zone]
            matched = match_movement_return(
                e.freezer_return, e.delta_weight, e.zone, eligible, tol,
                e.freezer_movement, prof.min_trigger_delta_grams,
            )
            allocation, reason = matched.allocation, matched.reason
            # 다른 상품이 섞였을 수 있는 큰 취출에서 등록 무게를 대신 쓴 경우,
            # 정체성 없는 동시 취출·반납의 방향 후보만으로 그 상품을 차감하지 않는다.
            # split 이전 이벤트와 시간·층을 맞춰 일반적인 단독 반납은 그대로 둔다.
            uncertain_split = (
                allocation and any(lot.estimated_from_large_drop for lot, _ in allocation)
                and e.judgment.reason == "freezer_tray_split_return"
                and any(other.zone == e.zone and other.session_id == e.session_id
                        and math.isclose(e.ts - other.ts, 0.001, abs_tol=1e-5)
                        and other.judgment.reason.startswith("freezer_tray_split_take:")
                        and not other.judgment.products for other in events)
            )
            if uncertain_split:
                affected = {z for z in baskets
                            if not _profile(profiles, z, default_profile).weight_is_discriminative}
                affected.add(e.zone)
                protected.update(affected)
                review.update(affected)
                if notes is not None:
                    notes.append(f"zone{e.zone}:freezer_return_unresolved:"
                                 "estimated_take_mixed_movement")
                continue
            if not allocation and reason in {
                "ambiguous_identity", "weight_mismatch", "no_prior_take",
            }:
                bundle = match_same_floor_take_bundle(
                    e, events, eligible, tol,
                    prof.min_trigger_delta_grams or prof.min_weight_change_grams,
                    take_gate=prof.count_gate, count_unit_slack=count_unit_slack,
                    near_factor=near_factor,
                )
                if bundle is not None:
                    matched = bundle
                    allocation, reason = matched.allocation, matched.reason
                    review.add(e.zone)
                    if notes is not None:
                        notes.append(f"zone{e.zone}:freezer_return_take_bundle")
            if not allocation and reason in {"ambiguous_identity", "weight_mismatch"}:
                pair = match_two_visible_returns(e, eligible, tol)
                if pair is not None:
                    matched = pair
                    allocation, reason = pair.allocation, pair.reason
                    review.add(e.zone)
                    review.update(lot.zone for lot, _ in allocation)
                    if notes is not None:
                        notes.append(f"zone{e.zone}:freezer_return_two_visible")
                        if pair.reason.endswith("_alternate"):
                            notes.append(f"zone{e.zone}:freezer_return_overlap_alternate")
            if matched.measurement.startswith("stable_"):
                if notes is not None:
                    notes.append(
                        f"zone{e.zone}:freezer_return_measurement:method=stable_endpoints:"
                        f"return={matched.return_weight:.1f}g:total={e.delta_weight:+.1f}g"
                    )
                if abs(e.delta_weight - matched.return_weight) > 1e-6:
                    review.add(e.zone)
            if not allocation:
                # 2026-11-25 같은 층 반납 보완 — 비전이 반납 SKU를 정하지 못했을 때
                # (a) 같은 층 취출 중 실측 무게가 맞는 SKU가 하나뿐이면 그 SKU로 차감,
                # 11-30: weight_mismatch도 반증된 반납 후보를 제외하고, 이번 영상에서
                # 관측된 같은 층의 다른 SKU가 유일하게 맞으면 보완한다(ses-51).
                # (b) 아니면 같은 층의 미청구 취출과 무게가 같을 때 서로 상쇄한다.
                same_floor = match_same_floor_return(
                    e.freezer_return, e.delta_weight, e.zone, take_lots, tol, reason,
                    {c.class_id for c in e.vision_candidates if c.vote_count >= 3},
                )
                if same_floor:
                    if reason == "weight_mismatch":
                        review.add(e.zone)
                    if notes is not None:
                        notes.append(
                            f"zone{e.zone}:freezer_return_same_floor_weight:vision={reason}"
                        )
                    matched = ReturnMatch(
                        same_floor, "matched_same_floor_weight", e.delta_weight,
                        sum(lot.unit_weight * n for lot, n in same_floor), "bocpd_total",
                    )
                    allocation, reason = matched.allocation, matched.reason
                elif e.freezer_return.stabilized and (cancelled := cancel_unbilled_take(
                    unbilled, e.zone, e.delta_weight, prof.count_gate,
                )):
                    if notes is not None:
                        notes.append(
                            f"zone{e.zone}:freezer_unbilled_take_returned:"
                            f"take=-{cancelled.weight:.1f}g:return={e.delta_weight:+.1f}g:"
                            f"vision={reason}"
                        )
                    continue
                elif session_fit := match_session_weight_return(
                    e.freezer_return, e.delta_weight, e.zone, take_lots, tol, reason,
                    {c.class_id for c in (*e.vision_candidates, *e.freezer_return.candidates)
                     if c.vote_count >= 3},
                ):
                    # ⑤ 2026-11-26: 비전 반납 SKU가 세션 취출 이력에 없거나(no_prior_take)
                    # 정하지 못했으면(ambiguous_identity), 모든 층 취출 이력 중 무게가 맞는
                    # SKU가 하나뿐이고 영상에 관측됐을 때 그 SKU로 차감한다. 무게가 고른
                    # 연결이므로 반납·출발 층 모두 review로 올린다.
                    if notes is not None:
                        notes.append(
                            f"zone{e.zone}:freezer_return_session_weight:vision={reason}"
                        )
                    review.add(e.zone)
                    review.update(lot.zone for lot, _ in session_fit)
                    matched = ReturnMatch(
                        session_fit, "matched_session_weight", e.delta_weight,
                        sum(lot.unit_weight * n for lot, n in session_fit), "bocpd_total",
                    )
                    allocation, reason = matched.allocation, matched.reason
            if not allocation:
                affected = {z for z in baskets
                            if not _profile(profiles, z, default_profile).weight_is_discriminative}
                protected.update(affected)
                review.update(affected)
                if notes is not None:
                    notes.append(f"zone{e.zone}:freezer_return_unresolved:{reason}")
                    if reason == "weight_mismatch":
                        visible = {c.class_id for c in e.freezer_return.candidates}
                        weights = ",".join(
                            f"class{lot.product.class_id}={matched.unit_weight(lot):.1f}gx"
                            f"{lot.remaining}"
                            for lot in eligible if lot.remaining > 0
                            and lot.product.class_id in visible
                        )
                        notes.append(
                            f"zone{e.zone}:freezer_return_weights:"
                            f"return={matched.return_weight:.1f}g:takes={weights or 'none'}"
                        )
                # 비전 미확정 반납을 뒤의 무게 매칭/net 보정이 다른 SKU로 대신 차감하지 않는다.
                continue
            expected = matched.expected_weight
            matched_delta = matched.return_weight
            if reason.startswith("matched_channel"):
                review.add(e.zone)
                if notes is not None:
                    notes.append(
                        f"zone{e.zone}:freezer_return_channel_residual:"
                        f"{e.delta_weight - matched_delta:+.1f}g:total={e.delta_weight:+.1f}g"
                    )
            if "unique_refit" in reason:
                review.add(e.zone)
                if notes is not None:
                    notes.append(f"zone{e.zone}:freezer_return_unique_refit")
            protected.add(e.zone)
            for lot, count in allocation:
                take_weight = matched.unit_weight(lot) * count
                for _ in range(count):
                    baskets[lot.zone].remove_one(lot.product.product_id)
                lot.remaining -= count
                protected.add(lot.zone)
                if lot.zone != e.zone:
                    moved = matched_delta * (take_weight / expected)
                    net_adjustments[lot.zone] += moved
                    net_adjustments[e.zone] -= moved
                if notes is not None:
                    notes.append(
                        f"zone{lot.zone}:freezer_vision_return:from_zone{e.zone}:"
                        f"{lot.product.product_id}-{count}:"
                        f"take={take_weight:.1f}g:return={matched_delta:.1f}g"
                    )
            continue
        if e.delta_weight < 0:
            for pc in e.judgment.products:
                b.add(pc.product, pc.count)
            if not prof.weight_is_discriminative:
                record_take_measured(
                    take_lots, e.zone, e.delta_weight, e.judgment.products,
                    e.freezer_movement, prof.count_gate, count_unit_slack, take_floor,
                    e.segments,
                )
                if (not e.judgment.products
                        and -e.delta_weight >= _unbilled_drop_threshold(prof)):
                    unbilled.append(UnbilledTake(e.zone, -e.delta_weight))
        elif e.delta_weight > 0:
            if _match_return(b, e.delta_weight, tol, take_lots=take_lots, zone=e.zone):
                continue
            # 무게 반납(영상 증거 없는 기록): 같은 층 청구 상품과 안 맞으면, 다른 층
            # 상품을 찾기 전에 같은 층 미청구 취출과의 상쇄를 먼저 본다 (2026-11-25).
            if not prof.weight_is_discriminative and (cancelled := cancel_unbilled_take(
                unbilled, e.zone, e.delta_weight, prof.count_gate,
            )):
                if notes is not None:
                    notes.append(
                        f"zone{e.zone}:freezer_unbilled_take_returned:"
                        f"take=-{cancelled.weight:.1f}g:return={e.delta_weight:+.1f}g:"
                        "vision=none"
                    )
                continue
            if freezer_cross_zone and not prof.weight_is_discriminative:
                matched = False
                for origin, origin_basket in baskets.items():
                    origin_prof = _profile(profiles, origin, default_profile)
                    if origin == e.zone or origin_prof.weight_is_discriminative:
                        continue
                    products = _return_products(
                        origin_basket, e.delta_weight, origin_prof.tolerance_grams
                    )
                    if not products:
                        continue
                    for product in products:
                        origin_basket.remove_one(product.product_id)
                        consume_take(take_lots, origin, product.product_id, 1)
                        if notes is not None:
                            notes.append(
                                f"cross_zone_return:zone{e.zone}->zone{origin}:"
                                f"{product.product_id}-1"
                            )
                    net_adjustments[origin] += e.delta_weight
                    net_adjustments[e.zone] -= e.delta_weight
                    matched = True
                    break
                if matched:
                    continue
            unmatched.append((e.zone, e.delta_weight))
    return baskets, unmatched, dict(net_adjustments), protected, review


def _match_return(
    b: _Basket, ret_weight: float, tol: float,
    *, take_lots: Sequence[TakeLot] = (), zone: int = 0,
) -> bool:
    products = _return_products(b, ret_weight, tol)
    for product in products:
        b.remove_one(product.product_id)
        consume_take(take_lots, zone, product.product_id, 1)
    return bool(products)


def _return_products(b: _Basket, ret_weight: float, tol: float) -> tuple[ActiveProduct, ...]:
    for p, _c in b.items():
        if abs(ret_weight - p.unit_weight) <= tol:
            return (p,)
    items = b.items()
    for i, (p1, c1) in enumerate(items):
        for j, (p2, _c2) in enumerate(items):
            if j < i or (i == j and c1 < 2):
                continue
            if abs(ret_weight - (p1.unit_weight + p2.unit_weight)) <= tol:
                return (p1, p2)
    return ()


# 결제 status 3단계(2026-10) 중 "완전"과 "불완전(PARTIAL)" 사이의 중간 등급 —
# 판정은 COMPLETE지만 근거가 애매했던 경우. JudgmentStatus 멤버가 아니라
# 결제 보고 전용 값이라 별도 상수로 둔다(판정 로직 어디에서도 이 문자열로
# 분기하지 않는다 — Node로 나가는 zones[].status 표기 전용).
PAYMENT_STATUS_REVIEW = "review"


def _fmt_combo(combo: Iterable[tuple[ActiveProduct, int]]) -> str:
    return ",".join(f"{prod.product_id}={n}" for prod, n in combo)


def _is_ambiguous_complete(e: TriggerEvent, margin: float) -> bool:
    """COMPLETE로 채택되었어도 채택 후보와 다음 경쟁 후보의 confidence 차이가
    margin 미만(사실상 동률)이면 "1단계부터 명확히 일치"한 것이 아니다 — 결제
    status를 complete로 내보내기엔 근거가 약하다는 신호(zone_status가 이 정보를
    반영한다). 판정(judgment.products/개수)은 그대로 두고 보고만 내린다."""
    adopted_ids = {pc.product.class_id for pc in e.judgment.products}
    if not adopted_ids:
        return False
    adopted_conf = max(
        (c.confidence for c in e.vision_candidates if c.class_id in adopted_ids),
        default=None,
    )
    runner_up_conf = max(
        (c.confidence for c in e.vision_candidates if c.class_id not in adopted_ids),
        default=None,
    )
    if adopted_conf is None or runner_up_conf is None:
        return False  # 경쟁 후보 자체가 없으면 동률을 판단할 근거가 없다
    return adopted_conf - runner_up_conf < margin


class CloseSettler:
    def __init__(
        self,
        error_policy: ErrorSessionPolicy = ErrorSessionPolicy.BLOCK_PAYMENT,
        default_profile: SensorProfile = REFRIGERATOR,
        *,
        cross_zone: CrossZonePenaltyConfig | None = None,
        ghost: GhostLedgerConfig | None = None,
        # 세션 고스트 원장 (0723 이슈 #17 P1, ledger/ghost_ledger.py) —
        # 기본 shadow (검출·시뮬레이션 notes만). active 승격은 라벨 실측 후.
        # 교차존 재판정(④~⑥)은 allowlist가 필요하다 — ModelService가 세션
        # 스냅샷 provider(ActiveProductStore)를 주입한다. None이면 페널티
        # 패스 비활성 (기존 테스트/직접 생성 하위호환).
        active_products_provider: Callable[[], Sequence[ActiveProduct]] | None = None,
        router: JudgmentRouter | None = None,
        count_unit_slack: float | None = None,
        # 냉동 close 재solve의 개수당 게이트 가산(g) — 판정층 gate_n과 동일
        # 원칙 (설계 3a, docs/devdoc/design/0722_issue16_arbitration_design.md). I3 게이트를
        # 쓰는 두 지점(판정·정산)이 같은 산식을 유지해야 한다. 0 = flat 게이트.
        vision_combo: bool = True,
        # 0723 이슈 #17: 단일 종 ×N 스냅(N≥2)·게이트 실패 시, 존의 자격 표를
        # 받은 2종 조합이 게이트 안에서 delta를 설명하면 조합을 우선한다
        # ("무게=거부권, 선택=vision" — 0722 중재 설계와 같은 원칙).
        # MODEL__CLOSE__VISION_COMBO=0으로 비활성.
        combo_min_vote_ratio: float = 0.5,
        combo_min_conf: float = 0.8,
        # 12차 실사고 4건(ses-11 13x2→13+24, ses-3 3x4→3x3+30x3, ses-5 z1/z3):
        # 콤보 소수 클래스의 자격이 표 3개뿐이라, 이동 상품의 오분류 플리커
        # (7~9표, conf .45~.73)가 정상 ×N 스냅을 2종 조합으로 쪼갰다. 실존
        # 증거 하한: top 대비 득표율 ≥ ratio "또는" conf ≥ min_conf — 많이
        # 보였거나 확실하게 보였거나. 보호 케이스(3+44 실사고 7회)의 c3은
        # 8/14표(57%) 혹은 conf .89로 통과한다. ratio=0으로 비활성.
        combo_session_guard: bool = True,
        # 세션 관측 증거 기반 콤보 자격 제외 (배치 사전정보(planogram)가 아니라
        # 이 세션에서 관측된 증거만 쓴다): ① ghost_ledger가 유령으로 판명한
        # 클래스, ② 다른 존의
        # 무게 뒷받침 과금이 이미 설명한 클래스(동시 멀티존 취출의 공유 영상
        # 표 유입 차단 — 12차 ses-5: z3에서 과금된 27이 z1 콤보에 유입),
        # ④ 이 존의 COMPLETE 판정이 보고도 기각한 "과금 클래스 이상 득표"
        # 클래스(13차 ses-20: c13 28표 기각 후 23x4 확정을 콤보가 뒤집음;
        # 14차 ses-1: c13 137표·c30 48표를 기각하고 c3 27표를 고른 중재를
        # 콤보가 3x3+30x3으로 뒤집음 — 강한 증거의 오염 클래스는 ③ 실존
        # 하한을 통과하므로 이 규칙이 방어선. 콤보가 추가할 수 있는 건
        # 과금 클래스보다 표가 적은 진짜 소수 클래스뿐).
        # 알려진 트레이드오프: 같은 클래스를 두 존에서 동시에 집는 세션에서
        # 한쪽 판정이 그 클래스를 놓치면 콤보 구제도 막힌다 — 실패 방향은
        # "비전 판정 유지"라 안전.
        combo_override_max_conf: float = 0.92,
        # ⑤ (14차 ses-2): 게이트 안 스냅을 콤보가 뒤집으려면 존 판정
        # (COMPLETE) conf가 이 값 미만이어야 한다. 실측 오버라이드 오답
        # 6건은 전부 conf 0.96~1.0, 보호 케이스는 0.9/0.72. >1로 설정하면
        # 규칙 비활성. MODEL__CLOSE__COMBO_OVERRIDE_MAX_CONF.
        # 결제 status 모호성 판별 (2026-10): COMPLETE로 채택된 후보와
        # 다음 경쟁 후보의 confidence 차이가 이 값 미만(사실상 동률)이면,
        # 판정은 COMPLETE로 유지하되 Node로 나가는 zone status만 불완전
        # 결제(partial)로 내린다 (ses-24 zone1 freezer_vision_first_single
        # conf=0.72 vs runner_up class66 conf=0.72 사실상 동률이 "complete"로
        # 나가던 문제). MODEL__CLOSE__AMBIGUOUS_RUNNER_UP_MARGIN.
        ambiguous_runner_up_margin: float = 0.03,
    ):
        self.error_policy = error_policy
        # zone이 profiles dict에 없을 때의 폴백 프로파일 (cabinet_type 이식) —
        # ModelService가 기기 단위 기본 프로파일을 주입한다. 기본값은 기존
        # 동작(REFRIGERATOR)과 동일한 하위호환.
        self.default_profile = default_profile
        self.cross_zone = cross_zone or CrossZonePenaltyConfig()
        self.ghost = ghost or GhostLedgerConfig()
        self._products_provider = active_products_provider
        self.router = router or JudgmentRouter(
            count_unit_slack=5.0 if count_unit_slack is None else count_unit_slack)
        if count_unit_slack is not None and count_unit_slack != self.router.count_unit_slack:
            raise ValueError("CLOSE and judgment must use the same count_unit_slack")
        self.count_unit_slack = self.router.count_unit_slack
        self.vision_combo = vision_combo
        self.combo_min_vote_ratio = combo_min_vote_ratio
        self.combo_min_conf = combo_min_conf
        self.combo_session_guard = combo_session_guard
        self.combo_override_max_conf = combo_override_max_conf
        self.ambiguous_runner_up_margin = ambiguous_runner_up_margin
        self._finalized: dict[str, FinalizedSettlement] = {}

    def settle(
        self,
        session_id: str,
        events: Sequence[TriggerEvent],
        profiles: Mapping[int, SensorProfile],
        event_log: EventLog | None = None,
    ) -> FinalizedSettlement:
        if session_id in self._finalized:
            return self._finalized[session_id]  # I11: 멱등

        notes: list[str] = []
        ok = _ok_events(events)
        # 보호 범위는 보정한 이벤트의 끝까지다. 이후 독립 취출까지 층 전체를
        # 잠그지 않으며, 앞선 보정/반납 수량은 마지막 재solve가 바꾸지 않는다.
        preserved_through: dict[int, float] = {}

        def preserve(
            result: tuple[list[TriggerEvent], set[int]],
        ) -> tuple[list[TriggerEvent], set[int]]:
            revised, zones = result
            previous = {(e.zone, e.ts): e for e in ok}
            for e in revised:
                if e.zone in zones and previous.get((e.zone, e.ts)) != e:
                    preserved_through[e.zone] = max(
                        preserved_through.get(e.zone, float("-inf")), _event_end_ts(e))
            return result

        products = tuple(self._products_provider()) if self._products_provider else ()
        ok_ids = {id(e) for e in ok}
        measured_other = [e for e in events if id(e) not in ok_ids]
        ok, pending_review = reconcile_pending_weights(
            ok, profiles, self.default_profile, products, notes, router=self.router,
        )
        # 대기량 제외/관측 중복 보정까지 반영한 측정 합계. 후속 상품 보정과 분리한다.
        measured = [*measured_other, *ok]
        ok, round_trip_zones = preserve(fold_same_floor_round_trips(
            ok, profiles, self.default_profile, notes, self.cross_zone,
        ))
        ok, channel_load_zones = preserve(fold_channel_load(
            ok, profiles, self.default_profile, products, notes, router=self.router,
            cfg=self.cross_zone,
        ))
        ok, initial_load_zones = preserve(fold_initial_load(
            ok, profiles, self.default_profile, products, notes, self.cross_zone,
            router=self.router,
        ))
        ok, vision_identity_zones = preserve(preserve_take_identity(
            ok, profiles, self.default_profile, products, notes,
            count_unit_slack=self.count_unit_slack, min_confidence=self.combo_min_conf,
        ))
        ok, ordered_identity_zones = preserve(resolve_shared_take_order(
            ok, profiles, self.default_profile, products, notes, self.cross_zone,
            min_confidence=self.combo_min_conf,
        ))
        ok, carried_take_zones = preserve(recover_carried_take_identity(
            ok, profiles, self.default_profile, products, notes, self.cross_zone,
        ))
        ok, channel_round_trip_zones = preserve(fold_interleaved_channel_round_trip(
            ok, profiles, self.default_profile, notes,
            count_unit_slack=self.count_unit_slack,
        ))
        # 0723 세션 고스트 원장 — cross_zone보다 먼저: active에서 유령 후보를
        # 강등해 두면 cross_zone 재판정의 채택 후보에서도 밀려난다 (ses-11).
        if self.ghost.mode != "off" and self._products_provider is not None:
            ok = apply_ghost_demotion(
                ok,
                profiles,
                tuple(self._products_provider()),
                self.ghost,
                notes,
                self.default_profile,
                # 에피소드 중복 제거의 오염 창 상수 (이슈 #22 ses-6) — 카메라
                # 계약 상수라 cross_zone.enabled와 무관하게 항상 전달한다.
                window_cfg=self.cross_zone,
                router=self.router,
            )
        # 0711 교차존 비전 오염 페널티 (CLOSE 2차 패스) — 워터마크(F8) 덕분에
        # 이 시점에는 늦게 도착한 연장 병합 이벤트까지 전부 EventLog에 있다.
        # 잠정 판정은 그대로 두고 확정 입력(ok 이벤트의 judgment)만 보정한다.
        if self.cross_zone.enabled and self._products_provider is not None:
            ok = apply_cross_zone_penalty(
                ok,
                profiles,
                tuple(self._products_provider()),
                self.cross_zone,
                notes,
                self.default_profile,
                router=self.router,
            )
        error_zones = sorted(
            {
                e.zone
                for e in events
                if e.status != "ok" or e.judgment.status is JudgmentStatus.ERROR
            }
        )
        ok = sorted(ok, key=lambda e: e.ts)
        # 2026-11-26 냉동 CLOSE 보완 (freezer_close_checks, yoona.md #freezer-20261126).
        # 상품 크기 기준 = 가장 가벼운 등록 상품의 절반 (현재 100g).
        floor = product_size_floor(p.unit_weight for p in products)
        # 2026-11-19 carried-over 억제: 교차존 보정 뒤(어느 과금이 살아남았는지
        # 확정된 뒤), 반납·혼합 분해 전에 앞선 과금 상품을 손에 든 채 열린
        # 층의 무게 불일치 identity partial만 걷어낸다. 11-26: 다른 층에서 이 층
        # 트리거가 열린 동안 꺼낸 상품도 같은 지문으로 본다(floor = 혼합 판단 기준).
        ok = suppress_carried_over_partials(
            ok, profiles, self.default_profile, notes,
            count_unit_slack=self.count_unit_slack,
            floor=floor if products else None,
            near_factor=self.router.freezer_near_factor,
        )
        ok = suppress_partial_fingerprint_duplicates(
            ok, profiles, products, self.default_profile, notes, self.cross_zone,
            count_unit_slack=self.count_unit_slack,
            router=self.router,
        )
        # 여러 채널에 분산된 마지막 반납은 채널 순변화로 먼저 쪼개면 일부가 유실된다.
        # 양끝 안정 구간과 기존 취출 이력이 모두 맞는 경우만 선행 분해한다.
        ok = resolve_mixed_movements(
            ok, profiles, products, self.default_profile, notes,
            count_unit_slack=self.count_unit_slack, router=self.router, before_tray_split=True,
        )
        ok = split_tray_movements(
            ok, profiles, self.default_profile, floor, notes,
            count_unit_slack=self.count_unit_slack,
        )
        ok, tray_load_zones = preserve(fold_unmatched_tray_load(
            ok, profiles, self.default_profile, products, notes, self.cross_zone,
        ))
        ok = resolve_mixed_movements(
            ok, profiles, products, self.default_profile, notes,
            count_unit_slack=self.count_unit_slack,
            router=self.router,
        )
        ok, take_window_zones = preserve(resolve_take_windows(
            ok, profiles, self.default_profile, products, notes,
            count_unit_slack=self.count_unit_slack,
        ))
        ok, unassigned_tray_zones = preserve(recover_unassigned_trays(
            ok, profiles, self.default_profile, products, notes,
            count_unit_slack=self.count_unit_slack, min_confidence=self.combo_min_conf,
        ))
        ok, take_combo_zones = preserve(recover_take_supported_combo(
            ok, profiles, self.default_profile, products, notes,
            count_unit_slack=self.count_unit_slack, min_confidence=self.combo_min_conf,
        ))
        ok = recover_partial_count(ok, profiles, self.default_profile, notes)
        ok, episode_zones = preserve(recover_unbilled_take(
            ok, profiles, self.default_profile, products, notes, self.cross_zone,
            count_unit_slack=self.count_unit_slack,
            near_factor=self.router.freezer_near_factor,
        ))
        ok, folded_review = fold_contact_release(ok, profiles, self.default_profile, floor, notes)
        # 2026-11-26 carried-out 정체성 (freezer_carried_out, yoona.md
        # #freezer-carried-out-20261126): 같은 무게대 두 상품 중 다음 층으로 들려
        # 나간 쪽으로 1개 청구의 정체성을 바꾼다. 반납 매칭이 바뀐 정체성을 보도록
        # 반납 정산 전에 두고, 바꾼 층은 CLOSE 재solve가 무게 스냅으로 되돌리지
        # 않게 보존한다.
        ok, carried_out_zones = preserve(adopt_carried_out_identity(
            ok, profiles, products, self.default_profile, notes,
        ))
        ok, return_take_zones = preserve(recover_return_supported_take(
            ok, profiles, self.default_profile, products, notes,
            count_unit_slack=self.count_unit_slack,
        ))
        ok, unsupported_count_zones = preserve(suppress_unsupported_multi_counts(
            ok, profiles, self.default_profile, notes,
        ))

        baskets, unmatched, net_adjustments, protected, return_review = _pass_returns(
            ok, profiles, self.default_profile, freezer_cross_zone=True, notes=notes,
            take_floor=floor, count_unit_slack=self.count_unit_slack,
            near_factor=self.router.freezer_near_factor,
        )
        return_end = max((_event_end_ts(e) for e in ok if is_return_boundary(
            e, _profile(profiles, e.zone, self.default_profile))), default=float("-inf"))
        for zone in protected:
            preserved_through[zone] = max(preserved_through.get(zone, float("-inf")), return_end)
        protected |= carried_out_zones
        return_review |= folded_review
        return_review |= round_trip_zones | channel_round_trip_zones
        return_review |= pending_review
        masked = masked_movement_zones(ok, profiles, self.default_profile, floor, notes)
        self._pass_net_delta(
            baskets, ok, profiles, unmatched, notes, self.default_profile,
            net_adjustments=net_adjustments,
            protected_zones=protected,
        )
        self._pass_cross_zone(baskets, unmatched, profiles, notes, self.default_profile)
        self._freezer_resolve(
            baskets, ok, profiles, notes, self.default_profile,
            net_adjustments=net_adjustments,
            # 일부 품목만 제거했어도 마지막 무게 콤보가 그 ×n을 다시 만들면 안 된다.
            # 앞선 순변화/반납 차감은 그대로 허용한다.
            protected_zones=(protected | unsupported_count_zones
                             | vision_identity_zones | ordered_identity_zones
                             | unassigned_tray_zones | take_combo_zones | take_window_zones
                             | initial_load_zones | tray_load_zones | episode_zones
                             | channel_load_zones | round_trip_zones
                             | carried_take_zones | return_take_zones | channel_round_trip_zones),
            protected_through=preserved_through,
        )

        # OPS 로그용: basket이 비어 있어도(예: unmatched_return만 있던 zone)
        # 이벤트가 발생했던 zone은 요약에 나와야 한다 — events는 ok+error 전체
        # 원본 파라미터 기준으로 zone 집합을 넓힌다 (error_zones 필터링은 이후).
        all_zones = sorted(set(baskets) | {e.zone for e in events})

        zones = []
        for zone in all_zones:
            # trigger_count는 ok+error 포함 전체 이벤트 수(그 zone에 실제 발생한
            # 트리거 횟수)로 센다 — error_zones는 이미 별도로 추적되므로, zone별
            # trigger_count는 "그 zone에 도달한 전체 이벤트 수"를 나타내는 것이
            # 원본(다이어그램/원본 로그 예시)의 의미에 더 가깝다고 판단.
            zone_events = [e for e in events if e.zone == zone]
            weight_delta = sum(e.delta_weight for e in measured if e.zone == zone)
            trigger_count = len(zone_events)
            # 결제 confidence는 최종 정산 입력(ok)에 남은 실제 상품 판정만
            # 대상으로 zone별 산술평균을 낸다. NO_DETECTION/반품 이벤트의 0.0이
            # 결제 상품 신뢰도를 희석하지 않게 COMPLETE/PARTIAL + products로 제한.
            concluded_events = [
                e
                for e in ok
                if e.zone == zone
                and e.judgment.products
                and e.judgment.status
                in (JudgmentStatus.COMPLETE, JudgmentStatus.PARTIAL)
            ]
            concluded_judgments = [e.judgment for e in concluded_events]
            zone_confidence = round(
                sum(j.confidence for j in concluded_judgments) / len(concluded_judgments), 4
            ) if concluded_judgments else 0.0
            # 완전/불완전/검토필요 결제는 confidence threshold가 아닌 judgment
            # 상태로 판단하되, 정도에 따라 3단계로 나눈다(2026-10 payment status
            # 세분화):
            #   partial — 판정 자체가 PARTIAL(개수/무게 미검증)
            #   review  — 판정은 COMPLETE지만 채택 후보와 다음 경쟁 후보의
            #             confidence 차이가 ambiguous_runner_up_margin 미만
            #             (사실상 동률) — "1단계부터 명확히 일치"가 아니었다
            #             (ses-24 zone1 freezer_vision_first_single(conf=0.72)
            #             runner_up=class66(conf=0.72) 사례)
            #   complete — 그 외 (비전·무게가 처음부터 명확히 일치)
            # 셋 다 해당 가능하면 더 근본적인 문제인 partial을 우선한다.
            ambiguous_events = [
                e for e in concluded_events
                if e.judgment.status is JudgmentStatus.COMPLETE
                and _is_ambiguous_complete(e, self.ambiguous_runner_up_margin)
            ]
            for e in ambiguous_events:
                notes.append(
                    f"zone{zone}:ambiguous_runner_up_complete:trigger_ts={e.ts:.3f}"
                )
            # 2026-11-19 ses-1-1795055066: 냉동 refit(unique_refit /
            # refit_arbitrated)은 vision 1위 후보를 무게가 맞는 다른 상품으로
            # 바꾼 COMPLETE다 — 정체성은 vision이 아닌 무게 적합이 골랐다
            # (11-19 101→102 교체 3회, 무게 차 0g). 과금은 유지하되 "처음부터
            # 명확히 일치"가 아니므로 review로 올린다.
            refit_events = [
                e for e in concluded_events
                if e.judgment.status is JudgmentStatus.COMPLETE
                and "refit" in (e.judgment.reason or "")
            ]
            for e in refit_events:
                notes.append(
                    f"zone{zone}:refit_identity_replaced:trigger_ts={e.ts:.3f}"
                )
            # 2026-11-26: 트리거 단계에서 다시 판정한 청구는 처음부터 확정된 판정이 아니므로
            # review로 올린다 — 두 트레이에 걸친 상품(함께 빠진 무게로 판정, 시작→끝 순변화와
            # 다름)과 손에 든 후보를 뺀 재판정(held 오판 가능성).
            retried_events = []
            for e in concluded_events:
                for prefix, tag in (("multi_tray_spanning[", "freezer_tray_spanning"),
                                    ("carried_retry[", "freezer_carried_retry"),
                                    ("multi_tray_shared_identity[",
                                     "freezer_tray_shared_identity")):
                    if (e.judgment.reason or "").startswith(prefix):
                        retried_events.append(e)
                        notes.append(f"zone{zone}:{tag}:trigger_ts={e.ts:.3f}")
            # 2026-11-25: 무게는 빠졌는데 청구가 없으면 complete로 숨기지 않는다
            # (50g 미만·같은 층 반납으로 상쇄된 무게는 무시).
            unbilled_drop = _unbilled_weight_drop(
                zone, ok, baskets.get(zone), _profile(profiles, zone, self.default_profile),
                net_adjustments.get(zone, 0.0),
            )
            if unbilled_drop is not None:
                notes.append(
                    f"zone{zone}:freezer_unbilled_weight_drop:unexplained={unbilled_drop:.1f}g"
                )
            if any(j.status is JudgmentStatus.PARTIAL for j in concluded_judgments):
                zone_status = JudgmentStatus.PARTIAL.value
            elif (ambiguous_events or refit_events or retried_events or unbilled_drop is not None
                  or zone in return_review
                  # ④ 순변화로 상쇄된 상품 크기 움직임 — 청구가 없으면 숨기지 않는다.
                  or (zone in masked and not (baskets.get(zone) and baskets[zone].items()))
                  or any(
                note.startswith((
                    f"zone{zone}:cross_zone_fingerprint_ambiguous:",
                    # carried-over 억제 뒤 남은 무게는 설명되지 않은 취출일 수
                    # 있다(11-19 교자 세션 zone2 −205g = 실제 닭발) — 미청구로
                    # 두되 complete로 숨기지 않는다.
                    f"zone{zone}:freezer_carried_over_suppressed:",
                    f"zone{zone}:freezer_fingerprint_partial_duplicate:",
                ))
                for note in notes
            )):
                zone_status = PAYMENT_STATUS_REVIEW
            else:
                zone_status = JudgmentStatus.COMPLETE.value
            # zone 단위 notes는 위 ambiguous/refit 관측 note까지 기록한 뒤에 모은다.
            zone_notes = _notes_for_zone(notes, zone)
            basket = baskets.get(zone)
            zb = (
                basket.to_zone(
                    zone, weight_delta, trigger_count, zone_notes, zone_confidence, zone_status
                )
                if basket is not None
                else _Basket().to_zone(
                    zone, weight_delta, trigger_count, zone_notes, zone_confidence, zone_status
                )
            )
            for pc in zb.products:
                assert pc.count >= 0  # I14 (구조상 보장, 방어적 확인)
            zones.append(zb)

        blocked = False
        block_reason = ""
        if error_zones:
            if self.error_policy is ErrorSessionPolicy.BLOCK_PAYMENT:
                blocked = True  # I13: 무성 확정 금지 (fail-closed 기본)
                block_reason = f"error_trigger_present:zones={error_zones}"
            else:  # FINALIZE_ERROR_FREE_ZONES (Node 합의 시에만)
                zones = [z for z in zones if z.zone not in error_zones]
                notes.append(f"error_zones_excluded:{error_zones}")
                if not zones:
                    blocked = True
                    block_reason = "all_zones_errored"

        settlement = FinalizedSettlement(
            session_id, tuple(zones), blocked, block_reason, tuple(notes)
        )
        self._finalized[session_id] = settlement
        if event_log is not None:
            event_log.mark_finalized(session_id)
        return settlement

    def prune(self, keep_session_ids: set[str]) -> None:
        """무한 성장 방지 (24h+ soak): _finalized 멱등 캐시(I11)를 최근
        keep_session_ids만 남기고 정리한다. 호출측이 현재+직전 K개 세션을
        넘겨야 하며, 여기서는 교집합만 수행한다 (현재 활성 세션은 아직
        _finalized에 없을 수 있으므로 삭제 대상이 아니다)."""
        for sid in [s for s in self._finalized if s not in keep_session_ids]:
            del self._finalized[sid]

    @staticmethod
    def _pass_net_delta(
        baskets: dict[int, _Basket],
        events: Sequence[TriggerEvent],
        profiles: Mapping[int, SensorProfile],
        unmatched: list[tuple[int, float]],
        notes: list[str],
        default_profile: SensorProfile = REFRIGERATOR,
        *,
        net_adjustments: Mapping[int, float] | None = None,
        protected_zones: set[int] | None = None,
    ) -> None:
        """2층: 세션 net delta와 어긋난 과잉 청구 교정."""
        for zone, b in baskets.items():
            if zone in (protected_zones or ()):
                continue
            tol = _profile(profiles, zone, default_profile).tolerance_grams
            net = sum(e.delta_weight for e in events if e.zone == zone)
            net += (net_adjustments or {}).get(zone, 0.0)
            excess = b.weight() - max(0.0, -net)
            while excess > tol:
                cands = [p for p, _c in b.items() if p.unit_weight <= excess + tol]
                if not cands:
                    break
                p = min(cands, key=lambda p: abs(p.unit_weight - excess))
                b.remove_one(p.product_id)
                notes.append(f"net_delta_correction:zone{zone}:{p.product_id}-1")
                # 이 보정이 설명한 동존 미매칭 반품 소거 (교차존 이중 차감 방지)
                for k, (z, wt) in enumerate(unmatched):
                    if z == zone and abs(wt - p.unit_weight) <= tol:
                        unmatched.pop(k)
                        break
                excess -= p.unit_weight

    @staticmethod
    def _pass_cross_zone(
        baskets: dict[int, _Basket],
        unmatched: list[tuple[int, float]],
        profiles: Mapping[int, SensorProfile],
        notes: list[str],
        default_profile: SensorProfile = REFRIGERATOR,
    ) -> None:
        """3층: 미매칭 반품을 다른 존 장바구니와 매칭 (존 착오 반납)."""
        for zone, wt in unmatched:
            hit = False
            for oz, b in baskets.items():
                if oz == zone:
                    continue
                # 냉동끼리는 이미 시간순 매칭했다. 여기서 다시 찾으면 반납
                # 이후의 취출을 과거 반납이 상쇄하는 역인과가 생긴다.
                if (
                    not _profile(profiles, zone, default_profile).weight_is_discriminative
                    and not _profile(profiles, oz, default_profile).weight_is_discriminative
                ):
                    continue
                tol = _profile(profiles, oz, default_profile).tolerance_grams
                for p, _c in b.items():
                    if abs(wt - p.unit_weight) <= tol:
                        b.remove_one(p.product_id)
                        notes.append(
                            f"cross_zone_return:zone{zone}->zone{oz}:{p.product_id}-1"
                        )
                        hit = True
                        break
                if hit:
                    break
            if not hit:
                notes.append(f"unmatched_return:zone{zone}:{wt:+.1f}g")

    def _resolve_later_takes(
        self, baskets: dict[int, _Basket], zone: int, cutoff: float,
        events: Sequence[TriggerEvent], profiles: Mapping[int, SensorProfile],
        notes: list[str], default_profile: SensorProfile,
    ) -> None:
        """보호된 이력 뒤의 독립 취출만 별도 basket/net으로 재검증한다.

        뒤에 반납이 있거나 시간/채널이 겹치면 분리하지 않는다. 이미 차감된
        수량과 앞선 후보는 재solve 입력에 포함하지 않고, 남아 있는 수량에만 합친다.
        """
        profile = _profile(profiles, zone, default_profile)
        tail = [e for e in events if e.zone == zone and e.ts > cutoff]
        small = profile.min_trigger_delta_grams or profile.min_weight_change_grams
        if (profile.weight_is_discriminative or not tail
                or any(not math.isfinite(e.delta_weight) or e.delta_weight > 0
                       or is_return_boundary(e, profile)
                       or any(s.start_ts <= cutoff or s.delta_grams >= small for s in e.segments)
                       or (e.freezer_movement and any(not math.isfinite(d) or d >= small for d in (
                           *e.freezer_movement.channel_deltas,
                           *e.freezer_movement.stable_channel_deltas))) for e in tail)):
            return
        later = _Basket()
        for e in tail:
            if e.delta_weight < 0:
                for pc in e.judgment.products:
                    later.add(pc.product, pc.count)
        before = dict(later.counts)
        whole = baskets[zone]
        if not before or any(whole.counts.get(pid, 0) < n for pid, n in before.items()):
            return
        scoped_notes: list[str] = []
        self._freezer_resolve(
            {zone: later}, [e for e in events if e.zone != zone or e.ts > cutoff],
            profiles, scoped_notes, default_profile,
        )
        # 같은 SKU가 앞선 보호 이력에도 있으면 두 부분을 합친 재고 한도를 확인한다.
        for p, n in later.items():
            if whole.counts.get(p.product_id, 0) - before.get(p.product_id, 0) + n > p.stock_qty:
                return
        for pid, n in before.items():
            whole.set_count(pid, whole.counts[pid] - n)
        for p, n in later.items():
            whole.add(p, n)
        notes.append(f"zone{zone}:freezer_later_take_resolve:after={cutoff:.3f}")
        notes.extend(scoped_notes)

    def _freezer_resolve(
        self,
        baskets: dict[int, _Basket],
        events: Sequence[TriggerEvent],
        profiles: Mapping[int, SensorProfile],
        notes: list[str],
        default_profile: SensorProfile = REFRIGERATOR,
        *,
        net_adjustments: Mapping[int, float] | None = None,
        protected_zones: set[int] | None = None,
        protected_through: Mapping[int, float] | None = None,
    ) -> None:
        """4층: freezer 부호있는 net basket 재solve (불안정 close 대비, QA Q6)."""
        # 세션 스코프 콤보 자격 제외 재료 — zone 루프 밖에서 1회 계산.
        # ghost는 shadow 모드여도 검출 자체는 신뢰 가능한 순수 관측이라
        # 콤보 "자격" 판단에는 사용한다 (판정 교체가 아니므로 승격 게이트와
        # 별개 — 실패 방향은 콤보 미형성 = 비전 판정 유지로 안전).
        ghosts: dict[int, tuple[int, ...]] = {}
        backed_zones: dict[int, set[int]] = {}
        ghost_exempt: dict[int, frozenset[int]] = {}
        if self.combo_session_guard and self.vision_combo:
            if self.ghost.mode != "off":
                ghosts = detect_ghosts(events, self.ghost, self.cross_zone)
                # 2026-11-26 ses-8-1795685730: 꺼낸 층에서는 유령이 아니다 —
                # 다른 층의 표가 전부 이 층에서 꺼낸 상품을 손에 든 흔적일 때.
                if ghosts:
                    ghost_exempt = ghost_exempt_classes(events, profiles, default_profile)
            backed_zones = weight_backed_zones(events)
        all_ghosts = ghosts
        for zone, b in list(baskets.items()):
            if zone in (protected_zones or ()):
                notes.append(f"zone{zone}:freezer_identity_ledger_preserved")
                cutoff = (protected_through or {}).get(zone)
                if cutoff is not None:
                    self._resolve_later_takes(baskets, zone, cutoff, events, profiles,
                                              notes, default_profile)
                continue
            exempt = ghost_exempt.get(zone, frozenset()) & set(all_ghosts)
            ghosts = {c: zs for c, zs in all_ghosts.items() if c not in exempt}
            for cid in sorted(exempt):
                notes.append(f"zone{zone}:freezer_carried_out_not_ghost:class{cid}")
            prof = _profile(profiles, zone, default_profile)
            if prof.weight_is_discriminative:
                continue
            gate = prof.count_gate
            net = sum(e.delta_weight for e in events if e.zone == zone)
            net += (net_adjustments or {}).get(zone, 0.0)
            if net >= -gate:
                # 순변화 없음(전량 반품 포함) → 과금 없음
                if b.items():
                    notes.append(f"freezer_close_resolve:zone{zone}:net~0->clear")
                    for pid in list(b.counts):
                        b.set_count(pid, 0)
                continue
            kinds = b.items()
            if len(kinds) == 1:
                p, c_inc = kinds[0]
                if (not (net_adjustments or {}).get(zone, 0.0)
                        and channel_supported_partial(
                            [e for e in events if e.zone == zone], prof, p, c_inc,
                            count_unit_slack=self.count_unit_slack,
                            min_confidence=self.combo_min_conf,
                            near_factor=self.router.freezer_near_factor,
                        )):
                    notes.append(f"zone{zone}:freezer_close_take_supported:"
                                 f"keep={p.product_id}={c_inc}")
                    continue
                count = round(-net / p.unit_weight) if p.unit_weight > 0 else 0
                # I3 게이트 — n-스케일 (설계 3a): DB 편차·오염은 개수 비례 누적
                gate_n = gate + self.count_unit_slack * max(0, count - 1)
                snap_ok = (
                    1 <= count <= p.stock_qty  # I12
                    and abs(-net - count * p.unit_weight) <= gate_n  # I3
                )
                if (not snap_ok and not (net_adjustments or {}).get(zone, 0.0)
                        and channel_verified_complete(
                            [e for e in events if e.zone == zone], prof, p, c_inc,
                            count_unit_slack=self.count_unit_slack,
                        )):
                    notes.append(f"freezer_close_gate_failed:zone{zone}:keep_incremental")
                    notes.append(f"zone{zone}:freezer_close_channel_verified:"
                                 f"keep={p.product_id}={c_inc}")
                    continue
                # 0723 이슈 #17 (7회 반복 실사고: 3+44 취출 → 44×4 스냅):
                # 무게 잔차만으로는 게이트 안 동률인 두 가설(단일 종 ×N vs
                # 2종 조합)을 못 가른다 — 그때의 선택권은 vision("무게=거부권,
                # 선택=vision"). N≥2 스냅·게이트 실패에 한해, 존의 자격 표를
                # 받은 2종 조합이 게이트 안에서 net을 설명하면 조합을 우선.
                # ※ 11차 ses-1 정정: 초기 구현의 "count > 증분일 때만" 가드는
                # 헛다리였다 — freezer에서는 트리거 판정의 count 자체가 무게
                # 산정(I12)이라 증분==스냅이어도 독립 증거가 아니다 (ses-1:
                # 판정이 이미 44×4로 부풀려 c_inc=4=count → 탐색 자체가 안 됨).
                # N=1 정상 스냅만 탐색 제외. 진짜 ×N의 보호는 조합 게이트
                # (2종 모두 자격 표 ≥3 + 잔차 ≤ gate_n)가 담당한다.
                excluded: dict[int, str] = {}
                combo = (
                    self._vision_combo(
                        zone, -net, gate, events, {p.class_id: c_inc},
                        ghosts=ghosts, backed_zones=backed_zones,
                        excluded_out=excluded, prefer_residual=snap_ok,
                    )
                    if self.vision_combo and (count >= 2 or not snap_ok)
                    else None
                )
                # ⑤ 확신 스냅 존중 (14차 ses-2): 게이트 안 스냅 + 존 판정이
                # COMPLETE·고conf(≥ combo_override_max_conf)면 콤보가 뒤집을 수
                # 없다. 오버라이드 오답 6건(12차 ses-11·ses-3, 13차 ses-20,
                # 14차 ses-1·ses-2)은 전부 판정 conf 0.96~1.0이었고, 보호
                # 케이스(3+44 구제)는 0.9/0.72 — 콤보의 존재 이유인 "vision이
                # 자신 없는 앨리어싱 스냅"과 "vision이 확신한 정답 스냅"을
                # 판정 자신감이 가른다. 게이트 실패 구제(snap_ok=False)는
                # 이 규칙과 무관하게 기존대로 동작.
                # 0826 실기(ses-36): 위 판단은 스냅 쪽 conf만 보고 챌린저
                # (콤보의 non-snap 클래스) 쪽은 안 봤다 — 챌린저가 63표/
                # conf 1.0처럼 스냅과 똑같이 확신 구간이면 "vision이 자신
                # 없는 스냅"이라는 전제 자체가 깨진다. 챌린저도 같은 문턱
                # (combo_override_max_conf) 이상이면 거부권을 걸지 않는다 —
                # 새 노브 없이 기존 문턱을 양쪽에 대칭 적용.
                conf_rejected = False
                if combo is not None and snap_ok:
                    zone_conf = max(
                        (
                            e.judgment.confidence
                            for e in events
                            if e.zone == zone
                            and e.status == "ok"
                            and e.delta_weight < 0
                            and e.judgment.status is JudgmentStatus.COMPLETE
                        ),
                        default=None,
                    )
                    challenger_conf = max(
                        (
                            self._class_evidence(zone, prod.class_id, events)[1]
                            for prod, _n in combo
                            if prod.product_id != p.product_id
                        ),
                        default=0.0,
                    )
                    strong_combo = self._strong_combo_override(
                        zone, p, count, -net, combo, events
                    )
                    if (
                        zone_conf is not None
                        and zone_conf >= self.combo_override_max_conf
                        and challenger_conf < self.combo_override_max_conf
                        and not strong_combo
                    ):
                        notes.append(
                            f"freezer_combo_rejected_confident_snap:zone{zone}:"
                            f"{_fmt_combo(combo)}:conf={zone_conf:.2f}"
                        )
                        combo = None
                        conf_rejected = True
                    elif strong_combo:
                        notes.append(
                            f"freezer_combo_override_strong_evidence:zone{zone}:"
                            f"{_fmt_combo(combo)}"
                        )
                # ⑥ 동일 무게 콤보 거부 (2026-11-19 ses-3-1795062865: 청양
                # 101×2 → 101+102). 콤보의 모든 상품 단위무게가 스냅 상품과
                # count gate 안이면 무게는 두 가설을 전혀 가르지 못한다 —
                # 콤보 전환은 무게 거부권 없는 순수 vision 정체성 교체다.
                # 잔차도 5g 미만으로만 나아지면(11-19: 5g→5g) 게이트 통과
                # 스냅을 유지한다. 76+75(100/95g, 잔차 5→0g)처럼 무게가 실제로
                # 콤보를 더 잘 설명하는 경우는 그대로 콤보를 쓴다.
                if combo is not None and snap_ok:
                    equal_weight = all(
                        abs(prod.unit_weight - p.unit_weight) <= gate
                        for prod, _n in combo
                    )
                    snap_residual = abs(-net - count * p.unit_weight)
                    combo_residual = abs(
                        -net - sum(prod.unit_weight * n for prod, n in combo)
                    )
                    if equal_weight and snap_residual - combo_residual < 5.0:
                        notes.append(
                            f"freezer_combo_rejected_equal_weight:zone{zone}:"
                            f"{_fmt_combo(combo)}:keep={p.product_id}={count}"
                        )
                        combo = None
                        conf_rejected = True
                # I8 관측 note: 자격 제외가 없었다면 나왔을 조합이 억제된 경우
                # — analyze-sessions가 가드 정오(억제된 조합 vs GT)를 실측해
                # ratio/conf/guard 파라미터를 검증·보정할 수 있게 한다.
                # ⑤로 기각된 경우는 이미 전용 note가 남았으므로 중복 생략.
                if combo is None and excluded and not conf_rejected:
                    unguarded = self._vision_combo(
                        zone, -net, gate, events, {p.class_id: c_inc},
                        guarded=False,
                    )
                    if unguarded is not None:
                        notes.append(
                            f"freezer_combo_suppressed:zone{zone}:"
                            f"{_fmt_combo(unguarded)}:excluded="
                            + ",".join(
                                f"class{cid}({r})"
                                for cid, r in sorted(excluded.items())
                            )
                        )
                if combo is not None:
                    for pid in list(b.counts):
                        b.set_count(pid, 0)
                    for prod, n in combo:
                        b.add(prod, n)
                    notes.append(f"freezer_close_resolve_combo:zone{zone}:{_fmt_combo(combo)}")
                elif snap_ok:
                    b.set_count(p.product_id, count)
                    notes.append(f"freezer_close_resolve:zone{zone}:{p.product_id}={count}")
                else:
                    # I3: 게이트 실패 + 2종 조합도 실패 — 마지막으로 "사실
                    # 처음부터 완전히 다른 한 종이었다"는 가능성을 본다
                    # (session ses-5 실기: 69로 판정됐지만 68이 표 28개·
                    # conf 1.0으로 훨씬 잘 맞았는데 구제 경로가 아예 없었다).
                    swap = (
                        self._single_species_swap(
                            zone, -net, gate, events, p.class_id,
                            ghosts=ghosts, backed_zones=backed_zones,
                        )
                        if self.vision_combo
                        else None
                    )
                    if swap is not None:
                        swap_p, swap_n = swap
                        for pid in list(b.counts):
                            b.set_count(pid, 0)
                        b.add(swap_p, swap_n)
                        notes.append(
                            f"freezer_close_resolve_swap:zone{zone}:"
                            f"{swap_p.product_id}={swap_n}"
                        )
                    else:
                        # 증분 결과 유지 (구제 실패)
                        notes.append(f"freezer_close_gate_failed:zone{zone}:keep_incremental")
            elif len(kinds) > 1:
                notes.append(f"freezer_close_multi_kind:zone{zone}:keep_incremental")

    # 조합의 각 클래스가 요구하는 최소 자격 표 수 — 변위 몰수를 통과한 표가
    # 이만큼 있어야 "vision이 그 클래스를 봤다"로 친다 (유령 스파이크 차단).
    _COMBO_VOTE_FLOOR = 3

    def _single_species_swap(
        self,
        zone: int,
        target: float,
        gate: float,
        events: Sequence[TriggerEvent],
        exclude_class: int,
        ghosts: Mapping[int, tuple[int, ...]] | None = None,
        backed_zones: Mapping[int, set[int]] | None = None,
    ) -> tuple[ActiveProduct, int] | None:
        """단일 종 스냅·2종 조합이 모두 실패했을 때의 마지막 구제 — vision이
        강하게 지목한 **전혀 다른 한 종**이 통째로 정답을 대체할 수 있다
        (session ses-5: 원판정은 69였지만 68이 표 28개·conf 1.0인데도 이
        가능성 자체를 검토하지 않았다). 2종 조합과 같은 실존 증거 하한
        (combo_min_vote_ratio/combo_min_conf, ghost·타존 뒷받침 제외)을
        재사용하되, 실패한 원래 클래스(exclude_class)는 후보에서 뺀다.

        증거 하한은 원래 클래스를 풀에 둔 채 계산한다 (2026-11-26
        ses-1-1795676588 5층: 용가리 7이 29표·conf 1.0인데, 7을 먼저 빼면 남은
        핫도그 4 8표·conf 0.31이 풀 1위가 되어 하한을 통과해 7을 4로 바꿨다 —
        "vision이 강하게 지목한 다른 종"이 아니라 무게가 약한 후보를 고른 것)."""
        if self._products_provider is None:
            return None
        votes, confs = self._zone_evidence(zone, events)
        excluded: dict[int, str] = {}
        _exclude_session_explained(zone, votes, ghosts, backed_zones, excluded)
        self._exclude_low_evidence(votes, confs, excluded)
        votes.pop(exclude_class, None)
        if not votes:
            return None
        best: tuple[tuple, ActiveProduct, int] | None = None
        for p in self._products_provider():
            if p.class_id not in votes or p.unit_weight <= 0 or p.stock_qty <= 0:
                continue
            for n in range(1, min(p.stock_qty, 6) + 1):
                residual = abs(target - n * p.unit_weight)
                if residual > gate + self.count_unit_slack * (n - 1):  # I3
                    continue
                score = (votes[p.class_id], confs[p.class_id], -residual, -n)
                if best is None or score > best[0]:
                    best = (score, p, n)
        return (best[1], best[2]) if best else None

    @classmethod
    def _zone_evidence(
        cls, zone: int, events: Sequence[TriggerEvent]
    ) -> tuple[dict[int, int], dict[int, float]]:
        """이 zone의 removal 이벤트들에서 자격 표(≥ _COMBO_VOTE_FLOOR)를 받은
        클래스별 최대 표·conf — 콤보·단일 종 교체 공용 후보 풀."""
        votes: dict[int, int] = {}
        confs: dict[int, float] = {}
        for e in events:
            if e.zone != zone or e.delta_weight >= 0 or e.status != "ok":
                continue
            for c in e.vision_candidates:
                if c.class_id > 0 and c.vote_count >= cls._COMBO_VOTE_FLOOR:
                    votes[c.class_id] = max(votes.get(c.class_id, 0), c.vote_count)
                    confs[c.class_id] = max(confs.get(c.class_id, 0.0), c.confidence)
        return votes, confs

    def _exclude_low_evidence(
        self, votes: dict[int, int], confs: Mapping[int, float], excluded: dict[int, str],
    ) -> None:
        """③ 실존 증거 하한 — 남은 풀 기준 top 대비 득표율 ≥ combo_min_vote_ratio
        "또는" conf ≥ combo_min_conf (많이 보였거나 확실하게 보였거나)."""
        top_votes = max(votes.values(), default=0)
        for cid in list(votes):
            if (
                votes[cid] < self.combo_min_vote_ratio * top_votes
                and confs.get(cid, 0.0) < self.combo_min_conf
            ):
                excluded[cid] = "low_evidence"
                del votes[cid]

    @staticmethod
    def _class_evidence(
        zone: int, class_id: int, events: Sequence[TriggerEvent]
    ) -> tuple[int, float]:
        """이 zone의 removal 이벤트들에서 특정 class_id가 받은 최대 표·conf
        (⑤ 확신 스냅 가드의 챌린저 강도 판단 재료 — _vision_combo의 표
        수집 루프와 동일 소스)."""
        votes = 0
        conf = 0.0
        for e in events:
            if e.zone != zone or e.delta_weight >= 0 or e.status != "ok":
                continue
            for c in e.vision_candidates:
                if c.class_id == class_id:
                    votes = max(votes, c.vote_count)
                    conf = max(conf, c.confidence)
        return votes, conf

    def _strong_combo_override(
        self,
        zone: int,
        snapped_product: ActiveProduct,
        snapped_count: int,
        target: float,
        combo: tuple[tuple[ActiveProduct, int], ...],
        events: Sequence[TriggerEvent],
    ) -> bool:
        """낮은 conf challenger도 독립 증거가 충분할 때만 확신 스냅을 뒤집는다."""
        if sum(count for _, count in combo) != snapped_count:
            return False
        snap_residual = abs(target - snapped_product.unit_weight * snapped_count)
        combo_residual = abs(target - sum(p.unit_weight * count for p, count in combo))
        if snap_residual - combo_residual < 5.0:
            return False
        top_votes, _ = self._class_evidence(zone, snapped_product.class_id, events)
        for product, _ in combo:
            if product.product_id == snapped_product.product_id:
                continue
            votes, confidence = self._class_evidence(zone, product.class_id, events)
            if confidence >= 0.85 and votes >= 0.35 * top_votes:
                return True
        return False

    def _vision_combo(
        self,
        zone: int,
        target: float,
        gate: float,
        events: Sequence[TriggerEvent],
        incremental: Mapping[int, int],
        *,
        guarded: bool = True,
        ghosts: Mapping[int, tuple[int, ...]] | None = None,
        backed_zones: Mapping[int, set[int]] | None = None,
        excluded_out: dict[int, str] | None = None,
        prefer_residual: bool = False,
    ) -> tuple[tuple[ActiveProduct, int], ...] | None:
        """단일 종 ×N 스냅의 비전 교차 검증 대안: 이 존 removal 이벤트들에서
        자격 표(≥ _COMBO_VOTE_FLOOR)를 받은 서로 다른 2종의 (n_A, n_B) 조합 중
        |target − (n_A·w_A + n_B·w_B)| ≤ gate_n(n_A+n_B)인 것을 찾는다.

        선택 기준: 커버한 표 합 최대 → 트리거 증분(incremental: class_id→개수)
        과의 편차 최소 → 잔차 최소 → 총 개수 최소. 잔차를 1순위로 두지 않는
        이유가 이 기제의 존재 이유다 — 게이트 안이면 무게는 이미 거부권을
        행사하지 않은 것이고, 3+44(잔차 8.5) vs 44×4(잔차 0)의 선택은 c3의
        실존 표·판정 증거가 해야 한다. 증분 편차 항은 같은 2종 안에서 개수
        배분이 갈릴 때(27×3+30×1 vs 27×1+30×4) 트리거 판정이 실제로 본
        개수를 존중한다. I12(재고 상한)·I3(게이트) 준수.

        prefer_residual=True면 증분·잔차의 우선순위를 뒤집는다(session 71→69
        실기): 원래 스냅 자체가 무게 게이트를 이미 통과한 상태(snap_ok=True)
        에서 확신 스냅 가드가 대칭 검사로 콤보를 허용한 경우, incremental은
        "이미 신뢰가 깨진" 단일 종 판정 개수라 편차 우선은 그 틀린 판정
        쪽으로 다시 끌려간다. 이 경우엔 잔차(물리적 적합)를 먼저 본다.
        gate 실패 구제(snap_ok=False) 경로는 기존처럼 증분 우선 그대로.

        guarded=True(기본)면 12·13차 자격 강화를 적용한다 — ① ghost 클래스
        제외, ② 다른 존의 무게 뒷받침 과금이 이미 설명한 클래스 제외,
        ④ 이 존의 COMPLETE 판정이 기각한, 과금 클래스 이상 득표 클래스
        제외(판정 중재 존중), ③ 실존 증거 하한(top 대비 득표율 ≥ combo_min_vote_ratio 또는
        conf ≥ combo_min_conf). 제외된 클래스는 excluded_out에
        {class_id: 사유}로 기록된다.
        guarded=False는 억제 관측 note(freezer_combo_suppressed) 계산 전용."""
        if self._products_provider is None:
            return None
        votes, confs = self._zone_evidence(zone, events)
        if guarded:
            excluded = excluded_out if excluded_out is not None else {}
            # ④ 판단 재료: 판정층이 본 원본 풀의 득표 1위 (제외 적용 전 기준 —
            # "판정이 무엇을 보고도 기각했는가"를 판별해야 하므로).
            raw_top_cid = (
                max(votes, key=lambda cid: (votes[cid], confs.get(cid, 0.0)))
                if votes
                else None
            )
            _exclude_session_explained(zone, votes, ghosts, backed_zones, excluded)
            # ④ 판정 중재 존중 (13차 ses-20 → 14차 ses-1 일반화): 이 존의
            # COMPLETE 판정이 "과금 클래스보다 표가 많거나 같은" 클래스를
            # 과금하지 않았다면(vision_top_not_billed / arbitrated 시그니처 —
            # conf 중재 등으로 명시 기각), 더 적은 정보(무게 산수)만 가진
            # 콤보가 그 클래스를 되살릴 수 없다. 콤보가 추가할 수 있는 건
            # 과금 클래스보다 표가 적은 진짜 소수 클래스뿐 — 보호 케이스
            # (3+44 구제)의 c3이 정확히 그 시그니처(8표 < 14/46표)다.
            # 과금 클래스가 풀에 없으면(weight_only 등) 득표 1위만 기각으로
            # 간주하고, 존에 COMPLETE 과금이 없으면(partial 등) 미적용.
            zone_billed = {
                cid
                for cid, zs in (backed_zones or {}).items()
                if zone in zs
            }
            if zone_billed:
                billed_votes = max(
                    (votes[c] for c in zone_billed if c in votes), default=None
                )
                for cid in list(votes):
                    if cid in zone_billed:
                        continue
                    dominates_billed = (
                        billed_votes is not None and votes[cid] > billed_votes
                    )
                    if dominates_billed or (
                        billed_votes is None and cid == raw_top_cid
                    ):
                        excluded[cid] = "rejected_by_judgment"
                        del votes[cid]
            # ③ 실존 증거 하한 — ①·②·④ 제외 후 남은 풀 기준 top 대비.
            self._exclude_low_evidence(votes, confs, excluded)
        if len(votes) < 2:
            return None
        products = [
            p
            for p in self._products_provider()
            if p.class_id in votes and p.unit_weight > 0 and p.stock_qty > 0
        ]
        best: tuple[tuple, tuple[tuple[ActiveProduct, int], ...]] | None = None
        for i, pa in enumerate(products):
            for pb in products[i + 1:]:
                if pa.class_id == pb.class_id:
                    continue
                for na in range(1, min(pa.stock_qty, 6) + 1):
                    for nb in range(1, min(pb.stock_qty, 6) + 1):
                        total = na + nb
                        residual = abs(
                            target - (na * pa.unit_weight + nb * pb.unit_weight)
                        )
                        if residual > gate + self.count_unit_slack * (total - 1):
                            continue  # I3
                        combo_counts = {pa.class_id: na, pb.class_id: nb}
                        deviation = sum(
                            abs(combo_counts.get(cid, 0) - incremental.get(cid, 0))
                            for cid in set(combo_counts) | set(incremental)
                        )
                        vote_sum = votes[pa.class_id] + votes[pb.class_id]
                        score = (
                            (vote_sum, -residual, -deviation, -total)
                            if prefer_residual
                            else (vote_sum, -deviation, -residual, -total)
                        )
                        if best is None or score > best[0]:
                            best = (score, ((pa, na), (pb, nb)))
        return best[1] if best else None


def _exclude_session_explained(
    zone: int,
    votes: dict[int, int],
    ghosts: Mapping[int, tuple[int, ...]] | None,
    backed_zones: Mapping[int, set[int]] | None,
    excluded: dict[int, str],
) -> None:
    """콤보·단일 종 교체 자격 제외 ①·② — 세션 관측 증거가 이미 설명한 클래스:
    ① ghost_ledger가 유령으로 판명한 클래스, ② 다른 존의 무게 뒷받침 과금이
    설명한 클래스(동시 멀티존 취출의 공유 영상 표 유입 차단, 12차 ses-5)."""
    for cid in list(votes):
        if ghosts and cid in ghosts:
            excluded[cid] = "ghost"
            del votes[cid]
        elif backed_zones and backed_zones.get(cid) and zone not in backed_zones[cid]:
            excluded[cid] = "other_zone_backed"
            del votes[cid]


def interim_summary(
    session_id: str,
    events: Sequence[TriggerEvent],
    profiles: Mapping[int, SensorProfile],
    default_profile: SensorProfile = REFRIGERATOR,
) -> InterimSummary:
    """잠정 집계 (I10) — 1층(동존)만 반영. 결제 전달 금지 타입."""
    baskets, _ = pass_same_zone(_ok_events(events), profiles, default_profile)
    return InterimSummary(
        session_id, tuple(baskets[z].to_zone(z) for z in sorted(baskets))
    )
