"""7개 추가 실측. 정답을 후보에 넣지 않고 저장된 판정 자격과 bbox를 재생한다."""
import json
from dataclasses import replace
from pathlib import Path

import pytest
from test_freezer_sessions_20261201 import counts, replay, settle

from crk_model.core.types import JudgmentResult, JudgmentStatus, VisionCandidate
from crk_model.ledger.events import FreezerMovementEvidence, FreezerReturnEvidence, TriggerEvent
from crk_model.ledger.journal import event_from_dict, event_to_dict
from crk_model.perception.detector import Detection
from crk_model.perception.motion_evidence import (
    take_pairs_from_observations,
    take_windows_for_track,
)
from crk_model.perception.voting import VotingEnsemble

CASES = json.loads((Path(__file__).parent / "fixtures" /
                   "freezer_simultaneous_20261201.json").read_text())["sessions"]


def archived_material(trace):
    voting = VotingEnsemble(conf_floor=0)
    # 원시 트랙별 투표 귀속이 미저장되어 있는 기존 파일은 당시 자격을 보존한다.
    # 새 코드의 후보 전달만 재생하며, 탈락 후보를 통과시킨 것으로 꾸미지 않는다.
    rows = [(int(cid), r["votes"], r["ratio"], r["weighted_conf"], r["rejected_by"])
            for cid, r in trace["vote_summary"].get("classes", {}).items()]
    voting._evaluate = lambda: rows
    observations = {}
    for f in trace["frame_detections"] or []:
        ds = [Detection(d["class_id"], d["conf"], bbox=tuple(d["bbox"]))
              for d in f["detections"]]
        observations[f["camera"], f["pos"]] = ds
        voting.add_frame(f["camera"], ds, pos=f["pos"])
    windows = set()
    for camera, classes in trace["vote_summary"].get("motion_evidence", {}).items():
        for cid, details in classes.items():
            qualified = [(pos, d.confidence) for (cam, pos), ds in observations.items()
                         if cam == camera for d in ds if d.class_id == int(cid)]
            for track in details["track_detail"]:
                if track["passed"] and not track["held"]:
                    windows.update(take_windows_for_track(
                        camera, int(cid), track["y_direction"]["segments"], qualified))
    windows = tuple(sorted(windows, key=lambda w: (w.camera, w.first, w.last, w.class_id)))
    return voting, windows, take_pairs_from_observations(windows, observations)


@pytest.mark.parametrize("index, expected", [
    (0, {4: 1, 9: 1}),
    (1, {2: 2, 11: 2}),  # 3번은 유효 후보가 없으므로 2번을 3번으로 임의 치환하지 않는다.
    (2, {12: 2}),         # 8번 진입 통과 관측 없음. 잘못된 12번 추가 6개만 제거한다.
    (3, {6: 2, 1: 2}),   # 같은 무게 5/6의 영상 혼동은 별도 미해결이다.
    (4, {10: 1, 11: 1, 5: 2}),  # 5/6 비전 혼동은 남지만 청양을 용가리로 바꾸지 않는다.
    (5, {}),
    (6, {3: 2, 4: 2}),
])
def test_simultaneous_sessions(index, expected, monkeypatch):
    events, products = replay(index, monkeypatch, cases=CASES, vision_builder=archived_material)
    original = [event_to_dict(e) for e in events]
    result = settle(events, products)
    assert counts(result) == expected, result.notes
    assert [event_to_dict(e) for e in events] == original
    assert [event_from_dict(e) for e in original] == events
    if index == 0:
        soup = next(z for z in result.zones if any(p.product.class_id == 9 for p in z.products))
        assert soup.confidence == .1507  # bbox confidence가 아닌 카메라 결합·감쇠 후 점수
        assert soup.status == "partial"  # .18 하한을 추가해 복구를 다시 없애지 않는다.
    if index == 5:
        assert any("freezer_initial_load_folded" in n for n in result.notes)
        assert not any("freezer_return_unresolved" in n or "freezer_unbilled_weight_drop" in n
                       for n in result.notes)


@pytest.mark.parametrize("index,cid", [(0, 9), (1, 11), (3, 1), (4, 10), (6, 3), (6, 4)])
@pytest.mark.parametrize("cross_floor", [False, True])
def test_recovered_items_still_allow_returns(index, cid, cross_floor, monkeypatch):
    events, products = replay(index, monkeypatch, cases=CASES, vision_builder=archived_material)
    before = settle(events, products)
    zone = next(z for z in before.zones if any(p.product.class_id == cid for p in z.products))
    pc = next(p for p in zone.products if p.product.class_id == cid)
    amount = pc.product.unit_weight * pc.count
    c = VisionCandidate(cid, .95, 8, .2)
    ret = TriggerEvent(events[0].session_id, 5 if cross_floor else zone.zone,
                       max(e.ts for e in events) + 100, amount, (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=(c,),
                       freezer_movement=FreezerMovementEvidence((), (c,), True, (amount,), (),
                                                                (amount,)),
                       freezer_return=FreezerReturnEvidence((c,), True, "return_direction"))
    expected = counts(before)
    del expected[cid]
    assert counts(settle([*events, ret], products)) == expected


def test_concurrent_bundle_can_be_returned_together(monkeypatch):
    events, products = replay(6, monkeypatch, cases=CASES, vision_builder=archived_material)
    cs = tuple(VisionCandidate(cid, .95, 8, .2) for cid in (3, 4))
    ret = TriggerEvent(events[0].session_id, 4, max(e.ts for e in events) + 100, 2390, (),
                       JudgmentResult(JudgmentStatus.NO_DETECTION), vision_candidates=cs,
                       freezer_movement=FreezerMovementEvidence((), cs, True, (2390,), (), (2390,)),
                       freezer_return=FreezerReturnEvidence(cs, True, "return_direction"))
    assert counts(settle([*events, ret], products)) == {}
    # 반납 끝점이 맞지 않으면 전체 묶음을 없애지 않는다.
    conflicting = replace(ret, freezer_movement=replace(
        ret.freezer_movement, stable_channel_deltas=(1800,)))
    assert counts(settle([*events, conflicting], products)) == {3: 2, 4: 2}
