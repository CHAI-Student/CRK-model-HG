"""모션 변위 증거 — "변위 없는 클래스는 투표 몰수" (원본 BboxTracker 사후 필터 대응).

물리 원칙: **집어간 상품은 움직이고, 진열 상품은 안 움직인다.** static_track
(연속 IoU 정지)과 baseline(손 등장 전 존재)은 이 물리의 대리 신호였고 각자
구멍이 있었다 — static_track은 깜빡이는 정지 물체를 놓치고(연속성 요건),
baseline은 손 신호에 의존해 top(프리롤에 이미 손)에서는 무력, side(hand
미추론)에서는 폭주했다 (issue #16 실기 4건). 변위는 대리가 아니라 물리 그
자체를 측정한다: 깜빡여도 변위 ~0이면 진열이고, 손이 안 보여도 움직이면
취출이다.

- 트랙: 카메라×클래스별로 최근접 중심 매칭(점프 상한 max_jump_px)으로 잇는다.
  IoU 앵커(static_track 방식)를 쓰지 않는 이유: 빠르게 움직이는 상품은 프레임
  간 IoU가 무너져 트랙이 끊긴다 — 중심 거리 매칭이어야 한다.
- 통과 조건: 어느 한 트랙이라도 `누적 경로 ≥ thr` **또는** `시점 대비 최대
  변위 ≥ thr`, `thr = max(floor_px, size_scale × 평균 bbox 크기)` (원본
  _motion_threshold_for_detection 동형 — 큰 물체는 더 크게 움직여야 한다).
  같은 클래스가 진열+취출로 동시에 있어도 취출 트랙 하나가 클래스를 살린다
  (정체성 판정에 안전한 방향).
- 좌표 계약: center-crop 480×480 — 픽셀 임계(10/12px)는 1:1 크롭(비등방
  스케일 없음)이면 crop 원점(left/center)과 무관하게 유효. squash
  좌표계에서는 재보정 없이 이식 불가였다.
- fail-open: bbox 없는 검출(=(0,0,0,0))은 변위를 잴 수 없으므로 그 카메라×
  클래스를 면제한다 (filters.py와 동일한 "실패 방향 = 증거 보존" 원칙).
- 적용 지점: VotingEnsemble.combine()의 클래스 거부권 (perception 계층 —
  판정층은 이미 걸러진 득표 순위를 신뢰한다는 층별 책임 유지).
- T1 계측 (docs/devdoc/design/0723_tracklet_cost_benefit.md §8, 판정 영향 0): 트랙별
  디코드 위치 통계(first/last/head_obs)를 summary()의 track_detail로
  아카이브에 싣는다. 용도 두 가지 — ① held-object 강등(0713 A-2)을 클래스
  단위가 아닌 **트랙 단위**로 재구현하기 위한 분포 실측 (S2: 같은 클래스의
  carried-in 트랙과 새 취출 트랙은 first_pos가 다르다), ② 트리거당 트랙
  수로 grab 순간의 트랙 단절(fragmentation) 빈도 실측 (G2 재연관 창 도입
  판단 근거). pos는 voting.add_frame과 동일한 "게이트 스킵 포함 디코드
  위치" — head_obs는 표가 아니라 관측 수 기준이다 (entry_conf 미달 저신뢰
  검출도 트랙은 이으므로, held 트랙의 프리롤 존재를 표보다 빠짐없이 센다).
- 튜브 층: 클래스-조건 트랙과 **병행**으로 클래스 무관 튜브
  (_Tube)를 연관해 관측 클래스 히스토그램을 쌓는다. tube_minority()가
  "한 궤적 위에서 깜빡인 결정적 소수 클래스"(의류 산탄의 시그니처)를
  판정하고, voting.tube_summary()가 이를 아카이브 계측으로만 싣는다 —
  이 판정으로 표를 몰수하던 경로(구 `TUBE_IDENTITY=active`)는 냉동 실측
  열세로 폐기됐다 (docs/07-rejected-and-retired.md). 트랙 상태의 단일
  소유자는 이 모듈이다. 냉동 action_frames()는 별도로 저장한 방향 구간의
  관측에서 종류 우세를 확인해 방향별 후보를 만든다. 냉동 반납 SKU 확인을 보조하며
  최종 delta 계산과 분리한다.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from crk_model.core.types import TakePair, TakeWindow
from crk_model.perception.detector import Detection
from crk_model.perception.motion_direction import MotionDirectionConfig, summarize_direction

_ZERO_BBOX = (0.0, 0.0, 0.0, 0.0)


def take_pairs_from_observations(
    windows: Sequence[TakeWindow], observations: Mapping[tuple[str, int], Sequence[Detection]],
) -> tuple[TakePair, ...]:
    """같은 프레임의 별개 박스 근거. 겹친 라벨·카메라 중복·프레임 수는 개수가 아니다."""
    pairs: dict[tuple[str, int, int], set[int]] = defaultdict(set)
    for (camera, pos), detections in observations.items():
        active = {w.class_id for w in windows
                  if w.camera == camera and w.first <= pos <= w.last}
        ds = [d for d in detections if d.class_id in active and len(d.bbox) == 4
              and all(math.isfinite(v) for v in d.bbox)
              and d.bbox[2] > d.bbox[0] and d.bbox[3] > d.bbox[1]]
        for i, a in enumerate(ds):
            for b in ds[i + 1:]:
                if a.class_id == b.class_id:
                    continue
                ax, ay, ar, ab = a.bbox
                bx, by, br, bb = b.bbox
                intersection = max(0, min(ar, br) - max(ax, bx)) * max(0, min(ab, bb) - max(ay, by))
                if intersection > .1 * min((ar - ax) * (ab - ay), (br - bx) * (bb - by)):
                    continue
                ca, cb = sorted((a.class_id, b.class_id))
                pairs[camera, ca, cb].add(pos)
    return tuple(TakePair(cam, a, b, len(positions))
                 for (cam, a, b), positions in sorted(pairs.items()) if len(positions) >= 2)


def take_overlaps_from_observations(
    windows: Sequence[TakeWindow], observations: Mapping[tuple[str, int], Sequence[Detection]],
) -> tuple[TakePair, ...]:
    """방향 구간에서 겹친 대체 라벨만 기록한다. 물체 동일성의 증명은 아니다."""
    pairs: dict[tuple[str, int, int], set[int]] = defaultdict(set)
    for (camera, pos), detections in observations.items():
        active = {w.class_id for w in windows
                  if w.camera == camera and w.first <= pos <= w.last}
        ds = [d for d in detections if d.class_id in active and not d.is_hand
              and len(d.bbox) == 4 and all(math.isfinite(v) for v in d.bbox)
              and d.bbox[2] > d.bbox[0] and d.bbox[3] > d.bbox[1]]
        for i, a in enumerate(ds):
            for b in ds[i + 1:]:
                if a.class_id == b.class_id:
                    continue
                ax, ay, ar, ab = a.bbox
                bx, by, br, bb = b.bbox
                intersection = max(0, min(ar, br) - max(ax, bx)) * max(0, min(ab, bb) - max(ay, by))
                union = (ar - ax) * (ab - ay) + (br - bx) * (bb - by) - intersection
                if union > 0 and intersection / union >= .8:
                    ca, cb = sorted((a.class_id, b.class_id))
                    pairs[camera, ca, cb].add(pos)
    return tuple(TakePair(cam, a, b, len(positions))
                 for (cam, a, b), positions in sorted(pairs.items()))


def take_windows_for_track(
    camera: str, class_id: int, segments: Sequence[Mapping],
    qualified: Sequence[tuple[int, float]],
) -> tuple[TakeWindow, ...]:
    """방향 구간과 같은 트랙의 진입 컷 통과 관측을 결합한다. 저장 자료 재생에도 사용."""
    result = []
    for segment in segments:
        if segment["direction"] != "take":
            continue
        anchors = {pos: conf for pos, conf in qualified
                   if segment["first"] <= pos <= segment["last"]}
        if len(anchors) >= 2:
            result.append(TakeWindow(camera, class_id, segment["first"], segment["last"],
                                     segment["obs"], len(anchors), max(anchors.values())))
    return tuple(result)


@dataclass
class _Track:
    last_cx: float
    last_cy: float
    first_cx: float
    first_cy: float
    tid: int = -1  # 트랙 id — 투표의 트랙 귀속(트랙릿 투표)용
    camera: str = ""  # held 판정의 스트림 길이 가드(_max_pos) 참조용
    class_id: int = -1  # 튜브 다수결(tube_minority)에서 자기 클래스 참조용
    path: float = 0.0  # 누적 이동 경로
    max_disp: float = 0.0  # 시점 대비 최대 변위
    size_sum: float = 0.0  # max(w,h) 누적 (임계 스케일용)
    n: int = 0
    matched_frame: int = -1  # 프레임당 1회 매칭 (동일 프레임 다중 흡수 방지)
    # T1 위치 계측 (모듈 docstring) — 디코드 스트림 위치(pos) 기준
    first_pos: int = -1
    last_pos: int = -1
    head_obs: int = 0  # pos < head_frames 관측 수
    head_path: float = 0.0  # head 구간 내 누적 이동 (held 오인 방지 — 10차)
    # 영상 원점 좌표를 보관한다. 방향 요약 시에만 냉동 아래 원점 Y로 변환.
    axis_observations: list[tuple[int, float]] = field(default_factory=list)
    detections: list[tuple[int, Detection]] = field(default_factory=list)

    def observe(self, cx: float, cy: float, size: float, frame_idx: int) -> float:
        step = ((cx - self.last_cx) ** 2 + (cy - self.last_cy) ** 2) ** 0.5
        self.path += step
        disp = ((cx - self.first_cx) ** 2 + (cy - self.first_cy) ** 2) ** 0.5
        self.max_disp = max(self.max_disp, disp)
        self.last_cx, self.last_cy = cx, cy
        self.size_sum += size
        self.n += 1
        self.matched_frame = frame_idx
        return step

    def threshold(self, floor_px: float, size_scale: float) -> float:
        """통과 임계 thr = max(floor_px, size_scale × 평균 bbox 크기) (모듈 docstring)."""
        return max(floor_px, size_scale * (self.size_sum / self.n)) if self.n else floor_px

    def passes(self, floor_px: float, size_scale: float) -> bool:
        thr = self.threshold(floor_px, size_scale)
        return self.path >= thr or self.max_disp >= thr


@dataclass
class _Tube:
    """클래스 무관 튜브 (T2'/G1, 0723 문서 §2) — 한 물리 궤적 = 튜브 1개.

    class_counts(관측 클래스 히스토그램)가 다수결 정체성의 근거다. 클래스-
    조건 트랙과 **병행** 유지한다: 판정·변위 몰수 경로는 기존 트랙 그대로,
    튜브는 정체성 다수결 전용 — 튜브 연관 오류가 검증된 변위 몰수 경로를
    오염시키지 않는다. 의류 산탄의 시그니처("한 궤적 위에서 깜빡이는 소수
    클래스")를 궤적 단위로 본다."""

    last_cx: float
    last_cy: float
    aid: int
    size_sum: float = 0.0
    n: int = 0
    matched_frame: int = -1
    class_counts: dict[int, int] = field(default_factory=dict)
    # 냉동 방향 진단용 원본 관측. 클래스 플리커를 같은 물체의 투표로 묶는다.
    observations: list[tuple[int, Detection]] = field(default_factory=list)


@dataclass
class MotionEvidence:
    """추론된 프레임의 (필터 통과) 검출을 관찰해 카메라×클래스 변위 증거를 쌓는다."""

    floor_px: float = 10.0
    size_scale: float = 0.10  # 원본 bbox_size×0.10 (스케일 적응 임계)
    max_jump_px: float = 150.0  # 원본 max_distance_px 계열 — 트랙 연결 점프 상한
    head_frames: int = 30  # T1: head 구간 길이 — voting head_frames와 동일 규약
    # G2 재연관 창 (0723 문서 §2): 가림/미검출로 끊긴 트랙을 완화 반경으로
    # 다시 잇는다 — grab 순간 단절로 새 트랙이 태어나 변위가 부족해지는
    # 잠재 결함의 보완. 오연결의 실패 방향은 first 승계 → 변위 과대 → 표
    # 생존(fail-open, 증거 보존)이라 보수적 배율로 충분하다.
    reassoc_factor: float = 1.5  # 공백 트랙의 완화 반경 배율 (1.5×150=225px)
    reassoc_window: int = 12  # 완화를 허용하는 최대 공백 (추론 프레임 수, ≈1s)
    # T2 held 트랙 판정 (0713 A-2의 트랙 단위 재구현): head 구간(head_frames)
    # 관측이 held_min_head 이상인 트랙 = carried-in 의심. 0713 §10 실측:
    # 클래스 단위 head가 held 27~33 vs 진짜 취출 0~2로 분리 — 트랙 단위는
    # S2(동일 상품 들고+취출)에서 취출 트랙을 보존하는 것이 개선점.
    held_min_head: int = 5
    # 프리롤 부족 가드 (0713 §6): 관측 스트림이 공칭 프리롤 120프레임의
    # 절반 미만이면 위치 의미가 왜곡 — 카메라 단위로 held 판정 전체 비활성.
    held_min_stream: int = 60
    # 튜브 다수결 문턱 (진단 계측용): 튜브 내 자기 클래스 관측 수가 최다
    # 클래스의 이 비율 미만이면 "결정적 소수" — 근소 열세(48:52류)는 소수로
    # 치지 않는다.
    tube_minority_ratio: float = 0.3
    # no_motion 몰수의 "측정 불가" 정책 (이슈 #18 후속, MODEL__VISION__
    # MOTION_UNMEASURABLE): "forfeit"(현행) | "exempt". n=1 트랙은 path=0·
    # max_disp=0이라 구조적으로 passes() 통과가 불가능하다 — 빠른 취출은
    # 검출이 1~2프레임뿐이거나 max_jump 초과 단편화로 전 트랙이 그 상태가
    # 되어, "너무 빨리 움직여서 no_motion"이라는 역설로 정답 표가 몰수된다.
    # exempt는 클래스에 측정 가능한(관측 ≥ measurable_min_obs) 트랙이 하나도
    # 없으면 면제한다 — zero-bbox 면제와 같은 "실패 방향 = 증거 보존" 원칙.
    # "측정했더니 정지"(장수 트랙, path≈0 = 진열)는 계속 몰수된다.
    unmeasurable_policy: str = "forfeit"
    measurable_min_obs: int = 3
    # None이면 방향 관측을 저장하지 않는다. 냉동 pipeline이 설정을 주입하며,
    # 기존 모션 투표와 별도로 방향별 진단 후보를 만든다(action_frames).
    direction_config: MotionDirectionConfig | None = None
    # None이면 공통 설정. 명시한 매핑에서는 지정된 카메라만 진단한다.
    direction_configs: Mapping[str, MotionDirectionConfig] | None = None
    _tracks: dict[tuple[str, int], list[_Track]] = field(
        default_factory=lambda: defaultdict(list)
    )
    _exempt: set[tuple[str, int]] = field(default_factory=set)
    _frame_idx: dict[str, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    _track_by_id: dict[int, _Track] = field(default_factory=dict)
    _next_tid: int = 0
    _max_pos: dict[str, int] = field(
        default_factory=lambda: defaultdict(lambda: -1)
    )
    # T2' 튜브 상태 — 카메라별 튜브 목록 + 트랙→튜브 귀속 (마지막 관측 기준)
    _tubes: dict[str, list[_Tube]] = field(
        default_factory=lambda: defaultdict(list)
    )
    _tube_by_id: dict[int, _Tube] = field(default_factory=dict)
    _tube_of_tid: dict[int, int] = field(default_factory=dict)
    _next_aid: int = 0

    def __post_init__(self) -> None:
        if self.unmeasurable_policy not in ("forfeit", "exempt"):
            # fail-closed (cabinet_type 원칙) — 오타가 조용히 forfeit이 되면
            # 면제 없이 운영 중임을 알 수 없다.
            raise ValueError(f"Invalid unmeasurable_policy: {self.unmeasurable_policy}")

    def observe(
        self, camera: str, detections: Sequence[Detection], pos: int | None = None
    ) -> list[int | None]:
        """검출을 트랙에 귀속시키고 검출별 트랙 id를 반환 (트랙릿 투표).

        반환 리스트는 detections와 정렬이 같다. None = 손 또는 bbox 없음
        (트랙 귀속 불가 — 투표 계층에서 클래스 단위 판정으로 폴백).

        pos: 게이트 스킵 포함 디코드 위치 (voting.add_frame과 동일 값) —
        T1 트랙별 위치 계측 입력. None이면 계측 생략 (하위호환)."""
        idx = self._frame_idx[camera]
        self._frame_idx[camera] = idx + 1
        direction_config = self._direction_config(camera)
        ids: list[int | None] = []
        for d in detections:
            if d.is_hand:
                ids.append(None)  # 손은 래치/hand_path 소관 — 투표 대상이 아님
                continue
            if d.bbox == _ZERO_BBOX:
                self._exempt.add((camera, d.class_id))  # fail-open (모듈 docstring)
                ids.append(None)
                continue
            x1, y1, x2, y2 = d.bbox
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            size = max(x2 - x1, y2 - y1)
            tracks = self._tracks[(camera, d.class_id)]
            # 같은 클래스 버킷 한정 매칭 — 승계 오염 방지는 클래스 조건이 담당.
            best = self._nearest(tracks, cx, cy, idx)
            if best is None:
                best = _Track(
                    last_cx=cx, last_cy=cy, first_cx=cx, first_cy=cy,
                    tid=self._next_tid, camera=camera, class_id=d.class_id,
                )
                self._track_by_id[self._next_tid] = best
                self._next_tid += 1
                tracks.append(best)
            step = best.observe(cx, cy, size, idx)
            # T2' 튜브 귀속 (클래스 무관) — 트랙과 병행. 귀속은 마지막 관측
            # 기준(한 트랙이 튜브를 갈아타는 드문 경우 최신이 이긴다).
            tube = self._observe_tube(camera, cx, cy, size, idx, d.class_id)
            self._tube_of_tid[best.tid] = tube.aid
            if direction_config is not None:
                obs_pos = pos if pos is not None else idx
                coordinate = cx if direction_config.axis == "x" else cy
                best.axis_observations.append((obs_pos, coordinate))
                best.detections.append((obs_pos, d))
                tube.observations.append((obs_pos, d))
            if pos is not None:
                if best.first_pos < 0:
                    best.first_pos = pos
                best.last_pos = pos
                if pos < self.head_frames:
                    best.head_obs += 1
                    best.head_path += step
                if pos > self._max_pos[camera]:
                    self._max_pos[camera] = pos
            ids.append(best.tid)
        return ids

    def _observe_tube(
        self, camera: str, cx: float, cy: float, size: float, idx: int,
        class_id: int,
    ) -> _Tube:
        """검출을 클래스 무관 튜브에 귀속 — 트랙과 동일한 반경·재연관 규칙.

        같은 프레임 이중 박스(한 물체에 두 클래스 박스가 동시에 뜨는 경우)는
        중심 거리 ≤ 평균 bbox 크기의 절반이면 같은 튜브로 흡수한다 — 인접한
        별개 상품(중심 거리 ≈ bbox 폭)은 흡수되지 않는 판별 기준. 흡수 시
        위치는 갱신하지 않는다(이중 계상 방지, 히스토그램만 누적)."""
        tubes = self._tubes[camera]
        for t in tubes:
            if t.matched_frame != idx:
                continue
            avg = t.size_sum / t.n if t.n else size
            dist = ((cx - t.last_cx) ** 2 + (cy - t.last_cy) ** 2) ** 0.5
            if dist <= 0.5 * avg:
                best = t  # 같은 프레임 이중 박스 흡수 — 위치 갱신 없음
                break
        else:
            best = self._nearest(tubes, cx, cy, idx)
            if best is None:
                best = _Tube(last_cx=cx, last_cy=cy, aid=self._next_aid)
                self._tube_by_id[self._next_aid] = best
                self._next_aid += 1
                tubes.append(best)
            best.last_cx, best.last_cy = cx, cy
            best.matched_frame = idx
        best.size_sum += size
        best.n += 1
        best.class_counts[class_id] = best.class_counts.get(class_id, 0) + 1
        return best

    def _nearest(self, items: Sequence, cx: float, cy: float, idx: int):
        """최근접 중심 매칭 (트랙·튜브 공통) — 반경 내 최근접, 없으면 None.

        이 프레임에서 이미 소비된 항목은 건너뛴다 (동일 프레임 다중 흡수 방지).
        G2 재연관 창: 직전 프레임에 이어진 항목은 기본 반경, 1프레임 이상
        끊겼던 항목은 reassoc_window 안에서 완화 반경으로 잇는다."""
        best, best_dist = None, float("inf")
        for t in items:
            if t.matched_frame == idx:
                continue
            gap = idx - t.matched_frame
            radius = self.max_jump_px
            if 1 < gap <= self.reassoc_window:
                radius *= self.reassoc_factor
            dist = ((cx - t.last_cx) ** 2 + (cy - t.last_cy) ** 2) ** 0.5
            if dist <= radius and dist < best_dist:
                best, best_dist = t, dist
        return best

    def tube_minority(self, tid: int) -> bool:
        """튜브 다수결(진단): 이 트랙(의 클래스)이 소속 튜브에서 결정적 소수인가.

        결정적 기준: 자기 클래스 관측 < tube_minority_ratio × 최다 클래스
        관측. 튜브 미귀속·단일 클래스 튜브는 False. 소비자는 계측
        (voting.tube_summary)뿐 — 이 값으로 표를 몰수하지 않는다."""
        t = self._track_by_id.get(tid)
        if t is None:
            return False
        aid = self._tube_of_tid.get(tid)
        if aid is None:
            return False
        tube = self._tube_by_id.get(aid)
        if tube is None or len(tube.class_counts) < 2:
            return False
        top = max(tube.class_counts.values())
        return tube.class_counts.get(t.class_id, 0) < self.tube_minority_ratio * top

    def tube_detail(self, limit: int = 6) -> dict[str, list[dict]]:
        """튜브 구성 진단 (vote_summary.tube_diag.tubes) — 카메라별 관측
        상위 튜브의 클래스 히스토그램. 의류 산탄("한 궤적, 여러 클래스")의
        실측 근거. 1관측 잔튜브는 제외 (아카이브 범람 방지)."""
        out: dict[str, list[dict]] = {}
        for camera, tubes in self._tubes.items():
            top = [
                {
                    "obs": t.n,
                    "classes": dict(
                        sorted(t.class_counts.items(), key=lambda kv: -kv[1])
                    ),
                }
                for t in sorted(tubes, key=lambda t: -t.n)[:limit]
                if t.n >= 2
            ]
            if top:
                out[camera] = top
        return out

    def track_qualifies(self, tid: int) -> bool:
        """트랙릿 투표: 이 트랙의 표가 유효한가 — 트랙 자신의 변위 증거.

        클래스 단위(class_motion)보다 정밀하다: 같은 클래스가 진열+취출로
        동시에 있어도 진열 인스턴스 트랙의 표는 몰수되고 움직인 트랙의
        표만 남는다 — "오래 보이는 것 = 표 많은 것" 편향의 종결.

        exempt 정책의 면제는 **클래스 전체가 측정 불가일 때만** — 측정 가능한
        형제 트랙(진열 인스턴스)이 있으면 단편 트랙은 계속 몰수된다 (진열+
        취출 동시 케이스의 트랙 단위 정밀성 유지)."""
        t = self._track_by_id.get(tid)
        if t is None:
            return False
        if t.passes(self.floor_px, self.size_scale):
            return True
        return (
            self.unmeasurable_policy == "exempt"
            and t.n < self.measurable_min_obs
            and self.class_unmeasurable(t.camera, t.class_id)
        )

    def class_unmeasurable(self, camera: str, class_id: int) -> bool:
        """변위 측정 자체가 불가했나 — 트랙은 있으나 전부 measurable_min_obs
        미만 (찰나 가시성/단편화). 몰수의 전제인 "정지가 입증됨"이 성립하지
        않는 상태. 트랙이 아예 없으면 False (moot — class_motion이 담당)."""
        tracks = self._tracks.get((camera, class_id))
        if not tracks:
            return False
        return all(t.n < self.measurable_min_obs for t in tracks)

    def track_held(self, tid: int) -> bool:
        """T2 held 판정: 프리롤 head 구간부터 지속 관측된(carried-in) 트랙인가.

        head_obs ≥ held_min_head (지속 등장 — 1프레임 오검출 방어, 0713 §3)
        + 스트림 길이 가드(관측 최대 pos < held_min_stream이면 프리롤 부족 —
        카메라 단위 전체 비활성, 0713 §6 S3)
        + **head 구간 내 이동 ≥ floor_px** (10차 정정): 진열 상품도 프리롤
        0프레임부터 관측되므로 "진열→취출 전환" 트랙이 head_obs만으로는
        carried-in과 구분되지 않는다 — 10차 ses-6 z1 c40이 자기 취출
        트리거에서 held 60/61표로 오플래그된 원인. carried-in은 손에 들려
        head 구간에도 움직이고, 진열은 head 구간에 정지해 있다. 실패
        방향은 fail-open(정지 hold를 놓침 — 강등 안 함 = 증거 보존).
        pos 미계측 호출은 head_obs가 0이라 항상 False (하위호환 = 무영향)."""
        t = self._track_by_id.get(tid)
        if t is None or t.head_obs < self.held_min_head:
            return False
        if t.head_path < self.floor_px:
            return False
        return self._max_pos.get(t.camera, -1) + 1 >= self.held_min_stream

    def class_motion(self, camera: str, class_id: int) -> bool:
        """이 카메라의 이 클래스 표가 유효한가 — 변위 증거 or 면제."""
        if (camera, class_id) in self._exempt:
            return True
        tracks = self._tracks.get((camera, class_id))
        if not tracks:
            return True  # 관측 없음 = 표도 없음 (moot) — 몰수할 것이 없다
        if any(t.passes(self.floor_px, self.size_scale) for t in tracks):
            return True
        return self.unmeasurable_policy == "exempt" and self.class_unmeasurable(
            camera, class_id
        )

    def _direction_config(self, camera: str) -> MotionDirectionConfig | None:
        if self.direction_configs is not None:
            return self.direction_configs.get(camera)
        return self.direction_config

    def take_windows(self, entry_conf: Mapping[str, float]) -> tuple[TakeWindow, ...]:
        """취출용 근거: 저신뢰 관측은 이동만 잇고, 종류는 통과 표 2회 이상 필요.

        경계 통과를 요구하는 기존 반납/action_frames 계약은 그대로 둔다.
        정지·held 트랙은 제외한다. 이 구간만으로 수량이나 청구를 만들지 않는다.
        """
        windows = set()
        for track in self._track_by_id.values():
            config = self._direction_config(track.camera)
            if config is None or not self.track_qualifies(track.tid) or self.track_held(track.tid):
                continue
            segments = summarize_direction(track.axis_observations, config, segment_limit=None)
            windows.update(take_windows_for_track(
                track.camera, track.class_id, segments["segments"],
                [(pos, d.confidence) for pos, d in track.detections
                 if d.confidence >= entry_conf.get(track.camera, 0.0)],
            ))
        return tuple(sorted(windows, key=lambda w: (w.camera, w.first, w.last, w.class_id)))

    def take_pairs(
        self, entry_conf: Mapping[str, float], windows: Sequence[TakeWindow] | None = None,
    ) -> tuple[TakePair, ...]:
        observations = defaultdict(list)
        for track in self._track_by_id.values():
            if not self.track_qualifies(track.tid) or self.track_held(track.tid):
                continue
            for pos, detection in track.detections:
                if detection.confidence >= entry_conf.get(track.camera, 0.0):
                    observations[track.camera, pos].append(detection)
        return take_pairs_from_observations(
            self.take_windows(entry_conf) if windows is None else windows, observations)

    def take_overlaps(
        self, entry_conf: Mapping[str, float], windows: Sequence[TakeWindow],
    ) -> tuple[TakePair, ...]:
        observations = defaultdict(list)
        for track in self._track_by_id.values():
            if not self.track_qualifies(track.tid) or self.track_held(track.tid):
                continue
            for pos, detection in track.detections:
                if detection.confidence >= entry_conf.get(track.camera, 0.0):
                    observations[track.camera, pos].append(detection)
        return take_overlaps_from_observations(windows, observations)

    def action_frames(self, entry_conf: Mapping[str, float]) -> tuple[dict, set, set]:
        """진단용 방향별 투표 재료/불확실 방향/경계 통과. 진단 상한 미적용.

        한 튜브의 종류가 2:1 이상 우세하고 3회 이상 관측돼야 정체성 증거다.
        경계가 설정된 카메라는 실제 통과 구간만 진단 후보에 포함한다.
        경계 없는 side는 방향 후보만 남긴다. 반납 SKU 확인을 돕되 delta를 변경하지 않는다.
        """
        frames: dict[str, dict[tuple[str, int], list[Detection]]] = {
            "take": defaultdict(list), "return": defaultdict(list),
        }
        uncertain: set[str] = set()
        crossed: set[str] = set()
        for camera, tubes in self._tubes.items():
            config = self._direction_config(camera)
            if config is None:
                continue
            for tube in tubes:
                points = [(pos, d) for pos, d in tube.observations
                          if d.confidence >= entry_conf.get(camera, 0.0)]
                by_pos: dict[int, Detection] = {}
                for pos, d in points:
                    if pos not in by_pos or d.confidence > by_pos[pos].confidence:
                        by_pos[pos] = d
                axis = 0 if config.axis == "x" else 1
                coords = [(pos, (d.bbox[axis] + d.bbox[axis + 2]) / 2)
                          for pos, d in sorted(by_pos.items())]
                segments = summarize_direction(coords, config, segment_limit=None)["segments"]
                for segment in segments:
                    action = segment["direction"]
                    if segment["boundary_crossed"] is False:
                        continue
                    if segment["boundary_crossed"] is True:
                        crossed.add(action)
                    window = [(pos, d) for pos, d in points
                              if segment["first"] <= pos <= segment["last"]]
                    votes: dict[int, set[int]] = defaultdict(set)
                    for pos, d in window:
                        votes[d.class_id].add(pos)
                    ranked = sorted(votes, key=lambda cid: -len(votes[cid]))
                    winner = ranked[0]
                    if len(votes[winner]) < config.min_observations or (
                        len(ranked) > 1 and len(votes[winner]) < 2 * len(votes[ranked[1]])
                    ):
                        uncertain.add(action)
                        continue
                    for pos, d in window:
                        if d.class_id == winner:
                            frames[action][camera, pos].append(d)
        # 두 시점이 서로 다른 종류만 주장하면 두 상품으로 합치지 않는다.
        for action, observations in frames.items():
            classes: dict[str, set[int]] = defaultdict(set)
            for (camera, _pos), detections in observations.items():
                classes[camera].update(d.class_id for d in detections)
            if classes.get("top") and classes.get("side"):
                a, b = classes["top"], classes["side"]
                if not (a <= b or b <= a):
                    uncertain.add(action)
        return frames, uncertain, crossed

    def summary(self) -> dict:
        """vote_summary 진단용 — 카메라×클래스별 통과 여부와 최대 경로/임계.

        track_detail (T1): 트랙별 {first/last/obs/head_obs/passed} — 관측 수
        상위 8개까지 (배경 깜빡임으로 생기는 1~2관측 잔트랙의 아카이브
        범람 방지; 전체 트랙 수는 tracks가 이미 담는다)."""
        out: dict[str, dict[int, dict]] = defaultdict(dict)
        for (camera, cid), tracks in self._tracks.items():
            best = max(tracks, key=lambda t: max(t.path, t.max_disp))
            thr = best.threshold(self.floor_px, self.size_scale)
            detail_tracks = sorted(tracks, key=lambda t: -t.n)[:8]
            detail = [
                {
                    "first": t.first_pos,
                    "last": t.last_pos,
                    "obs": t.n,
                    "head_obs": t.head_obs,
                    "head_path": round(t.head_path, 1),  # 진열↔carried 판별 근거
                    "passed": t.passes(self.floor_px, self.size_scale),
                    "held": self.track_held(t.tid),  # T2 판정 결과 (shadow 관측)
                }
                for t in detail_tracks
            ]
            config = self._direction_config(camera)
            if config is not None:
                for entry, track in zip(detail, detail_tracks, strict=True):
                    # Y축 기존 아카이브 키는 보존. X축은 오해 없이 일반 키로 기록.
                    entry["y_direction" if config.axis == "y" else "motion_direction"] = (
                        summarize_direction(track.axis_observations, config)
                    )
            entry = {
                "passed": self.class_motion(camera, cid),
                "best_path": round(max(best.path, best.max_disp), 1),
                "threshold": round(thr, 1),
                "tracks": len(tracks),
                "track_detail": detail,
            }
            if self.class_unmeasurable(camera, cid):
                # "측정된 정지"와 구분되는 아카이브 근거 — exempt 정책 승격
                # 판단(정답 클래스가 여기 걸리는 빈도)의 실측 재료.
                entry["unmeasurable"] = True
            out[camera][cid] = entry
        for camera, cid in self._exempt:
            out[camera].setdefault(cid, {"passed": True, "exempt": True})
        return {cam: dict(classes) for cam, classes in out.items()}
