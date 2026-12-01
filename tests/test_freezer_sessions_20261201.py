"""실측 로드셀 + 저장된 이동 진단/진입 통과 관측으로 후보→CLOSE 재생.

저신뢰 bbox 전체와 영상은 없으므로 모델/트랙 재추론을 주장하지 않는다.
새 take_windows는 저장된 이동 구간과 같은 종류의 통과 관측으로 재구성한다.
"""
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from crk_model.core.profiles import FREEZER
from crk_model.core.types import ActiveProduct, JudgmentResult, JudgmentStatus, VisionCandidate
from crk_model.ingest.bocpd import BocpdLoadcellAnalyzer
from crk_model.ingest.loadcell import LoadcellSample
from crk_model.ledger.archive import _event_to_dict
from crk_model.ledger.cross_zone import CrossZonePenaltyConfig
from crk_model.ledger.events import FreezerMovementEvidence, FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.journal import event_from_dict, event_to_dict
from crk_model.ledger.settler import CloseSettler
from crk_model.perception.detector import Detection
from crk_model.perception.motion_evidence import take_windows_for_track
from crk_model.perception.voting import VotingEnsemble
from crk_model.service.pipeline import TriggerPipeline, TriggerRequest
from crk_model.service.snapshot import ActiveProductStore

CASES = json.loads((Path(__file__).parent / "fixtures" /
                    "freezer_sessions_20261201.json").read_text())["sessions"]
PROFILES = {z: FREEZER for z in range(1, 6)}


def vision_material(trace):
    # freezer.env.example의 결합/최소표 설정. 입력 검출은 이미 운영 진입 컷 통과분이다.
    voting = VotingEnsemble(min_vote_count=2, min_vote_ratio=.02, min_vote_share=.1,
                            conf_floor=0, top_weight=.7, side_weight=.3, top_only_weight=.8)
    frames = trace["frame_detections"] or []
    for f in frames:
        voting.add_frame(f["camera"], [Detection(d["class_id"], d["conf"])
                                      for d in f["detections"]], pos=f["pos"])
    # 임의로 후보를 추가하지 않는다. 저장된 표 수·탈락 사유와 일치를 요구한다.
    actual = voting.debug_summary()
    for cid, row in (trace["vote_summary"].get("classes") or {}).items():
        assert actual[int(cid)]["votes"] == row["votes"]
        assert actual[int(cid)]["rejected_by"] == row["rejected_by"]
        assert actual[int(cid)]["weighted_conf"] == pytest.approx(row["weighted_conf"], abs=.0001)
    windows = set()
    for camera, classes in (trace["vote_summary"].get("motion_evidence") or {}).items():
        for cid, details in classes.items():
            qualified = [(f["pos"], d["conf"]) for f in frames if f["camera"] == camera
                         for d in f["detections"] if d["class_id"] == int(cid)]
            for track in details["track_detail"]:
                if track["passed"] and not track["held"]:
                    windows.update(take_windows_for_track(
                        camera, int(cid), track["y_direction"]["segments"], qualified))
    return voting, tuple(sorted(windows, key=lambda w: (w.camera, w.first, w.last, w.class_id)))


def replay(index, monkeypatch, *, new_evidence=True, cases=CASES, vision_builder=vision_material):
    case = cases[index]
    products = tuple(ActiveProduct(**p) for p in case["products"])
    saved_events = [event_from_dict(e) for e in case["events"]]
    saved = {(e.zone, e.ts): (e, tr) for e, tr in zip(saved_events, case["traces"], strict=True)}

    def vision(pipeline, req, profile, snapshot, delta, trace):
        e, tr = saved[req.zone, req.ts]
        m = e.freezer_movement
        trace.directional_candidates = {"take": m.take_candidates, "return": m.return_candidates}
        trace.directional_take_order = m.take_order
        trace.vote_summary = tr["vote_summary"]
        if not new_evidence:
            return e.vision_candidates
        material = vision_builder(tr)
        voting, trace.take_windows = material[:2]
        if len(material) > 2:
            trace.take_pairs = material[2]
        supported = {w.class_id for w in trace.take_windows}
        supported.update(c.class_id for c in m.take_candidates if c.vote_count >= 3)
        revived = voting.share_rejected_candidates(supported)
        # 원본 후보는 소수점 반올림 전 값을 유지. 추가 후보만 재집계에서 가져온다.
        return tuple(sorted((*e.vision_candidates, *revived),
                            key=lambda c: (-c.vote_count, -c.confidence)))

    monkeypatch.setattr(TriggerPipeline, "_run_vision", vision)
    store = ActiveProductStore()
    store.update(products)
    pipeline = TriggerPipeline(object(), PROFILES, store, analyzer_factory=BocpdLoadcellAnalyzer)
    events = []
    for e, tr in zip(saved_events, case["traces"], strict=True):
        samples = [LoadcellSample(s["ts"], tuple(s["values"])) for s in tr["loadcell_samples"]]
        outcome = pipeline.process(e.session_id, TriggerRequest(
            e.zone, {}, samples, e.ts, video_paths=dict(e.video_paths),
            change_timestamps=e.change_timestamps))
        assert outcome.event.status == "ok", outcome.event.judgment.reason
        assert outcome.event.delta_weight == pytest.approx(e.delta_weight)
        if e.freezer_movement:
            assert replace(outcome.event.freezer_movement, take_windows=(),
                           take_pairs=()) == e.freezer_movement
        events.append(outcome.event)
    return events, products


def settle(events, products):
    return CloseSettler(default_profile=FREEZER, cross_zone=CrossZonePenaltyConfig(enabled=True),
                        active_products_provider=lambda: products).settle(
        events[0].session_id, events, PROFILES)


def counts(result):
    counts = Counter()
    for z in result.zones:
        for pc in z.products:
            counts[pc.product.class_id] += pc.count
    return dict(counts)


@pytest.mark.parametrize("index, expected", [
    (0, {7: 1, 9: 1}), (1, {1: 1, 4: 1, 9: 1}), (2, {3: 1, 10: 1, 11: 1}),
])
def test_current_sessions_keep_independent_take_identities(index, expected, monkeypatch):
    events, products = replay(index, monkeypatch)
    original = [event_to_dict(e) for e in events]
    result = settle(events, products)
    assert counts(result) == expected
    assert [event_to_dict(e) for e in events] == original
    for e in events:
        assert event_from_dict(event_to_dict(e)) == e
        if e.freezer_movement:
            assert _event_to_dict(e, None, 0)["freezer_movement"]["take_windows"]
    if index == 2:
        # 1표 치킨너겟을 무게 맞추기용으로 만들지 않는다. 남은 감소를 성공으로 숨기지 않는다.
        assert 8 not in counts(result)
        assert next(z for z in result.zones if z.zone == 1).status == "partial"
        assert any("freezer_unbilled_weight_drop" in n for n in result.notes)


@pytest.mark.parametrize("index, cid, zone", [
    (0, 7, 5), (0, 9, 5), (1, 1, 4), (1, 4, 4), (2, 3, 1), (2, 10, 2), (2, 11, 2),
])
@pytest.mark.parametrize("other_floor", [False, True])
def test_new_allocations_allow_same_and_cross_floor_returns(
    index, cid, zone, other_floor, monkeypatch,
):
    events, products = replay(index, monkeypatch)
    before = counts(settle(events, products))
    p = next(p for p in products if p.class_id == cid)
    c = VisionCandidate(cid, .95, 8, .2)
    ret = TriggerEvent(events[0].session_id, 3 if other_floor else zone,
                       max(e.ts for e in events) + 100, p.unit_weight, (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(c,),
                       freezer_return=FreezerReturnEvidence((c,), True, "return_direction"))
    before.pop(cid)
    assert counts(settle([*events, ret], products)) == before


@pytest.mark.parametrize("index", range(3))
def test_new_allocations_allow_whole_session_return(index, monkeypatch):
    events, products = replay(index, monkeypatch)
    returns = [TriggerEvent(e.session_id, e.zone, max(x.ts for x in events) + 100 + i,
                            -e.delta_weight, (), JudgmentResult(JudgmentStatus.NO_DETECTION),
                            vision_candidates=e.vision_candidates,
                            freezer_movement=FreezerMovementEvidence(
                                (), e.vision_candidates, True,
                                tuple(-d for d in e.freezer_movement.channel_deltas), (),
                                tuple(-d for d in e.freezer_movement.stable_channel_deltas)),
                            freezer_return=FreezerReturnEvidence(
                                e.vision_candidates, True, "video"))
               for i, e in enumerate(events) if e.delta_weight <= -50]
    assert counts(settle([*events, *returns], products)) == {}


def test_bundle_return_with_conflicting_endpoints_does_not_clear_new_take(monkeypatch):
    events, products = replay(0, monkeypatch)
    before = counts(settle(events, products))
    take = next(e for e in events if e.zone == 5)
    ret = TriggerEvent(take.session_id, take.zone, max(e.ts for e in events) + 100,
                       -take.delta_weight, (), JudgmentResult(JudgmentStatus.NO_DETECTION),
                       vision_candidates=take.vision_candidates,
                       freezer_movement=FreezerMovementEvidence(
                           (), take.vision_candidates, True, (400, 975), (), (400, 600)),
                       freezer_return=FreezerReturnEvidence(
                           take.vision_candidates, True, "video"))
    assert counts(settle([*events, ret], products)) == before
