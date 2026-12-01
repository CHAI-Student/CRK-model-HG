"""종류 증거와 무게·반납의 경계: 같은 상품 반복, 겹친 관측, 모호 배정, 반납."""
from dataclasses import replace

import pytest

from crk_model.core.profiles import FREEZER, REFRIGERATOR
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    TakeWindow,
    VisionCandidate,
    WeightSegment,
)
from crk_model.ingest.loadcell import LoadcellAnalysis
from crk_model.ledger.events import FreezerMovementEvidence, FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.freezer_close_checks import recover_partial_count
from crk_model.ledger.freezer_returns import TakeLot, match_same_floor_take_bundle
from crk_model.ledger.freezer_take_windows import resolve_take_windows
from crk_model.perception.detector import Detection
from crk_model.perception.motion_direction import MotionDirectionConfig
from crk_model.perception.motion_evidence import MotionEvidence
from crk_model.perception.voting import VotingEnsemble
from crk_model.service.pipeline import TriggerPipeline, TriggerRequest
from crk_model.service.snapshot import ActiveProductStore

A = ActiveProduct("a", "A", 1, 500, 1000, 10)
B = ActiveProduct("b", "B", 2, 500, 1000, 10)
CA = VisionCandidate(1, .95, 20, .2)
CB = VisionCandidate(2, .85, 4, .04)
WA = TakeWindow("top", 1, 40, 50, 10, 5, .95)
WB = TakeWindow("top", 2, 70, 80, 10, 3, .9)


def take():
    return TriggerEvent("s", 1, 1, -1000, (),
                        JudgmentResult(JudgmentStatus.COMPLETE, (ProductCount(A, 2),), .95),
                        vision_candidates=(CA, CB), freezer_movement=FreezerMovementEvidence(
                            (CA, CB), (), True, (-500, -500), (), (-500, -500), (WA, WB)))


def resolve(events, products=(A, B), profile=FREEZER):
    return resolve_take_windows(events, {1: profile}, profile, products, [])


@pytest.mark.parametrize("weight_a, weight_b, count_a, count_b, channels", [
    (500, 500, 1, 1, (-500, -500)),
    (500, 800, 1, 2, (-500, -1600)),
    (460, 915, 1, 1, (-400, -975)),
])
def test_joint_assignment_preserves_types_and_uses_weight_for_quantity(
    weight_a, weight_b, count_a, count_b, channels,
):
    a, b = replace(A, unit_weight=weight_a), replace(B, unit_weight=weight_b)
    e = take()
    e = replace(e, delta_weight=sum(channels), freezer_movement=replace(
        e.freezer_movement, channel_deltas=channels, stable_channel_deltas=channels))
    out, zones = resolve([e], (a, b))
    assert zones == {1}
    assert [(pc.product.class_id, pc.count) for pc in out[0].judgment.products] == [
        (1, count_a), (2, count_b)]
    assert out[0].delta_weight == e.delta_weight


@pytest.mark.parametrize("condition", [
    "same_window", "different_cameras", "one_observation", "no_windows", "unstable",
    "stable_disagrees", "mixed_channels", "refrigerator", "out_of_stock", "ambiguous",
    "known_return", "positive", "weight_mismatch", "nonfinite", "error",
])
def test_joint_assignment_does_not_force_distinct_products(condition):
    e = take()
    m = e.freezer_movement
    products, profile, others = (A, B), FREEZER, []
    if condition == "same_window":
        m = replace(m, take_windows=(WA, replace(WB, first=45, last=55)))
    elif condition == "different_cameras":
        m = replace(m, take_windows=(WA, replace(WB, camera="side")))
    elif condition == "one_observation":
        m = replace(m, take_windows=(WA, replace(WB, votes=1)))
    elif condition == "no_windows":
        m = replace(m, take_windows=())
    elif condition == "unstable":
        m = replace(m, stabilized=False)
    elif condition == "stable_disagrees":
        m = replace(m, stable_channel_deltas=(-550, -450))
    elif condition == "mixed_channels":
        m = replace(m, channel_deltas=(-1500, 500), stable_channel_deltas=(-1500, 500))
    elif condition == "refrigerator":
        profile = REFRIGERATOR
    elif condition == "out_of_stock":
        products = (A, replace(B, stock_qty=0))
    elif condition == "ambiguous":
        products = (A, B, replace(B, class_id=3, product_id="c"))
        e = replace(e, vision_candidates=(CA, CB, replace(CB, class_id=3)))
        m = replace(m, take_windows=(WA, WB, replace(WB, class_id=3, first=90, last=100)))
    elif condition == "known_return":
        others = [replace(e, ts=0, zone=2)]
        e = replace(e, segments=(WeightSegment(2, 3, 500), WeightSegment(4, 5, -1500)))
        m = replace(m, return_candidates=(CA,))
    elif condition == "positive":
        e = replace(e, delta_weight=1000)
    elif condition == "weight_mismatch":
        e = replace(e, delta_weight=-800)
        m = replace(m, channel_deltas=(-400, -400), stable_channel_deltas=(-400, -400))
    elif condition == "nonfinite":
        m = replace(m, stable_channel_deltas=(float("nan"), -500))
    elif condition == "error":
        e = replace(e, status="error")
    e = replace(e, freezer_movement=m)
    out, _ = resolve([*others, e], products, profile)
    assert out[-1] == e


def test_same_sku_two_trays_remains_two_and_window_count_is_not_item_count():
    e = take()
    e = replace(e, vision_candidates=(CA,), freezer_movement=replace(
        e.freezer_movement, take_windows=(WA, replace(WB, class_id=1))))
    out, zones = resolve([e])
    assert out == [e] and not zones


@pytest.mark.parametrize("prior_delta", [None, -500, 125])
def test_minimum_identity_does_not_rebill_an_earlier_same_floor_action(prior_delta):
    e = take()
    e = replace(e, delta_weight=-1300, vision_candidates=(CA,),
                judgment=JudgmentResult(JudgmentStatus.NO_DETECTION,
                    reason="vision_first_identity_partial+vision_first_identity_partial"),
                freezer_movement=replace(e.freezer_movement,
                    channel_deltas=(-650, -650), stable_channel_deltas=(-650, -650),
                    take_windows=(WA,), take_candidates=(CA,)))
    events = [e] if prior_delta is None else [replace(e, ts=0, delta_weight=prior_delta), e]
    out, _ = resolve(events)
    assert bool(out[-1].judgment.products) == (prior_delta is None)
    if prior_delta is None:
        assert out[-1].judgment.products[0].count == 1
        assert out[-1].judgment.strategy == "freezer_take_identity_minimum"


def test_unassigned_tray_weight_does_not_inflate_remaining_product():
    e = take()
    e = replace(e, judgment=replace(e.judgment, status=JudgmentStatus.PARTIAL,
                                   products=(ProductCount(A, 1),)))
    assert recover_partial_count([e], {1: FREEZER}, FREEZER, []) == [e]
    single = replace(e, freezer_movement=replace(e.freezer_movement, take_candidates=(CA,)))
    out = recover_partial_count([single], {1: FREEZER}, FREEZER, [])
    assert out[0].judgment.products[0].count == 2


@pytest.mark.parametrize("condition", [
    "correct", "different_floor", "unknown_identity", "not_stable", "partial_return",
    "intervening_movement", "already_partly_returned", "no_new_evidence", "nonfinite",
    "take_baseline_missing", "return_baseline_missing", "return_baseline_nonfinite",
    "return_baseline_conflict", "endpoint_pair_conflict",
])
def test_bundle_return_requires_complete_same_floor_history(condition):
    source, _ = resolve([take()])
    e = source[0]
    ret = TriggerEvent("s", 1, 10, 1000, (), JudgmentResult(JudgmentStatus.NO_DETECTION),
                       freezer_movement=FreezerMovementEvidence(
                           (), (CA, CB), True, (500, 500), (), (500, 500)),
                       freezer_return=FreezerReturnEvidence((CA, CB), True, "video"))
    lots = [TakeLot(1, A, 1, 500), TakeLot(1, B, 1, 500)]
    if condition == "different_floor":
        ret = replace(ret, zone=2)
    elif condition == "unknown_identity":
        ret = replace(ret, freezer_return=replace(ret.freezer_return, candidates=(CA,)))
    elif condition == "not_stable":
        ret = replace(ret, freezer_return=replace(ret.freezer_return, stabilized=False))
    elif condition == "partial_return":
        ret = replace(ret, delta_weight=500)
    elif condition == "intervening_movement":
        source.append(replace(e, ts=5, delta_weight=-100))
    elif condition == "already_partly_returned":
        lots[0].remaining = 0
    elif condition == "no_new_evidence":
        source[0] = replace(e, freezer_movement=replace(e.freezer_movement, take_windows=()))
    elif condition == "nonfinite":
        source[0] = replace(e, delta_weight=float("nan"))
    elif condition == "take_baseline_missing":
        source[0] = replace(e, freezer_movement=replace(
            e.freezer_movement, stable_channel_deltas=()))
    elif condition == "return_baseline_missing":
        ret = replace(ret, freezer_movement=None)
    elif condition == "return_baseline_nonfinite":
        ret = replace(ret, freezer_movement=replace(
            ret.freezer_movement, stable_channel_deltas=(500, float("nan"))))
    elif condition == "return_baseline_conflict":
        ret = replace(ret, freezer_movement=replace(
            ret.freezer_movement, stable_channel_deltas=(500, 250)))
    elif condition == "endpoint_pair_conflict":
        # 각 분석값과 끝점은 20g 차이지만, 양쪽 끝점을 비교하면 40g 불일치다.
        source[0] = replace(e, freezer_movement=replace(
            e.freezer_movement, stable_channel_deltas=(-500, -480)))
        ret = replace(ret, freezer_movement=replace(
            ret.freezer_movement, stable_channel_deltas=(500, 520)))
    result = match_same_floor_take_bundle(ret, source, lots, 25, 50)
    assert bool(result) == (condition == "correct")
    # 매칭 탐색 자체가 이력을 소진하지 않는다.
    assert lots[1].remaining == 1


@pytest.mark.parametrize("condition", ["take", "return", "stationary", "gap", "one_anchor", "held"])
def test_geometry_can_use_low_confidence_but_identity_needs_two_anchors(condition):
    ev = MotionEvidence(direction_config=MotionDirectionConfig(boundary_px=300))
    ys = [200, 210, 220, 230, 240, 250]
    if condition == "return":
        ys.reverse()
    elif condition == "stationary":
        ys = [200] * 6
    for i, y in enumerate(ys):
        pos = i if condition == "held" else 40 + (i * 20 if condition == "gap" else i)
        conf = .9 if i == 1 or (i == 4 and condition != "one_anchor") else .4
        ev.observe("top", [Detection(1, conf, bbox=(50, y-10, 90, y+10))], pos=pos)
    if condition == "held":
        ev.observe("top", [Detection(1, .4, bbox=(50, 240, 90, 260))], pos=100)
    windows = ev.take_windows({"top": .7})
    assert bool(windows) == (condition == "take")
    if windows:
        assert windows[0].votes == 2 and windows[0].observations == 6
        # 경계를 넘지 않은 취출 근거를 반납 후보에 재사용하지 않는다.
        assert not ev.action_frames({"top": .7})[0]["return"]


@pytest.mark.parametrize("profile, delta, restored", [
    (FREEZER, -1000, True), (FREEZER, 1000, False), (REFRIGERATOR, -1000, False),
])
def test_live_pipeline_promotes_only_negative_freezer_take_share_candidate(
    profile, delta, restored,
):
    scenes = [[] for _ in range(40)]
    scenes += [[Detection(1, .95, bbox=(50, 180+i*2, 90, 220+i*2))] for i in range(20)]
    scenes += [[] for _ in range(20)]
    scenes += [[Detection(2, .9 if i in (1, 4) else .4,
                          bbox=(50, 200+i*10, 90, 220+i*10))] for i in range(6)]
    it = iter(scenes)

    class Detector:
        def detect(self, frame, allowed_class_ids=None):
            return next(it)

    class Analyzer:
        def analyze(self, samples):
            return LoadcellAnalysis(delta, (), True, 2000)

    store = ActiveProductStore()
    store.update((A, B))
    pipeline = TriggerPipeline(
        Detector(), {1: profile}, store, analyzer_factory=lambda _: Analyzer(),
        motion_evidence_enabled=True,
        freezer_direction_configs={"top": MotionDirectionConfig(boundary_px=300)},
        voting_params={"entry_conf_top": .7, "conf_floor": 0, "min_vote_count": 2,
                       "min_vote_share": .2, "min_vote_ratio": .05},
    )
    frames = [[[10 if i % 2 == 0 else 200] * 4 for _ in range(4)] for i in range(len(scenes))]
    outcome = pipeline.process("s", TriggerRequest(1, {"top": frames}, [], 0))
    assert outcome.event.status == "ok", outcome.event.judgment.reason
    assert (2 in {c.class_id for c in outcome.event.vision_candidates}) == restored
    if restored:
        assert "freezer_take_candidate_restored:class2" in outcome.trace.reason_codes


def test_share_restoration_does_not_bypass_confidence_floor():
    voting = VotingEnsemble(min_vote_count=2, min_vote_share=.5, conf_floor=.8)
    for _ in range(20):
        voting.add_frame("top", [Detection(1, .99)])
    for _ in range(2):
        voting.add_frame("top", [Detection(2, .8)])
    assert voting.debug_summary()[2]["rejected_by"] == "share"
    assert not voting.share_rejected_candidates({2})
