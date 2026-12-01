"""하중 연결과 동시 박스 근거의 경계. 반납·다른 취출·모호 수량을 보존한다."""
from dataclasses import replace

import pytest

from crk_model.core.profiles import FREEZER, REFRIGERATOR
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    TakePair,
    TakeWindow,
    VisionCandidate,
    WeightSegment,
)
from crk_model.ledger.cross_zone import CrossZonePenaltyConfig
from crk_model.ledger.events import FreezerMovementEvidence, FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.freezer_close_checks import suppress_partial_fingerprint_duplicates
from crk_model.ledger.freezer_episode import (
    fold_initial_load,
    fold_unmatched_tray_load,
    recover_unbilled_take,
)
from crk_model.ledger.journal import event_to_dict
from crk_model.perception.detector import Detection
from crk_model.perception.motion_direction import MotionDirectionConfig
from crk_model.perception.motion_evidence import MotionEvidence, take_pairs_from_observations

A = ActiveProduct("a", "A", 1, 480, 100, 10)
B = ActiveProduct("b", "B", 2, 700, 100, 10)
C = ActiveProduct("c", "C", 3, 500, 100, 10)
D = ActiveProduct("d", "D", 4, 530, 100, 10)
CA = VisionCandidate(1, .95, 80, .2)
CB = VisionCandidate(2, .9, 20, .1)
WA = TakeWindow("top", 1, 40, 60, 10, 8, .95)
WB = TakeWindow("top", 2, 45, 65, 10, 5, .9)
PAIR = TakePair("top", 1, 2, 3)
CFG = CrossZonePenaltyConfig(enabled=True)


@pytest.mark.parametrize("condition", [
    "separate", "overlap", "contained", "different_camera", "one_frame", "outside_take",
    "same_class", "invalid_box",
])
def test_simultaneous_identity_requires_repeated_separate_boxes(condition):
    observations = {}
    for pos in (48, 49):
        a = Detection(1, .95, bbox=(10, 200, 40, 250))
        b = Detection(2, .9, bbox=(90, 200, 120, 250))
        if condition == "overlap":
            b = replace(b, bbox=(20, 200, 50, 250))
        elif condition == "contained":
            b = replace(b, bbox=(15, 205, 35, 240))
        elif condition == "same_class":
            b = replace(b, class_id=1)
        elif condition == "invalid_box":
            b = replace(b, bbox=(float("nan"), 200, 120, 250))
        if condition == "one_frame" and pos == 49:
            continue
        if condition == "outside_take":
            pos += 100
        observations["top", pos] = [a, b] if condition != "different_camera" else [a]
        if condition == "different_camera":
            observations["side", pos] = [b]
    assert bool(take_pairs_from_observations((WA, WB), observations)) == (condition == "separate")


def test_live_tracker_pairs_use_entry_confidence_and_motion():
    evidence = MotionEvidence(direction_config=MotionDirectionConfig(boundary_px=300))
    for i in range(8):
        y = 180 + i * 12
        evidence.observe("top", [Detection(1, .95, bbox=(10, y, 40, y + 20)),
                                 Detection(2, .9 if i in (2, 4, 6) else .4,
                                           bbox=(90, y, 120, y + 20))], pos=40 + i)
    windows = evidence.take_windows({"top": .7})
    assert {w.class_id for w in windows} == {1, 2}
    assert evidence.take_pairs({"top": .7}, windows) == (TakePair("top", 1, 2, 3),)
    assert evidence.take_pairs({"top": .99}) == ()


@pytest.mark.parametrize("condition", [
    "borrowed_near", "exact_weight", "old_record", "different_video",
])
def test_duplicate_partial_quantity_needs_its_own_weight_support(condition):
    source = TriggerEvent("s", 1, 1, -960, (WeightSegment(1, 2, -960),),
                          JudgmentResult(JudgmentStatus.COMPLETE, (ProductCount(A, 2),), .95),
                          vision_candidates=(CA,))
    target = TriggerEvent("s", 2, 3, -1980, (WeightSegment(3, 4, -1980),),
                          JudgmentResult(JudgmentStatus.PARTIAL, (ProductCount(A, 4),), .6,
                                         reason="freezer_vision_first_near_gate"),
                          vision_candidates=(CA,), freezer_movement=FreezerMovementEvidence(
                              (CA,), (), True, (-1980,), (), (-1980,), (WA,)))
    if condition == "exact_weight":
        target = replace(target, delta_weight=-1920)
    elif condition == "old_record":
        target = replace(target, freezer_movement=replace(target.freezer_movement, take_windows=()))
    elif condition == "different_video":
        target = replace(target, vision_candidates=(replace(CA, confidence=.8),))
    out = suppress_partial_fingerprint_duplicates(
        [source, target], {}, (A, B), FREEZER, [], CFG)
    assert bool(out[1].judgment.products) == (condition != "borrowed_near")


def initial_episode():
    load = TriggerEvent("s", 1, 1, 100, (WeightSegment(1, 2, 100),),
                        JudgmentResult(JudgmentStatus.NO_DETECTION),
                        vision_candidates=(replace(CA, vote_count=40), replace(CB, vote_count=10)),
                        freezer_movement=FreezerMovementEvidence(
                            (CA,), (), True, (40, 60), (), (), (WA, WB), (PAIR,)),
                        freezer_return=FreezerReturnEvidence((CA, CB), True, "video"))
    take = TriggerEvent("s", 1, 4, -2500, (WeightSegment(4, 5, -2500),),
                        JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(CA, CB),
                        freezer_movement=FreezerMovementEvidence(
                            (CA,), (), True, (-1000, -1500), (), (-1000, -1500),
                            (WA, WB), (PAIR,)))
    return [load, take]


@pytest.mark.parametrize("condition", [
    "valid", "prior_take", "explicit_return", "baseline_conflict", "no_baseline",
    "large_load", "no_pair", "mixed_channels", "nonfinite", "error", "fridge",
])
def test_initial_loading_is_bounded_and_conserves_zone_weight(condition):
    events = initial_episode()
    load, take = events
    profile = FREEZER
    if condition == "prior_take":
        events.insert(0, replace(take, zone=2, ts=0))
    elif condition == "explicit_return":
        events[0] = replace(load, freezer_movement=replace(
            load.freezer_movement, return_candidates=(CB,)))
    elif condition == "baseline_conflict":
        events[1] = replace(take, freezer_movement=replace(
            take.freezer_movement, stable_channel_deltas=(-1000, -1000)))
    elif condition == "no_baseline":
        events[1] = replace(take, freezer_movement=replace(
            take.freezer_movement, stable_channel_deltas=()))
    elif condition == "large_load":
        events[0] = replace(load, delta_weight=300)
    elif condition == "no_pair":
        events[1] = replace(take, freezer_movement=replace(take.freezer_movement, take_pairs=()))
    elif condition == "mixed_channels":
        events[1] = replace(take, freezer_movement=replace(
            take.freezer_movement, channel_deltas=(100, -2600)))
    elif condition == "nonfinite":
        events[1] = replace(take, delta_weight=float("nan"))
    elif condition == "error":
        events[1] = replace(take, status="error")
    elif condition == "fridge":
        profile = REFRIGERATOR
    original = [event_to_dict(e) for e in events]
    out, zones = fold_initial_load(events, {1: profile}, profile, (A, B), [], CFG)
    assert bool(zones) == (condition == "valid")
    assert [event_to_dict(e) for e in events] == original
    if condition != "nonfinite":
        assert sum(e.delta_weight for e in out) == sum(e.delta_weight for e in events)
    if condition == "valid":
        assert out[0].delta_weight == 0 and out[0].freezer_return is None
        assert out[1].delta_weight == -2400
        assert out[1].freezer_movement.stable_channel_deltas == ()
        recovered, _ = recover_unbilled_take(out, {}, FREEZER, (A, B), [], CFG)
        assert [(p.product.class_id, p.count) for p in recovered[1].judgment.products] == [
            (1, 2), (2, 2)]


def tray_load_episode():
    cc, cd = VisionCandidate(3, .85, 8, .1), VisionCandidate(4, .95, 6, .1)
    source = TriggerEvent("s", 1, 1, -500, (WeightSegment(1, 2, -500),),
                          JudgmentResult(JudgmentStatus.COMPLETE, (ProductCount(C, 1),), .85,
                                         reason="freezer_tray_split_take:verified"),
                          vision_candidates=(cc,))
    load = TriggerEvent("s", 1, 1.001, 650, (),
                        JudgmentResult(JudgmentStatus.NO_DETECTION,
                                       reason="freezer_tray_split_return"),
                        vision_candidates=(cc,),
                        freezer_movement=FreezerMovementEvidence((), (), True, (650,)),
                        freezer_return=FreezerReturnEvidence((cc,), True, "video"))
    take = TriggerEvent("s", 1, 4, -1190, (WeightSegment(4, 5, -1190),),
                        JudgmentResult(JudgmentStatus.PARTIAL, (ProductCount(A, 1),), .6),
                        vision_candidates=(CA, cc, cd),
                        freezer_movement=FreezerMovementEvidence(
                            (), (), True, (-1190,), (), (-1190,)))
    return [source, load, take]


@pytest.mark.parametrize("condition", [
    "valid", "prior_unbilled_take", "real_return_weight", "explicit_return", "stable_loading",
    "unstable_take", "ambiguous_sku", "one_vote", "unverified_source", "out_of_stock", "fridge",
])
def test_tray_loading_never_consumes_a_plausible_return(condition):
    events = tray_load_episode()
    source, load, take = events
    products = (A, C, D)
    profile = FREEZER
    if condition == "prior_unbilled_take":
        events.insert(0, replace(take, ts=0, zone=2,
                                 judgment=JudgmentResult(JudgmentStatus.NO_DETECTION)))
    elif condition == "real_return_weight":
        events[1] = replace(load, delta_weight=500)
    elif condition == "explicit_return":
        events[1] = replace(load, freezer_movement=replace(
            load.freezer_movement, return_candidates=source.vision_candidates))
    elif condition == "stable_loading":
        events[1] = replace(load, freezer_movement=replace(
            load.freezer_movement, stable_channel_deltas=(650,)))
    elif condition == "unstable_take":
        events[2] = replace(take, freezer_movement=replace(take.freezer_movement, stabilized=False))
    elif condition == "ambiguous_sku":
        products += (replace(D, product_id="e", class_id=5),)
        events[2] = replace(take, vision_candidates=(
            *take.vision_candidates, VisionCandidate(5, .9, 7, .1)))
    elif condition == "one_vote":
        events[2] = replace(take, vision_candidates=tuple(
            replace(c, vote_count=1) if c.class_id == 4 else c for c in take.vision_candidates))
    elif condition == "unverified_source":
        events[0] = replace(source, judgment=replace(
            source.judgment, status=JudgmentStatus.PARTIAL))
    elif condition == "out_of_stock":
        products = (A, C, replace(D, stock_qty=0))
    elif condition == "fridge":
        profile = REFRIGERATOR
    original = [event_to_dict(e) for e in events]
    out, zones = fold_unmatched_tray_load(events, {1: profile}, profile, products, [], CFG)
    assert bool(zones) == (condition == "valid")
    assert [event_to_dict(e) for e in events] == original
    assert sum(e.delta_weight for e in out) == sum(e.delta_weight for e in events)
    if condition == "valid":
        assert out[1].freezer_return is None
        assert out[2].delta_weight == -540
        assert out[2].judgment.products == (ProductCount(D, 1),)


@pytest.mark.parametrize("condition", [
    "valid", "return_direction", "stable_conflict", "channel_conflict", "mixed_channels",
    "mixed_stable_channels", "nonfinite_stable", "incomplete_stable",
])
def test_recovery_never_uses_weight_from_an_ineligible_drop(condition):
    # 앞선 -80g 후보만 유효해도 뒤의 -880g을 끌어와 A 2개로 만들면 안 된다.
    def drop(ts, delta):
        return TriggerEvent(
            "s", 1, ts, delta, (WeightSegment(ts, ts + .1, delta),),
            JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(CA,),
            freezer_movement=FreezerMovementEvidence(
                (CA,), (), True, (delta,), (), (delta,), (WA,)))

    first, last = drop(1, -80), drop(3, -880)
    m = last.freezer_movement
    if condition == "return_direction":
        m = replace(m, return_candidates=(CB,))
    elif condition == "stable_conflict":
        m = replace(m, stable_channel_deltas=(-780,))
    elif condition == "channel_conflict":
        m = replace(m, channel_deltas=(-980,))
    elif condition == "mixed_channels":
        m = replace(m, channel_deltas=(-980, 100), stable_channel_deltas=(-980, 100))
    elif condition == "mixed_stable_channels":
        m = replace(m, channel_deltas=(-440, -440), stable_channel_deltas=(-980, 100))
    elif condition == "nonfinite_stable":
        m = replace(m, stable_channel_deltas=(float("nan"),))
    elif condition == "incomplete_stable":
        m = replace(m, stable_channel_deltas=(-440, -440))
    events = [first, replace(last, freezer_movement=m)]
    original = [event_to_dict(e) for e in events]
    out, zones = recover_unbilled_take(events, {}, FREEZER, (A, B), [], CFG)
    assert [event_to_dict(e) for e in events] == original
    if condition == "valid":
        assert zones == {1}
        assert out[-1].judgment.products == (ProductCount(A, 2),)
        assert sum(e.delta_weight for e in out) == -960
    else:
        assert zones == set()
        assert out == events


@pytest.mark.parametrize("index", [1, 2])
@pytest.mark.parametrize("channel", [-1500, float("nan"), float("inf")])
def test_tray_load_requires_channel_and_event_weight_to_agree(index, channel):
    events = tray_load_episode()
    event = events[index]
    events[index] = replace(event, freezer_movement=replace(
        event.freezer_movement, channel_deltas=(channel,)))
    out, zones = fold_unmatched_tray_load(events, {}, FREEZER, (A, C, D), [], CFG)
    assert zones == set()
    assert out == events


@pytest.mark.parametrize("stable", [(float("nan"),), (float("inf"),), (-240, -240)])
def test_recovery_distinguishes_missing_and_invalid_stable_values(stable):
    event = TriggerEvent(
        "s", 1, 1, -480, (WeightSegment(1, 2, -480),),
        JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(CA,),
        freezer_movement=FreezerMovementEvidence((CA,), (), True, (-480,), (), stable, (WA,)))
    out, zones = recover_unbilled_take([event], {}, FREEZER, (A,), [], CFG)
    assert zones == set()
    assert out == [event]


@pytest.mark.parametrize("condition", [
    "return", "unknown_increase", "mixed_return", "later_return",
])
def test_recovery_never_moves_a_take_past_another_floor_return(condition):
    first = TriggerEvent(
        "s", 1, 1, -480, (WeightSegment(1, 1.1, -480),),
        JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(CA,),
        freezer_movement=FreezerMovementEvidence((CA,), (), True, (-480,), (), (-480,), (WA,)))
    last = replace(first, ts=3, segments=(WeightSegment(3, 3.1, -480),))
    returned = TriggerEvent(
        "s", 2, 2, 480, (WeightSegment(2, 2.1, 480),),
        JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(CA,),
        freezer_movement=FreezerMovementEvidence((), (CA,), True, (480,), (), (480,)),
        freezer_return=FreezerReturnEvidence((CA,), True, "return_direction"))
    if condition == "unknown_increase":
        returned = replace(returned, freezer_return=None, freezer_movement=None)
    elif condition == "mixed_return":
        returned = replace(returned, delta_weight=-100, freezer_return=None,
                           segments=(WeightSegment(2, 2.05, -580),
                                     WeightSegment(2.05, 2.1, 480)),
                           freezer_movement=replace(returned.freezer_movement,
                                                    channel_deltas=(-100,),
                                                    stable_channel_deltas=(-100,)))
    elif condition == "later_return":
        returned = replace(returned, ts=4, segments=(WeightSegment(4, 4.1, 480),))
    events = sorted([first, returned, last], key=lambda e: e.ts)
    out, zones = recover_unbilled_take(events, {}, FREEZER, (A, B), [], CFG)
    if condition == "later_return":
        assert zones == {1}
        assert next(e for e in out if e.ts == 3).judgment.products == (ProductCount(A, 2),)
    else:
        assert zones == {1}
        # 중간 반납을 가로질러 A 2개를 마지막 시각으로 옮기지 않는다.
        # 앞뒤 취출을 각 시점에 1개씩 복구하여 시간순 반납이 가능해야 한다.
        assert next(e for e in out if e.ts == 1).judgment.products == (ProductCount(A, 1),)
        assert next(e for e in out if e.ts == 3).judgment.products == (ProductCount(A, 1),)
        assert next(e for e in out if e.zone == 2) == returned
