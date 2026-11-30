"""11-30 저장 후보·채널 재생. 영상 재추론과 실제 OPEN 재고 재생은 아니다."""
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from crk_model.core.profiles import FREEZER, REFRIGERATOR
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
)
from crk_model.ingest.loadcell import ChannelTerminalLevel, ChannelWeightEvent, LoadcellAnalysis
from crk_model.ledger.cross_zone import CrossZonePenaltyConfig
from crk_model.ledger.events import FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.freezer_vision_identity import (
    preserve_take_identity,
    recover_unassigned_trays,
    resolve_shared_take_order,
)
from crk_model.ledger.journal import event_from_dict, event_to_dict
from crk_model.ledger.settler import CloseSettler
from crk_model.service.pipeline import TriggerPipeline, TriggerRequest
from crk_model.service.snapshot import ActiveProductStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures" /
                      "freezer_sessions_20261130.json").read_text())
CASES = {c["source"].split("-")[1]: c for c in FIXTURE["sessions"]}
PRODUCTS = tuple(ActiveProduct(**p) for p in FIXTURE["products"])
BY_CLASS = {p.class_id: p for p in PRODUCTS}
PROFILES = {i: FREEZER for i in range(1, 6)}
CFG = CrossZonePenaltyConfig(enabled=True)


def recorded(number):
    return [event_from_dict(e) for e in CASES[number]["events"]]


def settle(events):
    return CloseSettler(default_profile=FREEZER, cross_zone=CFG,
                        active_products_provider=lambda: PRODUCTS).settle(
        events[0].session_id, events, PROFILES)


def counts(result):
    out = Counter()
    for z in result.zones:
        for pc in z.products:
            out[str(pc.product.class_id)] += pc.count
    return dict(out)


def preserve(events, products=PRODUCTS, profile=FREEZER, **kwargs):
    notes = []
    out, zones = preserve_take_identity(events, {}, profile, products, notes, **kwargs)
    return out, zones, notes


@pytest.mark.parametrize("number", ["2", "5", "10", "13"])
def test_recorded_sessions(number):
    events = recorded(number)
    original = [event_to_dict(e) for e in events]
    result = settle(events)
    assert counts(result) == CASES[number]["expected"]
    if number != "5":
        assert counts(result) == CASES[number]["ground_truth"]
    for z in result.zones:
        assert z.weight_delta == pytest.approx(
            sum(e.delta_weight for e in events if e.zone == z.zone))
        assert z.trigger_count == sum(e.zone == z.zone for e in events)
    assert [event_to_dict(e) for e in events] == original


def test_preserved_goods_remain_partial_and_do_not_return_to_feet_at_close():
    result = settle(recorded("13"))
    z = next(z for z in result.zones if z.zone == 5)
    assert z.status == "partial"
    assert [(pc.product.class_id, pc.count) for pc in z.products] == [(9, 3)]
    assert any("freezer_vision_count_preserved:class9x2:rejected=class12x9" in n
               for n in result.notes)
    assert not any("freezer_close_resolve_combo:zone5" in n for n in result.notes)


def test_shared_video_does_not_bill_yonggari_on_both_floors():
    result = settle(recorded("10"))
    by_zone = {z.zone: [(pc.product.class_id, pc.count) for pc in z.products] for z in result.zones}
    assert by_zone[4] == [(4, 1)]
    assert by_zone[5] == [(7, 2)]
    assert next(z for z in result.zones if z.zone == 4).status == "partial"
    assert any("freezer_shared_take_order:class4x1" in n for n in result.notes)


def test_unexplained_two_channel_drop_is_not_guessed_from_two_labels():
    events = recorded("5")
    assert {c.class_id for c in events[0].vision_candidates} == {2, 3}
    result = settle(events)
    assert not counts(result)
    assert next(z for z in result.zones if z.zone == 1).status == "review"
    assert "zone1:freezer_unbilled_weight_drop:unexplained=1787.5g" in result.notes
    assert "zone1:freezer_multi_tray_unresolved:stable_channel_evidence_missing" in result.notes


def unassigned(drop=1470.):
    """층 합산 복구의 조건 검증용 가상 측정. 실제 ses-5 무게를 고친 자료가 아니다."""
    e = recorded("5")[0]
    channels = (-drop * 2 / 3, -drop / 3)
    return replace(e, delta_weight=-drop, segments=(), freezer_movement=replace(
        e.freezer_movement, channel_deltas=channels, stable_channel_deltas=channels))


@pytest.mark.parametrize("drop, expected", [(1470., {"2": 1, "3": 1}),
                                           (2220., {"2": 2, "3": 1})])
def test_unique_floor_combination_does_not_need_a_sku_for_each_tray(drop, expected):
    e = unassigned(drop)
    original = event_to_dict(e)
    result = settle([e])
    assert counts(result) == expected
    assert result.zones[0].status == "partial"
    assert result.zones[0].weight_delta == -drop
    assert any("freezer_multi_tray_zone_resolved" in n for n in result.notes)
    assert event_to_dict(e) == original


@pytest.mark.parametrize("returned, extra_take, expected", [
    ((2,), False, {"3": 1}),
    ((3,), False, {"2": 1}),
    ((2, 3), False, {}),
    ((), True, {"2": 2, "3": 1}),
    ((2,), True, {"2": 1, "3": 1}),
])
def test_floor_recovery_keeps_later_same_floor_returns_and_takes(returned, extra_take, expected):
    e = unassigned()
    candidates = {c.class_id: c for c in e.vision_candidates}
    events = [e]
    for i, cid in enumerate(returned):
        events.append(TriggerEvent(
            e.session_id, e.zone, e.ts + 100 * (i + 1), BY_CLASS[cid].unit_weight, (),
            JudgmentResult(JudgmentStatus.NO_DETECTION),
            vision_candidates=(candidates[cid],),
            freezer_return=FreezerReturnEvidence((candidates[cid],), True, "return_direction"),
        ))
    if extra_take:
        events.append(replace(
            e, ts=e.ts + 300, delta_weight=-750.,
            judgment=JudgmentResult(JudgmentStatus.COMPLETE, (ProductCount(BY_CLASS[2], 1),),
                                    1., "freezer_vision_first_single"),
            freezer_movement=replace(e.freezer_movement, channel_deltas=(-750., 0.),
                                     stable_channel_deltas=(-750., 0.)),
        ))
    original = [event_to_dict(event) for event in events]
    result = settle(events)
    assert counts(result) == expected
    assert any("freezer_multi_tray_zone_resolved" in n for n in result.notes)
    assert [event_to_dict(event) for event in events] == original


@pytest.mark.parametrize("drop, reason", [(1455., "count_ambiguous"),
                                         (1500., "count_ambiguous"),
                                         (1787.5, "weight_no_fit")])
def test_floor_sum_does_not_force_both_observed_labels_to_be_billed(drop, reason):
    result = settle([unassigned(drop)])
    assert not counts(result)
    assert f"zone1:freezer_multi_tray_unresolved:{reason}" in result.notes


@pytest.mark.parametrize("condition", [
    "missing_endpoints", "unstable", "endpoint_total_conflict", "mixed_channels",
    "another_floor", "three_candidates", "carried", "no_take", "existing_claim",
])
def test_floor_recovery_requires_complete_unambiguous_context(condition):
    e = unassigned()
    m = e.freezer_movement
    if condition == "missing_endpoints":
        m = replace(m, stable_channel_deltas=())
    elif condition == "unstable":
        m = replace(m, stabilized=False)
    elif condition == "endpoint_total_conflict":
        m = replace(m, stable_channel_deltas=tuple(d + 15. for d in m.channel_deltas))
    elif condition == "mixed_channels":
        m = replace(m, channel_deltas=(-1570., 100.), stable_channel_deltas=(-1570., 100.))
    elif condition == "three_candidates":
        c = replace(e.vision_candidates[0], class_id=12, vote_count=10)
        e = replace(e, vision_candidates=(*e.vision_candidates, c))
    elif condition == "carried":
        e = replace(e, vision_candidates=tuple(replace(c, head_votes=5)
                                              for c in e.vision_candidates))
    elif condition == "no_take":
        m = replace(m, take_candidates=())
    elif condition == "existing_claim":
        e = replace(e, judgment=replace(e.judgment, products=(ProductCount(BY_CLASS[2], 1),)))
    e = replace(e, freezer_movement=m)
    events = [e]
    if condition == "another_floor":
        events.append(replace(e, zone=2))
    notes = []
    out, zones = recover_unassigned_trays(events, {}, FREEZER, PRODUCTS, notes)
    assert out == events
    assert not zones


def test_large_single_sku_allocation_is_not_hidden_by_a_search_limit():
    # 210g×7과 210g×3+840g×1 모두 1470g이다. SKU당 여섯 개만 탐색하면
    # 앞의 진짜 대안을 놓치고 두 종류 조합을 유일한 해로 오인한다.
    products = tuple(replace(p, unit_weight={2: 210., 3: 840.}.get(p.class_id, p.unit_weight))
                     for p in PRODUCTS)
    notes = []
    e = unassigned()
    out, zones = recover_unassigned_trays([e], {}, FREEZER, products, notes)
    assert out == [e] and not zones
    assert "zone1:freezer_multi_tray_unresolved:count_ambiguous" in notes


@pytest.mark.parametrize("condition", [
    "refrigerator", "unstable", "missing_endpoints", "two_drops", "mixed_channels",
    "endpoint_disagreement", "endpoint_second_drop", "nonfinite", "no_take", "weak_take",
    "carried", "weak_confidence", "tied_votes", "stock_short", "already_same_identity",
    "one_item_claim", "multiple_kind_claim", "outside_band", "error",
])
def test_identity_preservation_requires_independent_evidence(condition):
    e = recorded("13")[0]
    m, profile, products = e.freezer_movement, FREEZER, PRODUCTS
    if condition == "refrigerator":
        profile = REFRIGERATOR
    elif condition == "unstable":
        m = replace(m, stabilized=False)
    elif condition == "missing_endpoints":
        m = replace(m, stable_channel_deltas=())
    elif condition in {"two_drops", "mixed_channels", "endpoint_disagreement",
                       "endpoint_second_drop", "nonfinite", "outside_band"}:
        values = {
            "two_drops": ((-890., -890.), (-890., -890.)),
            "mixed_channels": ((-1780., 900.), (-1780., 900.)),
            "endpoint_disagreement": ((-1780.,), (-1830.,)),
            "endpoint_second_drop": ((-1780., 40.), (-1780., 60.)),
            "nonfinite": ((float("nan"),), (-1780.,)),
            "outside_band": ((-1769.,), (-1769.,)),
        }
        channel, stable = values[condition]
        m = replace(m, channel_deltas=channel, stable_channel_deltas=stable)
    elif condition in {"no_take", "weak_take"}:
        m = replace(m, take_candidates=(() if condition == "no_take" else
                    tuple(replace(c, vote_count=2) for c in m.take_candidates)))
    elif condition in {"carried", "weak_confidence", "tied_votes"}:
        top, *others = e.vision_candidates
        top = replace(top, **{
            "carried": {"head_votes": 5}, "weak_confidence": {"confidence": .1},
            "tied_votes": {"vote_count": others[0].vote_count},
        }[condition])
        e = replace(e, vision_candidates=(top, *others))
    elif condition == "stock_short":
        products = tuple(replace(p, stock_qty=1) if p.class_id == 9 else p for p in PRODUCTS)
    elif condition == "already_same_identity":
        e = replace(e, judgment=replace(e.judgment, products=(ProductCount(BY_CLASS[9], 2),)))
    elif condition == "one_item_claim":
        e = replace(e, judgment=replace(e.judgment, products=(ProductCount(BY_CLASS[12], 1),)))
    elif condition == "multiple_kind_claim":
        e = replace(e, judgment=replace(e.judgment, products=(
            *e.judgment.products, ProductCount(BY_CLASS[4], 1))))
    else:
        e = replace(e, status="error")
    e = replace(e, freezer_movement=m)
    out, zones, notes = preserve([e], products, profile)
    assert out == [e]
    assert not zones and not notes


@pytest.mark.parametrize("drop, changed", [
    (1810., False), (1809.99, True), (1770., True), (1769.99, False),
])
def test_count_band_does_not_widen_complete_gate(drop, changed):
    e = recorded("13")[0]
    e = replace(e, delta_weight=-drop, freezer_movement=replace(
        e.freezer_movement, channel_deltas=(-drop,), stable_channel_deltas=(-drop,)))
    out, zones, _ = preserve([e])
    assert bool(zones) is changed
    assert out[0].judgment.status is (JudgmentStatus.PARTIAL if changed else e.judgment.status)


def test_genuine_two_of_the_same_product_are_preserved():
    e = recorded("13")[0]
    e = replace(e, delta_weight=-1830., judgment=JudgmentResult(
        JudgmentStatus.COMPLETE, (ProductCount(BY_CLASS[9], 2),), 1.,
        "freezer_vision_first_single"),
        freezer_movement=replace(e.freezer_movement, channel_deltas=(-1830.,),
                                 stable_channel_deltas=(-1830.,)))
    assert counts(settle([e])) == {"9": 2}
    assert preserve([e])[0] == [e]


def ordered_pair():
    pair = [e for e in recorded("10") if e.zone in (4, 5)]
    return preserve(pair)[0]


@pytest.mark.parametrize("condition", [
    "disabled", "no_order", "opposite_order", "no_take", "overlapping_drops",
    "missing_segments", "different_weight", "carried", "weak_confidence", "ambiguous_pair",
])
def test_shared_order_needs_a_unique_compatible_pair(condition):
    earlier, later = ordered_pair()
    cfg, products = CFG, PRODUCTS
    if condition == "disabled":
        cfg = replace(CFG, enabled=False)
    elif condition in {"no_order", "opposite_order", "no_take"}:
        changes = {"no_order": {"take_order": ()}, "opposite_order": {"take_order": (7, 4)},
                   "no_take": {"take_candidates": ()}}[condition]
        earlier = replace(earlier, freezer_movement=replace(earlier.freezer_movement, **changes))
    elif condition == "overlapping_drops":
        earlier = replace(earlier, segments=later.segments)
    elif condition == "missing_segments":
        earlier = replace(earlier, segments=())
    elif condition == "different_weight":
        products = tuple(replace(p, unit_weight=500.) if p.class_id == 4 else p for p in PRODUCTS)
    elif condition in {"carried", "weak_confidence"}:
        earlier = replace(earlier, vision_candidates=tuple(
            replace(c, **({"head_votes": 5} if condition == "carried" else {"confidence": .1}))
            if c.class_id == 4 else c for c in earlier.vision_candidates))
    pair = [earlier, later]
    if condition == "ambiguous_pair":
        pair.append(replace(earlier, zone=2))
    notes = []
    out, zones = resolve_shared_take_order(pair, {}, FREEZER, products, notes, cfg)
    assert out == pair
    assert not zones and not notes


def test_preserved_claim_can_still_be_cancelled_by_same_floor_return():
    e = recorded("13")[0]
    ret = TriggerEvent(e.session_id, e.zone, e.ts + 100, 1780., (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION),
                       freezer_return=FreezerReturnEvidence((e.vision_candidates[0],), True,
                                                            "return_direction"))
    assert counts(settle([e, ret])) == {}


def test_existing_confidence_setting_can_disable_preservation():
    e = recorded("13")[0]
    assert preserve([e], min_confidence=1.01)[0] == [e]


def test_unstable_baseline_and_partial_collision_are_reported(monkeypatch):
    e = recorded("5")[0]
    analysis = LoadcellAnalysis(
        e.delta_weight, e.segments, True, 0.,
        events=(ChannelWeightEvent(0, -1395., ()), ChannelWeightEvent(1, -392.5, ())),
        terminal_levels=(ChannelTerminalLevel(0, -5., -1400., 25., 5.),
                         ChannelTerminalLevel(1, 0., -390., 5., 5.)),
    )

    def vision(pipeline, request, profile, snapshot, delta, trace):
        trace.directional_candidates["take"] = e.freezer_movement.take_candidates
        return e.vision_candidates

    monkeypatch.setattr(TriggerPipeline, "_run_vision", vision)
    store = ActiveProductStore()
    store.update(PRODUCTS)
    pipeline = TriggerPipeline(
        object(), PROFILES, store,
        analyzer_factory=lambda profile: SimpleNamespace(analyze=lambda samples: analysis),
    )
    outcome = pipeline.process(e.session_id, TriggerRequest(1, {}, (), e.ts))
    assert outcome.event.status == "ok"
    assert not outcome.event.judgment.products
    assert "freezer_weight_baseline_unstable:ch0:span=25.0g:limit=10.0g" \
        in outcome.trace.reason_codes
    assert "freezer_multi_tray_identity_collision" in outcome.trace.reason_codes
    assert outcome.trace.active_products == PRODUCTS
