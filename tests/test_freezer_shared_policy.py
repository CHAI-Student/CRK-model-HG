"""운영 설정 공유, ses-18 저점수 복구, 반납 이후 독립 취출의 정산 경계."""
from dataclasses import replace

import pytest
from test_freezer_episode import CA, CB, CFG, WA, WB, A, B, initial_episode
from test_freezer_sessions_20261201 import counts

from crk_model.core.config import Settings
from crk_model.core.profiles import FREEZER
from crk_model.core.types import JudgmentResult, JudgmentStatus, ProductCount, WeightSegment
from crk_model.judgment.router import JudgmentRouter
from crk_model.ledger.events import FreezerMovementEvidence, FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.freezer_episode import recover_unbilled_take
from crk_model.ledger.journal import event_to_dict
from crk_model.ledger.settler import CloseSettler
from crk_model.service.model_service import ModelService


def take(ts, product=A, candidate=CA, window=WA, *, billed=0, delta=None):
    delta = -product.unit_weight if delta is None else delta
    judgment = (JudgmentResult(JudgmentStatus.COMPLETE, (ProductCount(product, billed),), .95)
                if billed else JudgmentResult(JudgmentStatus.NO_DETECTION))
    return TriggerEvent(
        "s", 1, ts, delta, (WeightSegment(ts, ts + .1, delta),), judgment,
        vision_candidates=(candidate,), freezer_movement=FreezerMovementEvidence(
            (candidate,), (), True, (delta,), (), (delta,), (window,)))


def returned(ts, *, zone=1, product=A, candidate=CA):
    w = product.unit_weight
    return TriggerEvent(
        "s", zone, ts, w, (WeightSegment(ts, ts + .1, w),),
        JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(candidate,),
        freezer_movement=FreezerMovementEvidence((), (candidate,), True, (w,), (), (w,)),
        freezer_return=FreezerReturnEvidence((candidate,), True, "return_direction"))


def settler(products=(A, B), **kwargs):
    return CloseSettler(default_profile=FREEZER, active_products_provider=lambda: products,
                        cross_zone=CFG, **kwargs)


@pytest.mark.parametrize("occam,expected", [(False, {1: 2}), (True, {2: 1})])
def test_service_uses_configured_router_for_close_initial_load(occam, expected):
    service = ModelService(object(), settings=Settings(
        cabinet_type="freezer", judgment_count_occam=occam, judgment_count_unit_slack=9))
    assert service.pipeline._router is service.settler.router
    assert service.settler.count_unit_slack == 9
    products = (replace(A, unit_weight=450), replace(B, unit_weight=900))
    service.snapshots.update(products)
    events = initial_episode()
    events[1] = replace(events[1], delta_weight=-1000, freezer_movement=replace(
        events[1].freezer_movement, channel_deltas=(-500, -500),
        stable_channel_deltas=(-500, -500)))
    result = service.settler.settle("s", events, {})
    assert counts(result) == expected, result.notes


def test_close_rejects_conflicting_gate_settings():
    with pytest.raises(ValueError, match="same count_unit_slack"):
        CloseSettler(router=JudgmentRouter(count_unit_slack=9), count_unit_slack=5)


def test_adjusted_bundle_return_uses_the_same_configured_near_band_as_recovery():
    service = ModelService(object(), settings=Settings(
        cabinet_type="freezer", judgment_near_factor=3))
    service.snapshots.update((A, B))
    events = initial_episode()
    # 순 감소 1225g, 등록 A+B=1180g: 45g 차는 near=3에만 들어간다(2개 gate=20g).
    events[1] = replace(events[1], delta_weight=-1325,
                        segments=(WeightSegment(4, 5, -1325),), freezer_movement=replace(
                            events[1].freezer_movement, channel_deltas=(-550, -775),
                            stable_channel_deltas=(-550, -775)))
    engine = settler(router=service.settler.router)
    assert counts(engine.settle("take", events, {})) == {1: 1, 2: 1}
    cs = (CA, CB)
    ret = TriggerEvent("s", 1, 10, 1180, (), JudgmentResult(JudgmentStatus.NO_DETECTION),
                       vision_candidates=cs,
                       freezer_return=FreezerReturnEvidence(cs, True, "return_direction"),
                       freezer_movement=FreezerMovementEvidence((), cs, True, (1180,), (), (1180,)))
    result = engine.settle("return", [*events, ret], {})
    assert counts(result) == {}, result.notes
    assert any("freezer_return_take_bundle" in n for n in result.notes)


@pytest.mark.parametrize("near,slack,delta,expected", [
    (1, 5, -505, {}), (2, 5, -505, {1: 1}),
    (2, 0, -995, {}), (2, 5, -995, {1: 2}),
])
def test_recovery_uses_shared_near_gate_without_identity_partial_score_floor(
        near, slack, delta, expected):
    service = ModelService(object(), settings=Settings(
        cabinet_type="freezer", judgment_near_factor=near,
        judgment_count_unit_slack=slack, judgment_partial_min_confidence=.8))
    service.snapshots.update((A,))
    # 이미 진입 컷을 통과한 bbox/이동 관측의 결합 점수. .25 * .6 = .15.
    event = take(1, candidate=replace(CA, confidence=.25), delta=delta)
    result = service.settler.settle("s", [event], {})
    assert counts(result) == expected, result.notes
    if expected:
        assert result.zones[0].confidence == .15
        assert result.zones[0].status == "partial"


@pytest.mark.parametrize("cross_floor", [False, True])
@pytest.mark.parametrize("first_billed", [0, 1])
@pytest.mark.parametrize("same_product", [False, True])
def test_return_does_not_block_later_take_or_consume_it(cross_floor, first_billed, same_product):
    product, candidate, window = (A, CA, WA) if same_product else (B, CB, WB)
    events = [take(1, billed=first_billed), returned(3, zone=2 if cross_floor else 1),
              take(7, product, candidate, window)]
    original = [event_to_dict(e) for e in events]
    engine = settler()
    result = engine.settle("s", events, {})
    assert counts(result) == {product.class_id: 1}, result.notes
    assert not any("freezer_unbilled_weight_drop" in n for n in result.notes)
    assert [event_to_dict(e) for e in events] == original
    assert engine.settle("s", events, {}) is result


def test_recovery_continues_after_existing_bill_and_separated_video_windows():
    events = [take(1, billed=1), take(30, B, CB, WB), take(60)]
    out, zones = recover_unbilled_take(events, {}, FREEZER, (A, B), [], CFG)
    assert zones == {1}
    assert out[0] == events[0]
    assert out[1].judgment.products == (ProductCount(B, 1),)
    assert out[2].judgment.products == (ProductCount(A, 1),)
    assert counts(settler().settle("s", events, {})) == {1: 2, 2: 1}


@pytest.mark.parametrize("cross_floor", [False, True])
def test_repeated_take_return_episodes_cancel_chronologically(cross_floor):
    events = [take(1), returned(3, zone=2 if cross_floor else 1), take(7, B, CB, WB),
              returned(9, zone=2 if cross_floor else 1, product=B, candidate=CB), take(13)]
    result = settler().settle("s", events, {})
    assert counts(result) == {1: 1}, result.notes
    assert sum("freezer_vision_return" in n for n in result.notes) == 2


@pytest.mark.parametrize("cross_floor", [False, True])
@pytest.mark.parametrize("same_product", [False, True])
def test_final_resolve_corrects_only_later_count(cross_floor, same_product):
    product, candidate, window = (A, CA, WA) if same_product else (B, CB, WB)
    # 먼저 A 2개 취출, 1개 반납. 이후 별도 취출은 영상 정체성 1개지만 무게는 2개.
    first = take(1, billed=2, delta=-960)
    last = take(7, product, candidate, window, billed=1, delta=-2 * product.unit_weight)
    last = replace(last, judgment=replace(last.judgment, status=JudgmentStatus.PARTIAL),
                   freezer_movement=None)
    result = settler().settle("s", [first, returned(3, zone=2 if cross_floor else 1), last], {})
    expected = {1: 3} if same_product else {1: 1, 2: 2}
    assert counts(result) == expected, result.notes
    assert any("freezer_later_take_resolve" in n for n in result.notes)


@pytest.mark.parametrize("condition", [
    "later_return", "overlap", "mixed", "stock_limit", "invalid_channel",
])
def test_final_resolve_keeps_returned_and_protected_history(condition):
    # 보호 이력 A 1개 잔존. 후속 A 1개를 2개로 스냅할 조건에서 위험 경계만 추가.
    first = take(1, billed=2, delta=-960)
    last = replace(take(7, billed=1, delta=-960), freezer_movement=None,
                   judgment=JudgmentResult(JudgmentStatus.PARTIAL, (ProductCount(A, 1),), .57))
    events = [first, returned(3), last]
    products = (A, B)
    if condition == "later_return":
        events.append(returned(10))
    elif condition == "overlap":
        events[-1] = replace(last, segments=(WeightSegment(2, 7.1, -960),))
    elif condition == "mixed":
        events[-1] = replace(last, segments=(WeightSegment(7, 7.05, -1440),
                                            WeightSegment(7.05, 7.1, 480)))
    elif condition == "invalid_channel":
        events[-1] = replace(last, freezer_movement=FreezerMovementEvidence(
            (), (), True, (float("nan"),)))
    elif condition == "stock_limit":
        a = replace(A, stock_qty=2)
        products = (a, B)
        events = [replace(e, judgment=replace(e.judgment, products=tuple(
            ProductCount(a, pc.count) for pc in e.judgment.products))) for e in events]
    result = settler(products).settle("s", events, {})
    assert counts(result) == {1: 1 if condition == "later_return" else 2}, result.notes
    assert not any("freezer_later_take_resolve" in n for n in result.notes)


def test_recovered_earlier_episode_does_not_lock_later_take():
    last = replace(take(30, billed=1, delta=-960), freezer_movement=None,
                   judgment=JudgmentResult(JudgmentStatus.PARTIAL, (ProductCount(A, 1),), .57))
    result = settler().settle("s", [take(1), last], {})
    assert counts(result) == {1: 3}, result.notes
    assert any("freezer_episode_take" in n for n in result.notes)
    assert any("freezer_later_take_resolve" in n for n in result.notes)


def test_recovery_does_not_assume_take_order_when_weight_change_overlaps_return():
    first = replace(take(1), segments=(WeightSegment(1, 5, -480),))
    events = [first, returned(3, zone=2), take(7, B, CB, WB)]
    out, zones = recover_unbilled_take(events, {}, FREEZER, (A, B), [], CFG)
    assert zones == {1}
    assert out[:2] == events[:2]
    assert out[-1].judgment.products == (ProductCount(B, 1),)


def test_unresolved_return_cannot_cancel_a_future_recovered_take():
    events = [take(1, billed=1), returned(3, product=B, candidate=CB), take(7, B, CB, WB)]
    result = settler().settle("s", events, {})
    assert counts(result) == {1: 1, 2: 1}, result.notes
    assert any("freezer_return_unresolved" in n for n in result.notes)


@pytest.mark.parametrize("condition", ["no_window", "stable_conflict", "ambiguous"])
def test_return_boundary_does_not_relax_evidence_for_the_next_take(condition):
    last = take(7, B, CB, WB)
    if condition == "no_window":
        last = replace(last, freezer_movement=replace(last.freezer_movement, take_windows=()))
    elif condition == "stable_conflict":
        last = replace(last, freezer_movement=replace(
            last.freezer_movement, stable_channel_deltas=(-500,)))
    else:
        last = replace(last, vision_candidates=(CA, CB), freezer_movement=replace(
            last.freezer_movement, take_windows=(WA, WB)))
    products = (replace(A, unit_weight=700), B) if condition == "ambiguous" else (A, B)
    events = [take(1, billed=1), returned(3), last]
    out, zones = recover_unbilled_take(events, {}, FREEZER, products, [], CFG)
    assert zones == set()
    assert out == events
