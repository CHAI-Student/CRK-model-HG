"""11-27 냉동 8세션과 CLOSE 보완 세 가지(yoona.md #freezer-review-20261127).

저장 트리거 판정 재생이다. 영상 재추론·프레임 재투표·트리거 재판정은 하지 않는다.
상품 번호는 구 92~103에서 1~12로 변환했다. 해결 안 된 모델/무게 문제도 고정한다.
"""
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from crk_model.core.profiles import FREEZER, REFRIGERATOR
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    VisionCandidate,
)
from crk_model.ledger.cross_zone import CrossZonePenaltyConfig
from crk_model.ledger.events import FreezerMovementEvidence, FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.freezer_close_checks import suppress_unsupported_multi_counts
from crk_model.ledger.freezer_returns import TakeLot, match_same_floor_return
from crk_model.ledger.journal import event_from_dict, event_to_dict
from crk_model.ledger.settler import CloseSettler

FIXTURE = json.loads((Path(__file__).parent / "fixtures" /
                      "freezer_sessions_20261127.json").read_text())
CASES = {case["source"].split("-")[1]: case for case in FIXTURE["sessions"]}
PROFILES = {i: FREEZER for i in range(1, 6)}


def recorded(number):
    return [event_from_dict(e) for e in CASES[number]["events"]]


PRODUCTS = tuple(ActiveProduct(**p) for p in FIXTURE["products"])
BY_CLASS = {p.class_id: p for p in PRODUCTS}


def settle(events, **kwargs):
    return CloseSettler(
        default_profile=FREEZER, active_products_provider=lambda: PRODUCTS,
        cross_zone=CrossZonePenaltyConfig(enabled=True), **kwargs,
    ).settle(events[0].session_id, events, PROFILES)


def class_counts(result):
    counts = Counter()
    for zone in result.zones:
        for pc in zone.products:
            counts[str(pc.product.class_id)] += pc.count
    return dict(counts)


def vc(cid, votes=10):
    return VisionCandidate(cid, 1.0, votes, .5)


@pytest.mark.parametrize("case", FIXTURE["sessions"], ids=lambda c: c["source"])
def test_recorded_20261127_sessions(case):
    events = [event_from_dict(e) for e in case["events"]]
    before = [event_to_dict(e) for e in events]
    result = settle(events)
    assert class_counts(result) == case["expected"]
    assert [z.zone for z in result.zones if z.status != "complete"] == \
        case["expected_non_complete_zones"]
    for note in case["expected_notes"]:
        assert note in result.notes
    for zone in result.zones:
        assert zone.weight_delta == pytest.approx(
            sum(e.delta_weight for e in events if e.zone == zone.zone))
        assert zone.trigger_count == sum(e.zone == zone.zone for e in events)
    assert [event_to_dict(e) for e in events] == before


@pytest.mark.parametrize("number", ["51", "60"])
def test_fixed_sessions_match_user_ground_truth(number):
    assert class_counts(settle(recorded(number))) == CASES[number]["ground_truth"]


def _multi_event():
    return next(e for e in recorded("33") if e.judgment.products)


def _suppress(event, profile=FREEZER):
    notes = []
    events, _ = suppress_unsupported_multi_counts([event], {}, profile, notes)
    result, = events
    return result, notes


def test_unsupported_multi_count_is_unbilled_with_its_weight_visible():
    result = settle(recorded("33"))
    assert not class_counts(result)
    assert "zone5:freezer_unbilled_weight_drop:unexplained=870.0g" in result.notes
    assert next(z for z in result.zones if z.zone == 5).status == "review"


@pytest.mark.parametrize("status", [JudgmentStatus.COMPLETE, JudgmentStatus.PARTIAL])
def test_multi_guard_removes_only_the_unsupported_sku(status):
    event = _multi_event()
    supported = ProductCount(BY_CLASS[9], 1)
    event = replace(event, judgment=replace(
        event.judgment, status=status, products=(*event.judgment.products, supported)))
    result, notes = _suppress(event)
    assert result.judgment.products == (supported,)
    assert result.judgment.status is JudgmentStatus.PARTIAL
    assert len(notes) == 1
    assert result.delta_weight == event.delta_weight


def test_close_cannot_recreate_a_removed_multi_count_with_a_weight_combo():
    event = _multi_event()
    supported = ProductCount(BY_CLASS[9], 1)
    event = replace(event, delta_weight=-1915.0, segments=(), judgment=replace(
        event.judgment, products=(*event.judgment.products, supported)),
        freezer_movement=replace(event.freezer_movement, channel_deltas=(-1915.0,),
                                stable_channel_deltas=(-1915.0,)))
    result = settle([event])
    assert class_counts(result) == {"9": 1}  # 9 + 12×5는 무게만 맞는 기존 오청구다.
    assert result.zones[0].status == "partial"
    assert not any("freezer_close_resolve_combo" in n for n in result.notes)
    # 보호는 마지막 재solve에만 적용한다. 전량 반납의 기존 순변화 차감은 유지한다.
    ret = TriggerEvent(event.session_id, event.zone, event.ts + 10, 1915.0, (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION))
    assert class_counts(settle([event, ret])) == {}


@pytest.mark.parametrize("condition", [
    "no_movement", "no_direction", "two_votes", "billed_direction", "top_votes",
    "tied_top", "single_count", "positive_delta", "error", "refrigerator",
])
def test_multi_count_is_kept_unless_all_three_evidence_conditions_hold(condition):
    event = _multi_event()
    profile = FREEZER
    if condition == "no_movement":
        event = replace(event, freezer_movement=None)
    elif condition in {"no_direction", "two_votes", "billed_direction"}:
        take = {"no_direction": (), "two_votes": (vc(9, 2),),
                "billed_direction": (vc(9, 8), vc(12, 3))}[condition]
        event = replace(event, freezer_movement=replace(event.freezer_movement,
                                                       take_candidates=take))
    elif condition in {"top_votes", "tied_top"}:
        event = replace(event, vision_candidates=(vc(9, 20), vc(12, 21 if
                        condition == "top_votes" else 20)))
    elif condition == "single_count":
        event = replace(event, judgment=replace(event.judgment, products=(
            replace(event.judgment.products[0], count=1),)))
    elif condition == "positive_delta":
        event = replace(event, delta_weight=1000.0)
    elif condition == "error":
        event = replace(event, status="error")
    else:
        profile = REFRIGERATOR
    result, notes = _suppress(event, profile)
    assert result == event
    assert not notes


def test_suppressed_multi_count_and_same_floor_return_do_not_create_a_bill():
    # ses-3-1795670834의 검토 시제품과 같은 형태: 5×2로 잘못 맞춘 취출 뒤 같은 층 반납.
    # 실제 세션 전체의 정답은 미확정이므로 이 테스트는 국소적인 상쇄/과청구만 검증한다.
    take = replace(_multi_event(), delta_weight=-725.0, judgment=JudgmentResult(
        JudgmentStatus.COMPLETE, (ProductCount(BY_CLASS[5], 2),), 1.0),
        vision_candidates=(vc(6, 51), vc(5, 26)),
        freezer_movement=FreezerMovementEvidence((vc(6, 19),), (), True, (-725.0,)))
    ret = replace(take, ts=take.ts + 10, delta_weight=730.0,
                  judgment=JudgmentResult(JudgmentStatus.NO_DETECTION),
                  freezer_return=FreezerReturnEvidence((), True, "video"),
                  freezer_movement=None)
    result = settle([take, ret])
    assert class_counts(result) == {}
    assert any("freezer_multi_count_unsupported" in n for n in result.notes)
    assert not any("freezer_unbilled_weight_drop" in n for n in result.notes)


def _return_case():
    return recorded("51")


@pytest.mark.parametrize("condition", [
    "not_visible", "two_votes", "other_floor", "not_stabilized", "ambiguous_weight",
])
def test_weight_mismatch_return_fallback_needs_every_condition(condition):
    events = _return_case()
    index = next(i for i, e in enumerate(events) if e.freezer_return is not None)
    ret = events[index]
    if condition in {"not_visible", "two_votes"}:
        events[index] = replace(ret, vision_candidates=tuple(
            replace(c, vote_count=0 if condition == "not_visible" else 2)
            if c.class_id == 1 else c for c in ret.vision_candidates))
    elif condition == "other_floor":
        events = [replace(e, zone=3) if e.delta_weight < 0 and e.zone == 2 else e
                  for e in events]
    elif condition == "not_stabilized":
        events[index] = replace(ret, freezer_return=replace(ret.freezer_return,
                                                          stabilized=False))
    else:
        take = next(e for e in events if e.zone == 2 and e.delta_weight < 0)
        duplicate = replace(take, ts=take.ts - .1, judgment=replace(take.judgment,
                            products=(ProductCount(BY_CLASS[8], 1),)))
        events.append(duplicate)
    result = settle(events)
    assert not any("freezer_return_same_floor_weight:vision=weight_mismatch" in n
                   for n in result.notes)
    assert class_counts(result).get("1") == 1


@pytest.mark.parametrize("delta, matched", [(540.0, True), (540.01, False)])
def test_same_floor_mismatch_fallback_uses_existing_25g_tolerance(delta, matched):
    lot = TakeLot(2, BY_CLASS[1], 1, 515.0)
    evidence = FreezerReturnEvidence((vc(6),), True, "return_direction")
    result = match_same_floor_return(evidence, delta, 2, [lot], 25.0,
                                     "weight_mismatch", {1})
    assert result == ([(lot, 1)] if matched else [])


def test_same_rejected_sku_cannot_be_retried_with_a_different_measurement():
    # BOCPD 890→900은 맞지만 안정 끝점 890→930은 안 맞는다. 다른 측정으로 재구제하지 않는다.
    take = TriggerEvent("s", 2, 0, -890, (), JudgmentResult(
        JudgmentStatus.COMPLETE, (ProductCount(BY_CLASS[9], 1),), 1.0),
        vision_candidates=(vc(9),), freezer_movement=FreezerMovementEvidence(
            (vc(9),), (), True, (-890,), stable_channel_deltas=(-890,)))
    ret = TriggerEvent("s", 2, 10, 900, (), JudgmentResult(JudgmentStatus.NO_DETECTION),
        vision_candidates=(vc(9),), freezer_return=FreezerReturnEvidence(
            (vc(9),), True, "return_direction"), freezer_movement=FreezerMovementEvidence(
                (), (vc(9),), True, (900,), stable_channel_deltas=(930,)))
    result = settle([take, ret])
    assert class_counts(result) == {"9": 1}
    assert "zone2:freezer_return_unresolved:weight_mismatch" in result.notes
    assert not any("freezer_return_same_floor_weight" in n for n in result.notes)


def _channel_protection(result):
    return any("freezer_close_channel_verified" in n for n in result.notes)


@pytest.mark.parametrize("combo", [True, False])
def test_channel_verified_complete_is_preserved_with_existing_failure_note(combo):
    result = settle(recorded("60"), vision_combo=combo)
    assert class_counts(result) == {"8": 1}
    assert "freezer_close_gate_failed:zone1:keep_incremental" in result.notes
    assert _channel_protection(result)


@pytest.mark.parametrize("condition", [
    "partial", "refit", "near_gate", "no_channels", "two_major_channels",
    "channel_mismatch", "not_stabilized", "another_claim", "another_non_skip",
])
def test_channel_protection_needs_every_condition(condition):
    take, noise = recorded("60")
    if condition == "partial":
        take = replace(take, judgment=replace(take.judgment, status=JudgmentStatus.PARTIAL))
    elif condition in {"refit", "near_gate"}:
        take = replace(take, judgment=replace(take.judgment, reason=condition))
    elif condition in {"no_channels", "two_major_channels", "channel_mismatch"}:
        channels = {"no_channels": (), "two_major_channels": (-250, -250),
                    "channel_mismatch": (9.375, -480.0)}[condition]
        take = replace(take, freezer_movement=replace(take.freezer_movement,
                                                     channel_deltas=channels))
    elif condition == "not_stabilized":
        take = replace(take, freezer_movement=replace(take.freezer_movement, stabilized=False))
    elif condition == "another_claim":
        noise = replace(noise, delta_weight=-21.7, judgment=take.judgment)
    else:
        noise = replace(noise, judgment=replace(noise.judgment, reason="forced_final_no_match"))
    result = settle([take, noise])
    assert not _channel_protection(result)


@pytest.mark.parametrize("channel_drop, protected", [(1020.0, True), (1020.01, False)])
def test_channel_protection_scales_count_gate(channel_drop, protected):
    take, noise = recorded("60")
    take = replace(take, delta_weight=-channel_drop, judgment=replace(
        take.judgment, products=(ProductCount(BY_CLASS[8], 2),)),
        freezer_movement=FreezerMovementEvidence((vc(8),), (), True, (-channel_drop,)))
    noise = replace(noise, delta_weight=49.5)
    result = settle([take, noise])
    assert _channel_protection(result) is protected  # gate_n(2) = 15 + 5 = 20g
    if protected:
        assert class_counts(result) == {"8": 2}


def test_cross_floor_return_keeps_its_existing_ledger_protection():
    take, _ = recorded("60")
    ret = TriggerEvent(take.session_id, 2, take.ts + 10, 500, (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION),
                       vision_candidates=(vc(8),),
                       freezer_return=FreezerReturnEvidence((vc(8),), True, "video"))
    result = settle([take, ret])
    assert class_counts(result) == {}
    assert not _channel_protection(result)
    assert "zone1:freezer_identity_ledger_preserved" in result.notes
