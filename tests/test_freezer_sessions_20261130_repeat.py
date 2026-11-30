"""동일 동작 재시험: 실제 상품 스냅샷·원본 로드셀로 트리거→CLOSE까지 재생한다.

영상 추론은 저장된 전체/방향 후보로 대체한다. 사용자 정답은 판정 입력에 넣지 않는다.
"""
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from crk_model.core.profiles import FREEZER
from crk_model.core.types import ActiveProduct, JudgmentResult, JudgmentStatus
from crk_model.ingest.bocpd import BocpdLoadcellAnalyzer
from crk_model.ingest.loadcell import LoadcellSample
from crk_model.ledger.cross_zone import CrossZonePenaltyConfig
from crk_model.ledger.events import FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.freezer_vision_identity import (
    channel_supported_partial,
    recover_take_supported_combo,
    resolve_shared_take_order,
)
from crk_model.ledger.journal import event_from_dict, event_to_dict
from crk_model.ledger.settler import CloseSettler
from crk_model.service.pipeline import TriggerPipeline, TriggerRequest
from crk_model.service.snapshot import ActiveProductStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures" /
                      "freezer_sessions_20261130_repeat.json").read_text())
CASES = FIXTURE["sessions"]
PROFILES = {i: FREEZER for i in range(1, 6)}


def recorded(index):
    case = CASES[index]
    return ([event_from_dict(e) for e in case["events"]],
            tuple(ActiveProduct(**p) for p in case["products"]))


def settle(events, products):
    return CloseSettler(default_profile=FREEZER, cross_zone=CrossZonePenaltyConfig(enabled=True),
                        active_products_provider=lambda: products).settle(
        events[0].session_id, events, PROFILES)


def counts(result):
    result_counts = Counter()
    for z in result.zones:
        for pc in z.products:
            result_counts[str(pc.product.class_id)] += pc.count
    return dict(result_counts)


@pytest.mark.parametrize("index", range(3))
@pytest.mark.parametrize("raw_loadcells", [False, True])
def test_repeated_actions_reach_correct_final_products(index, raw_loadcells, monkeypatch):
    events, products = recorded(index)
    if raw_loadcells:
        saved = {(e.zone, e.ts): e for e in events}

        def vision(pipeline, req, profile, snapshot, delta, trace):
            e = saved[req.zone, req.ts]
            m = e.freezer_movement
            trace.directional_candidates = {
                "take": m.take_candidates, "return": m.return_candidates}
            trace.directional_take_order = m.take_order
            return e.vision_candidates

        monkeypatch.setattr(TriggerPipeline, "_run_vision", vision)
        store = ActiveProductStore()
        store.update(products)
        pipeline = TriggerPipeline(object(), PROFILES, store,
                                   analyzer_factory=BocpdLoadcellAnalyzer)
        rebuilt = []
        for e, trace in zip(events, CASES[index]["traces"], strict=True):
            samples = [LoadcellSample(s["ts"], tuple(s["values"]))
                       for s in trace["loadcell_samples"]]
            outcome = pipeline.process(e.session_id, TriggerRequest(
                e.zone, {}, samples, e.ts, video_paths=dict(e.video_paths),
                change_timestamps=e.change_timestamps))
            assert outcome.event.delta_weight == pytest.approx(e.delta_weight)
            assert outcome.event.freezer_movement == e.freezer_movement
            rebuilt.append(outcome.event)
        events = rebuilt
    original = [event_to_dict(e) for e in events]
    result = settle(events, products)
    assert counts(result) == CASES[index]["expected"]
    assert [event_to_dict(e) for e in events] == original
    for z in result.zones:
        assert z.weight_delta == pytest.approx(
            sum(e.delta_weight for e in events if e.zone == z.zone))


@pytest.mark.parametrize("condition", [
    "same_sku_fits", "ambiguous", "one_take_identity", "stable_disagrees", "another_floor",
])
def test_two_labels_do_not_override_a_supported_or_ambiguous_count(condition):
    events, products = recorded(0)
    e = events[0]
    m = e.freezer_movement
    if condition in {"same_sku_fits", "ambiguous"}:
        drop = 1500. if condition == "same_sku_fits" else 1455.
        m = replace(m, channel_deltas=(-drop, -10.), stable_channel_deltas=(-drop, -10.))
        e = replace(e, delta_weight=-drop-10.)
    elif condition == "one_take_identity":
        m = replace(m, take_candidates=m.take_candidates[:1])
    elif condition == "stable_disagrees":
        m = replace(m, stable_channel_deltas=(-1490., -10.))
    e = replace(e, freezer_movement=m)
    events = [e]
    if condition == "another_floor":
        events.append(replace(e, zone=2))
    out, zones = recover_take_supported_combo(events, PROFILES, FREEZER, products, [])
    assert out == events and not zones


@pytest.mark.parametrize("condition", [
    "order_missing", "contradictory_order", "outside_near_weight", "stable_missing",
    "unrelated_claim", "third_take_candidate",
])
def test_shared_order_cannot_force_a_floor_assignment(condition):
    events, products = recorded(1)
    earlier, later = events[:2]
    if condition in {"order_missing", "contradictory_order"}:
        order = () if condition == "order_missing" else (7, 4)
        later = replace(later, freezer_movement=replace(later.freezer_movement, take_order=order))
    elif condition == "outside_near_weight":
        earlier = replace(earlier, delta_weight=-437.4, freezer_movement=replace(
            earlier.freezer_movement, channel_deltas=(-444.9, 7.5),
            stable_channel_deltas=(-444.9, 10.)))
    elif condition == "stable_missing":
        later = replace(later, freezer_movement=replace(
            later.freezer_movement, stable_channel_deltas=()))
    elif condition == "unrelated_claim":
        other = next(p for p in products if p.class_id == 12)
        pc = replace(later.judgment.products[0], product=other)
        later = replace(later, judgment=replace(later.judgment, products=(pc,)))
    else:
        m = later.freezer_movement
        later = replace(later, freezer_movement=replace(
            m, take_candidates=(*m.take_candidates, replace(m.take_candidates[0], class_id=6))))
    pair = [earlier, later]
    out, zones = resolve_shared_take_order(
        pair, PROFILES, FREEZER, products, [], CrossZonePenaltyConfig(enabled=True))
    assert out == pair and not zones


@pytest.mark.parametrize("condition", [
    "not_near_gate", "no_take", "other_take", "outside_near", "extra_drop", "carried",
])
def test_existing_partial_is_preserved_only_with_current_take_evidence(condition):
    events, _ = recorded(2)
    e = next(e for e in events if e.zone == 5)
    if condition == "not_near_gate":
        e = replace(e, judgment=replace(e.judgment, reason="vision_first_identity_partial"))
    elif condition in {"no_take", "other_take"}:
        m = e.freezer_movement
        taking = () if condition == "no_take" else (
            *m.take_candidates, replace(m.take_candidates[0], class_id=12))
        e = replace(e, freezer_movement=replace(m, take_candidates=taking))
    elif condition == "outside_near":
        e = replace(e, delta_weight=-2699.9, freezer_movement=replace(
            e.freezer_movement, channel_deltas=(-5., -2694.9),
            stable_channel_deltas=(-5., -2694.9)))
    elif condition == "carried":
        e = replace(e, vision_candidates=tuple(replace(c, head_votes=5)
                                              for c in e.vision_candidates))
    group = [e]
    if condition == "extra_drop":
        group.append(replace(e, ts=e.ts+100, delta_weight=-900.,
                             judgment=JudgmentResult(JudgmentStatus.NO_DETECTION)))
    pc = e.judgment.products[0]
    assert not channel_supported_partial(group, FREEZER, pc.product, pc.count)


@pytest.mark.parametrize("index, cid, returned_count", [
    (0, 2, 1), (0, 3, 1), (1, 4, 1), (1, 7, 2), (2, 9, 1), (2, 9, 3),
])
def test_repeat_fixes_still_allow_later_same_floor_returns(index, cid, returned_count):
    events, products = recorded(index)
    zones = {0: {2: 1, 3: 1}, 1: {4: 4, 7: 5}, 2: {9: 5}}
    zone = zones[index][cid]
    take = next(e for e in events if e.zone == zone and e.freezer_movement)
    cand = next(c for c in take.vision_candidates if c.class_id == cid)
    p = next(p for p in products if p.class_id == cid)
    return_weight = p.unit_weight * returned_count
    if index in (1, 2) and returned_count == CASES[index]["expected"][str(cid)]:
        # 실제 꺼냈던 묶음을 그대로 돌려놓는 가정: 등록 합계가 아닌 취출 채널
        # 실측을 쓴다. 예: 핫도그는 475g 등록이지만 이 기록의 취출 실측은 445g.
        return_weight = -min(take.freezer_movement.channel_deltas)
    ret = TriggerEvent(take.session_id, zone, max(e.ts for e in events)+100,
                       return_weight, (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(cand,),
                       freezer_return=FreezerReturnEvidence((cand,), True, "return_direction"))
    expected = dict(CASES[index]["expected"])
    expected[str(cid)] -= returned_count
    expected = {key: n for key, n in expected.items() if n}
    assert counts(settle([*events, ret], products)) == expected
