"""트리거 파이프라인 — ingest → frames → perception → judgment 연결
(다이어그램 3의 7단계 중 ②~⑥, 원본 trigger_service._process 대응).

경로 분기 (다이어그램 4):
- I2: 빈 allowlist → 추론 차단 (YOLO 호출 0, fail-closed)
- 저무게 스킵: |delta| < 프로파일 게이트 → vision 생략 (QA Q8)
- 취출/반납과 수량은 기존 무게 경로. 냉동 반납 영상은 이전 취출 상품과 연결
- 로드셀 신뢰 불가 → vision_only 강제 (원본 _should_force_vision_only)
- I1: 처리 예외 → status="error" 이벤트로 전파 (무검출로 조용히 바꾸지 않음)

트레이스 (I8): processed_frames 의미 유지 + gate_skipped_frames 신설 +
yolo_calls / reason_codes.
"""
from __future__ import annotations

import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from crk_model.core.profiles import REFRIGERATOR, SensorProfile, product_size_floor
from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    TakePair,
    TakeWindow,
    VisionCandidate,
)
from crk_model.frames.motion_gate import Frame, HandLatch, MotionGate
from crk_model.frames.prefetch import PrefetchFrames
from crk_model.ingest.loadcell import (
    ChannelWeightEvent,
    LoadcellAnalyzer,
    LoadcellSample,
)
from crk_model.judgment.interfaces import JudgmentContext
from crk_model.judgment.router import JudgmentRouter
from crk_model.ledger.events import (
    ChannelWeightEvidence,
    FreezerMovementEvidence,
    FreezerReturnEvidence,
    LoadcellEvidence,
    TriggerEvent,
)
from crk_model.ledger.freezer_close_checks import has_masked_movement
from crk_model.ledger.freezer_returns import spanning_drop
from crk_model.perception.detector import HAND_CLASS_ID, Detector
from crk_model.perception.filters import DetectionFilterChain
from crk_model.perception.motion_direction import MotionDirectionConfig
from crk_model.perception.motion_evidence import MotionEvidence
from crk_model.perception.voting import VotingEnsemble
from crk_model.service.snapshot import ActiveProductStore, ProductSnapshot

CAMERAS = ("top", "side")


def _vision_top_not_billed(candidates, judgment) -> str | None:
    """관측성 (이슈 #15): 채택된 비전 1위 후보가 과금 목록에 없으면 사유 코드.

    65표/0.86 1위가 미매핑·게이트 탈락으로 무성 소멸하고 16표 후보가
    과금돼도 아카이브만으로는 알 수 없었다 — 전략과 무관하게 파이프라인이
    "판정이 vision 순위를 뒤집었다"는 사실 자체를 기록한다."""
    if not candidates or not judgment.products:
        return None
    top = max(candidates, key=lambda c: (c.vote_count, c.confidence))
    if any(pc.product.class_id == top.class_id for pc in judgment.products):
        return None
    return f"vision_top_not_billed:class{top.class_id}"


def _with_tubes(tube_summary: dict | None, evidence) -> dict | None:
    """tube_diag에 튜브 구성 진단(tube_detail)을 동봉 — 의류 산탄의
    "한 궤적, 여러 클래스" 실측 근거. summary가 None이면 그대로."""
    if tube_summary is None or evidence is None:
        return tube_summary
    tubes = evidence.tube_detail()
    if tubes:
        tube_summary["tubes"] = tubes
    return tube_summary


@dataclass(frozen=True)
class TriggerRequest:
    zone: int
    frames: Mapping[str, Iterable[Frame]]  # 카메라별 프레임 스트림 (frames/ 산출, 1회 순회)
    loadcells: Sequence[LoadcellSample]
    ts: float
    seq: int | None = None  # D2: 카메라 시퀀스 (선택)
    # 진단 강화 (issue #6): 카메라별 원본 AVI 경로 — 오판정 시 즉시 재생 확인용.
    # model_service.handle_trigger가 payload["video_paths"]를 그대로 실어온다.
    video_paths: Mapping[str, str] = field(default_factory=dict)
    # 0711 교차존 오염: 에피소드 내 change 벽시계 앵커 (카메라 optional 필드).
    change_timestamps: Sequence[float] = ()


@dataclass
class TriggerTrace:
    processed_frames: dict[str, int] = field(default_factory=dict)
    gate_skipped_frames: dict[str, int] = field(default_factory=dict)  # I8 신설
    yolo_calls: int = 0
    timing_ms: dict[str, float] = field(default_factory=dict)
    reason_codes: list[str] = field(default_factory=list)
    # issue #6 진단(work item 3): vision_candidates=[]인데 yolo_calls는 높은
    # 케이스를 사후에 재구성하기 위한 클래스별/카메라별 요약
    # ({"classes": VotingEnsemble.debug_summary(), "filtered_out_by_camera": {...}}).
    vote_summary: dict = field(default_factory=dict)
    # 프레임별 bbox 기록 (render-session 시각 검증용, MODEL__SESSION__
    # SAVE_DETECTIONS opt-in): 추론이 실행된 프레임마다 {camera, pos,
    # detections[{class_id, conf, bbox, hand}]} — **판정 로직에 실제로
    # 기여한 검출만** (필터 체인 통과 ∧ 투표 진입 conf 이상. hand는 투표하지
    # 않으므로 체인 통과 = 래치/hand_path 기여). 필터·진입 컷 탈락분은
    # 개수 통계(vote_summary)로만 남는다 — 오버레이는 판정 근거의 재현이지
    # raw 덤프가 아니다 (2026-07-28 사용자 결정). None = 미기록(기본).
    frame_detections: list[dict] | None = None
    # 카메라별 디코드 크롭 원점 스탬프 (frame_detections의 좌표계 계약):
    # render-session이 같은 크롭으로 AVI를 디코드해야 bbox가 맞는다.
    camera_crops: dict[str, str] | None = None
    # 냉동 final delta의 시작/종료 안정값. 불안정 판정의 사후 원인 확인용.
    loadcell_terminal_levels: list[dict] | None = None
    decision_coordinate_origin: str | None = None  # bbox는 항상 위 원점, 냉동 판단 Y는 아래 원점
    directional_candidates: dict[str, tuple[VisionCandidate, ...]] = field(default_factory=dict)
    uncertain_directions: list[str] = field(default_factory=list)
    crossed_directions: list[str] = field(default_factory=list)
    freezer_return: FreezerReturnEvidence | None = None
    freezer_movement: FreezerMovementEvidence | None = None
    directional_take_order: tuple[int, ...] = ()
    take_windows: tuple[TakeWindow, ...] = ()
    take_pairs: tuple[TakePair, ...] = ()
    take_overlaps: tuple[TakePair, ...] = ()
    active_products: tuple[ActiveProduct, ...] = ()  # 판정 당시 등록무게·재고 스냅샷
    loadcell_samples: tuple[LoadcellSample, ...] = ()
    channel_weight_events: tuple[ChannelWeightEvent, ...] = ()
    loadcell_evidence: LoadcellEvidence | None = None


@dataclass(frozen=True)
class TriggerOutcome:
    event: TriggerEvent
    trace: TriggerTrace
    # 세션 아카이브(issue #6) 진단용 — pipeline.process() 자체는 0.0으로 두고,
    # worker.drain()이 실측 처리시간으로 채운다(dataclasses.replace, frozen이라).
    processing_time_ms: float = 0.0


class TriggerPipeline:
    def __init__(
        self,
        detector: Detector,
        profiles: Mapping[int, SensorProfile],
        snapshots: ActiveProductStore,
        *,
        router: JudgmentRouter | None = None,
        filters: DetectionFilterChain | None = None,
        analyzer_factory=None,  # SensorProfile -> LoadcellAnalyzer (테스트/튜닝 주입점)
        default_profile: SensorProfile = REFRIGERATOR,
        # zone이 profiles dict에 없을 때 쓰는 폴백 프로파일. 기본은 기존
        # 동작(REFRIGERATOR)과 동일 — cabinet_type=freezer 기기에서는
        # ModelService가 FREEZER를 주입해 존 미지정 시에도 냉동 프로파일이
        # 기본이 되게 한다 (MODEL__MACHINE__CABINET_TYPE 이식).
        voting_params: Mapping | None = None,
        # VotingEnsemble 생성 인자 (MODEL__VISION__* env → Settings 경유 주입).
        # None이면 라이브러리 기본값 — 기존 테스트/직접 생성 하위호환.
        segment_retry_gap_grams: float = 5.0,
        # 이슈 #10: |delta − sum(segments)|가 이 값을 넘으면 접촉 하중 오염
        # 서명으로 보고, delta 타깃 판정 실패 시 세그먼트 합 타깃으로 1회
        # 재판정한다 (아래 _segment_target_retry). 실측: 오염 트리거는 8~18g,
        # 깨끗한 트리거는 0.
        motion_evidence_enabled: bool = False,
        # 모션 변위 증거 (perception/motion_evidence.py, issue #16 후속):
        # 변위 없는 카메라×클래스의 표를 combine에서 몰수. 라이브러리 기본
        # False(하위호환 — 기존 직접 생성 테스트 보존), 운영값은 Settings가
        # True로 주입 (MODEL__VISION__MOTION_EVIDENCE).
        motion_evidence_floor_px: float | None = None,
        # None = 프로파일 기본 (냉장 10px / 냉동 12px — 원본
        # MOTION_MIN_DISPLACEMENT_PX 동형, 1:1 center-crop 좌표계 전제).
        motion_unmeasurable_policy: str = "forfeit",
        # no_motion "측정 불가" 정책 (MODEL__VISION__MOTION_UNMEASURABLE):
        # motion_evidence.py unmeasurable_policy 참조. 기본 = 현행 몰수.
        motion_measurable_min_obs: int = 3,
        # 측정 자격 최소 관측 수 (MODEL__VISION__MOTION_MEASURABLE_MIN_OBS).
        freezer_direction_configs: Mapping[str, MotionDirectionConfig] | None = None,
        # 냉동 top/경사 side별 동작 축·반납 방향·경계. None이면 기존 Y 기본값.
        held_track_min_head: int = 5,
        # T2 held 트랙 판정의 head 임계 (MotionEvidence.held_min_head 주입,
        # MODEL__VISION__HELD_TRACK_MIN_HEAD). 강등 모드 자체는 voting_params
        # 의 held_demotion으로 들어간다 — 판정은 증거층, 몰수는 투표층 소관.
        side_hand_enabled: bool = False,
        # side 카메라 hand 추론 (MODEL__VISION__SIDE_HAND_ENABLED, 이슈 #18):
        # side allowlist에 hand(0)를 포함한다. 손이 side에 흐르기 시작하면
        # 카메라별 래치(I16)·hand_path 필터가 side에서도 자동으로 작동한다 —
        # 정지 진열 상품 오투표를 손 근접 게이팅으로 걷어내는 것이 목적.
        # 기본 off = 원본 동작 (side는 상품만 추론).
        save_detections: bool = False,
        # 프레임별 bbox 기록 (MODEL__SESSION__SAVE_DETECTIONS): 추론 프레임의
        # 판정 기여 검출(필터 체인 통과 ∧ 투표 진입 conf 이상)을
        # trace.frame_detections에 남긴다 — 아카이브 동봉 후 render-session
        # CLI가 AVI 위에 오버레이한다. 판정 무변경(관측 전용), 기본 off
        # (아카이브 용량·성능 영향 차단).
        camera_crops: Mapping[str, str] | None = None,
        # 카메라별 디코드 크롭 원점 (MODEL__VIDEO__SIDE_CROP 배선) — 파이프라인
        # 자체는 디코드하지 않으므로 판정에는 무영향. save_detections 시
        # trace에 스탬프해 렌더가 동일 기하를 재현하게 하는 좌표계 계약이다.
        batch_size: int = 1,
        # T2-2 (D8 배선, MODEL__VISION__BATCH_SIZE): 게이트 통과 프레임을
        # batch_size장 모아 detector.detect_batch 1회로 추론. 검출기가
        # detect_batch를 제공하지 않으면 자동으로 프레임별 경로 유지.
        # 정확도 트레이드오프 (0728 리서치 §T2-2): 손 래치(I16) 갱신이 최대
        # batch_size-1 프레임 지연 — keepalive가 강제 추론 상한이라 위험 창은
        # 유계이나, 승격 전 G2 재생(과금 diff)으로 검증할 것.
        prefetch_depth: int = 0,
        # T2-3 (MODEL__VIDEO__PREFETCH): 카메라별 백그라운드 선행 디코드 깊이.
        # 0 = 비활성(현행). 활성 시 트리거 시작 시점에 전 카메라 스트림을
        # 함께 열어 top 추론 중 side 디코드가 은닉된다 — side 디코드 실패가
        # top 추론 결과보다 먼저 드러날 수 있다 (I1 fail-closed 방향이라 허용).
        tensor_input: bool = False,
        # T2-1 단독 (MODEL__VISION__TENSOR_INPUT): batch_size=1이어도 추론을
        # detect_batch(1프레임)로 보낸다 — GPU 전처리 효과만 분리 측정.
        # batch-1 엔진과 호환(재수출 불필요), 판정 경로는 consume 공통.
    ):
        self._detector = detector
        self._profiles = dict(profiles)
        self._snapshots = snapshots
        self._router = router or JudgmentRouter()
        self._filters = filters or DetectionFilterChain()
        self._side_hand_enabled = side_hand_enabled
        self._analyzer_factory = analyzer_factory or LoadcellAnalyzer
        self._default_profile = default_profile
        self._voting_params = dict(voting_params) if voting_params else {}
        self._segment_retry_gap = segment_retry_gap_grams
        self._motion_evidence_enabled = motion_evidence_enabled
        self._motion_evidence_floor = motion_evidence_floor_px
        self._motion_unmeasurable = motion_unmeasurable_policy
        self._motion_measurable_min_obs = motion_measurable_min_obs
        self._freezer_direction_configs = (
            dict(freezer_direction_configs) if freezer_direction_configs is not None
            else {"top": MotionDirectionConfig(), "side": MotionDirectionConfig()}
        )
        self._held_min_head = held_track_min_head
        self._save_detections = save_detections
        self._camera_crops = dict(camera_crops) if camera_crops else None
        self._batch_size = max(int(batch_size), 1)
        self._prefetch_depth = max(int(prefetch_depth), 0)
        self._tensor_input = bool(tensor_input)

    def process(self, session_id: str, req: TriggerRequest) -> TriggerOutcome:
        try:
            return self._process(session_id, req)
        except Exception as exc:
            # I1: 처리 실패는 무검출이 아니라 에러로 전파 (fail-closed)
            judgment = JudgmentResult(
                JudgmentStatus.ERROR, reason=f"processing_error:{type(exc).__name__}"
            )
            event = TriggerEvent(
                session_id,
                req.zone,
                req.ts,
                0.0,
                (),
                judgment,
                req.seq,
                status="error",
                video_paths=tuple(req.video_paths.items()),
                change_timestamps=tuple(req.change_timestamps),
            )
            return TriggerOutcome(event, TriggerTrace(reason_codes=["processing_error"]))

    def _process(self, session_id: str, req: TriggerRequest) -> TriggerOutcome:
        profile = self._profiles.get(req.zone, self._default_profile)
        snapshot = self._snapshots.snapshot()
        trace = TriggerTrace(
            active_products=snapshot.products,
            loadcell_samples=tuple(req.loadcells),
            decision_coordinate_origin=(
                "bottom_left" if not profile.weight_is_discriminative else None
            )
        )
        if snapshot.source == "last_valid":
            trace.reason_codes.append("snapshot_source=last_valid")  # I2 폴백 기록

        if not snapshot.inference_allowed:
            # I2: 빈 allowlist → 추론 차단 (YOLO 호출 0)
            trace.reason_codes.append("empty_allowlist_fail_closed")
            judgment = JudgmentResult(
                JudgmentStatus.NO_DETECTION, reason="empty_allowlist_fail_closed"
            )
            return self._outcome(session_id, req, 0.0, (), judgment, trace)

        analyzer = self._analyzer_factory(profile)
        started = time.perf_counter()
        analysis = analyzer.analyze(req.loadcells)
        trace.timing_ms["loadcell"] = (time.perf_counter() - started) * 1000.0
        trace.channel_weight_events = tuple(analysis.events)
        trace.loadcell_evidence = LoadcellEvidence(
            (analysis.observed_delta_weight if analysis.observed_delta_weight is not None
             else analysis.delta_weight),
            analysis.events, analysis.pending_returns, tuple(req.loadcells),
            getattr(analyzer, "stabilization_wait_s", 1.0),
        )
        if analysis.terminal_levels:
            trace.loadcell_terminal_levels = [
                {
                    "channel": level.channel,
                    "start_median": level.start_median,
                    "end_median": level.end_median,
                    "start_span": level.start_span,
                    "end_span": level.end_span,
                }
                for level in analysis.terminal_levels
            ]
            if not profile.weight_is_discriminative:
                limit = profile.final_stability_span_grams
                for level in analysis.terminal_levels:
                    if limit is not None and level.start_span > limit:
                        trace.reason_codes.append(
                            f"freezer_weight_baseline_unstable:ch{level.channel}:"
                            f"span={level.start_span:.1f}g:limit={limit:.1f}g"
                        )
        vision_only = not analysis.stabilized and analysis.reason in (
            "insufficient_samples",
            "insufficient_stable_regions",
        )  # 로드셀 신뢰 불가 → vision 강제
        if vision_only:
            # 관측성 (이슈 #14): vision_only의 원인(insufficient_samples vs
            # insufficient_stable_regions)이 아카이브에 남지 않으면 로드셀
            # 실패 유형을 사후 구분할 수 없다.
            trace.reason_codes.append(f"loadcell_{analysis.reason}")
        if analysis.reason == "needs_return_stabilization":
            # 대기량은 별도 보존하고 이미 확인된 채널만 이번 판정에 사용한다.
            trace.reason_codes.append("return_stabilization_pending")
            if analysis.events:
                trace.reason_codes.append("settled_channels_preserved")
        if analysis.reason == "final_delta_unstable":
            trace.reason_codes.append("loadcell_final_delta_unstable")
        delta = analysis.delta_weight
        below_profile_gate = (
            not vision_only and abs(delta) < profile.min_weight_change_grams
        )
        below_pilot_gate = (
            profile.min_trigger_delta_grams is not None
            and abs(delta) < profile.min_trigger_delta_grams
        )
        masked = (below_profile_gate or below_pilot_gate) and _freezer_masked_movement(
            profile, analysis.segments, snapshot.products, trace)
        pending_vision = any(
            e.delta_grams >= (profile.min_trigger_delta_grams or profile.min_weight_change_grams)
            for e in analysis.pending_returns
        )
        if (below_profile_gate or below_pilot_gate) and not masked and not pending_vision:
            # 저무게 스킵: vision 전체 생략 = YOLO 호출 0 (QA Q8)
            trace.reason_codes.append("low_weight_skip")
            judgment = JudgmentResult(
                JudgmentStatus.NO_DETECTION,
                reason=("return_stabilization_pending" if analysis.pending_returns
                        else "below_min_weight_change"),
                strategy=("return_stabilization_pending" if analysis.pending_returns
                          else "low_weight_skip"),
            )
            return self._outcome(session_id, req, delta, analysis.segments, judgment, trace)

        # 반납만 대기 중인 클립도 기존처럼 비전 증거를 수집한다. 대기량을
        # 판정 delta에 섞지 않으며, 다음 창이 이미 반납 후 값에서 시작할 때 사용한다.
        vision_delta = (analysis.observed_delta_weight
                        if pending_vision and not analysis.events else delta)
        started = time.perf_counter()
        candidates = self._run_vision(req, profile, snapshot, vision_delta, trace)
        trace.timing_ms["vision"] = (time.perf_counter() - started) * 1000.0
        if not profile.weight_is_discriminative:
            terminals = {level.channel: level for level in analysis.terminal_levels}
            span_limit = profile.final_stability_span_grams
            stable_channels = ()
            if (analysis.events and span_limit is not None and all(
                event.channel in terminals
                and terminals[event.channel].start_span <= span_limit
                and terminals[event.channel].end_span <= span_limit
                for event in analysis.events
            )):
                stable_channels = tuple(
                    terminals[event.channel].end_median - terminals[event.channel].start_median
                    for event in analysis.events
                )
            trace.freezer_movement = FreezerMovementEvidence(
                trace.directional_candidates.get("take", ()),
                trace.directional_candidates.get("return", ()),
                analysis.stabilized and analysis.trailing_return_stabilized,
                tuple(event.delta_grams for event in analysis.events),
                trace.directional_take_order,
                stable_channels,
                trace.take_windows,
                trace.take_pairs,
                tuple(ChannelWeightEvidence(
                    level.channel,
                    next((event.delta_grams for event in analysis.events
                          if event.channel == level.channel), 0.0),
                    level.start_median, level.end_median, level.start_span, level.end_span,
                    req.loadcells[0].ts, req.loadcells[2].ts,
                    req.loadcells[-3].ts, req.loadcells[-1].ts,
                ) for level in analysis.terminal_levels) if len(req.loadcells) >= 6 else (),
                trace.take_overlaps,
            )
            if (analysis.stabilized and not analysis.trailing_return_stabilized
                    and trace.freezer_movement.return_candidates):
                trace.reason_codes.append("mixed_return_stabilization_pending")
        if masked:
            # D2: 영상·채널 증거만 남기고 트리거 단계에서는 청구하지 않는다 — 순변화가
            # 작아 무게로 개수를 검증할 수 없고(같은 상품을 꺼냈다 넣은 왕복도 같은 모양),
            # 작은 순변화를 반납 증거로 만들지도 않는다. 청구는 CLOSE 혼합 분해가 반납
            # 이력과 함께 검증할 때만 생긴다.
            judgment = JudgmentResult(
                JudgmentStatus.NO_DETECTION,
                reason="freezer_masked_movement",
                strategy="freezer_masked_movement",
            )
            return self._outcome(
                session_id, req, delta, analysis.segments, judgment, trace, candidates
            )
        if pending_vision and (below_profile_gate or below_pilot_gate):
            return self._outcome(
                session_id, req, delta, analysis.segments,
                JudgmentResult(JudgmentStatus.NO_DETECTION,
                               reason="return_stabilization_pending",
                               strategy="return_stabilization_pending"), trace, candidates,
            )
        if not profile.weight_is_discriminative and delta >= profile.min_weight_change_grams:
            # 양수 순변화의 반납 증거. 혼합 행동은 CLOSE에서 별도로 순변화를 검증한다.
            returning = trace.directional_candidates.get("return", ())
            trace.freezer_return = FreezerReturnEvidence(
                tuple(returning or candidates), analysis.stabilized,
                "return_direction" if returning else "video",
            )
        ctx = JudgmentContext(
            zone=req.zone,
            profile=profile,
            delta_weight=delta,
            segments=analysis.segments,
            vision_candidates=candidates,
            active_products=snapshot.products,
            vision_only=vision_only,
        )
        if len(analysis.events) >= 2:
            judgment = self._judge_tray_events(ctx, analysis, trace)
        else:
            judgment = self._router.judge(ctx)
            judgment = self._segment_target_retry(ctx, judgment, analysis, trace)
            retried = carried_take_retry(
                self._router, ctx, judgment, trace.vote_summary,
                self._voting_params.get("min_vote_share", 0.0),
            )
            if retried is not None:
                judgment, revived = retried
                candidates = (*candidates, *revived)
                trace.reason_codes.append("freezer_carried_retry")
        top_code = _vision_top_not_billed(candidates, judgment)
        if top_code:
            trace.reason_codes.append(top_code)
        return self._outcome(
            session_id, req, delta, analysis.segments, judgment, trace, candidates
        )

    def _judge_tray_events(
        self,
        ctx: JudgmentContext,
        analysis,
        trace: TriggerTrace,
    ) -> JudgmentResult:
        """2단계: 트레이별 동시 이벤트를 이벤트당 1회씩 개별 판정 후 병합.

        채널별 무게로 기존 판정을 시도한다. 채널 변화가 상품 하나의 무게와
        항상 같지는 않다. 냉동에서는 취출 구간 증거도 보존해 CLOSE의 공동
        배정에서 개별 채널과 층 합계를 함께 검증한다.
        비전 후보 풀은 공유(영상 1개, YOLO 재실행 없음) — 각 이벤트가 자기
        무게로 풀에서 자기 상품을 고른다 (_segment_target_retry와 같은
        zero-GPU 재판정 패턴). 1차 판정 후 형제 이벤트가 소진한 정체성을
        빼고 미확정 이벤트를 1회 재판정한다 (_pool_exhaustion_retry, 이슈 #16).
        """
        trace.reason_codes.append(f"multi_tray_events:{len(analysis.events)}")
        results: list[tuple[ChannelWeightEvent, JudgmentResult]] = []
        for ev in analysis.events:
            # ③ 2026-11-26 (11-18 4390e7a 복원): 냉동의 작은 채널 변화(파일럿 50g 미만,
            # 손 접촉 잔여)는 상품으로 판정하지 않는다 — 판정하면 공유 카메라의 다른 층
            # 후보가 무게 불일치 PARTIAL로 청구된다. 채널 측정값은 movement에 그대로 남는다.
            if (not ctx.profile.weight_is_discriminative
                    and abs(ev.delta_grams) < (ctx.profile.min_trigger_delta_grams
                                               or ctx.profile.min_weight_change_grams)):
                trace.reason_codes.append(f"freezer_small_channel:ch{ev.channel}:{ev.delta_grams:+.1f}g")
                continue
            results.append((ev, self._judge_event(ctx, ev, trace)))
        if not results:
            return JudgmentResult(JudgmentStatus.NO_DETECTION, reason="no_product_channel")
        results = self._pool_exhaustion_retry(ctx, results, trace)
        results = self._collision_complete_retry(ctx, results, trace)
        results = self._collision_partial_retry(ctx, results, trace)

        complete = [
            (ev, j) for ev, j in results
            if j.status is JudgmentStatus.COMPLETE and j.products
        ]
        # 설계 4 (issue #16, docs/devdoc/design/0722_issue16_arbitration_design.md): 정산기는
        # 에러가 아닌 모든 판정의 products를 집계하므로(단일 트리거의 near-gate
        # PARTIAL은 과금된다 — #15 정답 경로), 병합만 COMPLETE 한정이면 두
        # 취출이 한 영상에 담겼다는 이유로 덜 과금된다. 고유 정체성 PARTIAL은
        # 과금에 포함한다. 가드 2중: ① 형제 COMPLETE와 정체성이 겹치면 표-그림자
        # 오염 산물이라 제외, ② PARTIAL끼리 겹쳐도 대칭 오염 가능성이라 전부
        # 제외 (과청구가 미청구보다 나쁘다, I13/D9).
        complete_ids = {
            pc.product.class_id for _, j in complete for pc in j.products
        }
        partials = [
            (ev, j) for ev, j in results
            if j.status is JudgmentStatus.PARTIAL and j.products
        ]
        partial_billable = []
        for ev, j in partials:
            ids = {pc.product.class_id for pc in j.products}
            if ids & complete_ids:
                continue  # 가드 ①
            other_ids = {
                pc.product.class_id
                for oev, oj in partials
                if oj is not j
                for pc in oj.products
            }
            if ids & other_ids:
                continue  # 가드 ②
            partial_billable.append((ev, j))
            trace.reason_codes.append(f"partial_billed:ch{ev.channel}")
        billable = complete + partial_billable
        if len(partials) > 1 and not billable:
            trace.reason_codes.append("freezer_multi_tray_identity_collision")

        merged: dict[str, ProductCount] = {}
        for _, j in billable:
            for pc in j.products:
                prev = merged.get(pc.product.product_id)
                merged[pc.product.product_id] = ProductCount(
                    pc.product, (prev.count if prev else 0) + pc.count
                )
        reasons = "+".join(
            f"ch{ev.channel}:{j.reason or j.status.value}" for ev, j in results
        )
        if partial_billable:
            reasons += ";partial_billed:" + ",".join(
                f"ch{ev.channel}" for ev, _ in partial_billable
            )
        strategies = ",".join(j.strategy or "-" for _, j in results)
        if len(complete) == len(results):
            status = JudgmentStatus.COMPLETE
            confidence = min(j.confidence for _, j in results)
        elif billable:
            # 일부 트레이만 확정/과금 — 미확정 트레이는 reason에 남긴다
            # (악화 금지, I3 태도)
            status = JudgmentStatus.PARTIAL
            confidence = min(j.confidence for _, j in billable)
        else:
            status = JudgmentStatus.NO_DETECTION
            confidence = 0.0
        if status is not JudgmentStatus.COMPLETE and not ctx.profile.weight_is_discriminative:
            spanning = tray_spanning_judgment(
                self._router, ctx, [j for _, j in results], analysis.segments,
            )
            if spanning is not None:
                trace.reason_codes.append("freezer_tray_spanning")
                return spanning
            if not billable:
                shared = tray_shared_identity_judgment(
                    ctx, [j for _, j in results], [ev.delta_grams for ev, _ in results],
                    trace.vote_summary,
                    count_unit_slack=getattr(self._router, "_count_unit_slack", 5.0),
                )
                if shared is not None:
                    trace.reason_codes.append("freezer_tray_shared_identity")
                    return shared
        return JudgmentResult(
            status,
            tuple(merged.values()),
            confidence,
            reason=f"multi_tray[{reasons}]",
            strategy=f"multi_tray[{strategies}]",
        )

    def _judge_event(
        self, ctx: JudgmentContext, ev: ChannelWeightEvent, trace: TriggerTrace, **overrides
    ) -> JudgmentResult:
        """트레이 이벤트 1건을 자기 무게(delta/segments)로 판정 + 세그먼트
        타깃 재시도. overrides는 컨텍스트 추가 치환(재판정의 남은 후보 풀)."""
        ectx = replace(ctx, delta_weight=ev.delta_grams, segments=ev.segments, **overrides)
        return self._segment_target_retry(ectx, self._router.judge(ectx), ev, trace)

    def _complete_retry(
        self, ctx: JudgmentContext, ev: ChannelWeightEvent,
        remaining: tuple[VisionCandidate, ...], trace: TriggerTrace, code: str, suffix: str,
    ) -> JudgmentResult | None:
        """남은 후보 풀로 이벤트를 1회 재판정 — 시도 자체를 trace에 기록하고
        (I8), COMPLETE로 개선될 때만 reason에 suffix를 붙여 반환한다.
        개선 실패면 None — 호출측이 원 판정을 유지한다 (악화 금지, I3 태도)."""
        trace.reason_codes.append(f"{code}:ch{ev.channel}")
        retried = self._judge_event(ctx, ev, trace, vision_candidates=remaining)
        if retried.status is JudgmentStatus.COMPLETE and retried.products:
            return replace(retried, reason=(retried.reason or retried.status.value) + suffix)
        return None

    def _pool_exhaustion_retry(
        self,
        ctx: JudgmentContext,
        results: list[tuple[ChannelWeightEvent, JudgmentResult]],
        trace: TriggerTrace,
    ) -> list[tuple[ChannelWeightEvent, JudgmentResult]]:
        """2-pass 소진 재판정 (이슈 #16): 형제 트레이가 COMPLETE로 소진한
        정체성을 미확정 이벤트의 후보 풀에서 빼고 1회 재판정한다.

        동시 다중 트레이 취출은 영상(투표 풀)이 하나라 트레이별 상품이 표를
        나눠 갖는다 — ch0 상품이 득표 1위면 ch1 판정에서 single_share 게이트가
        진짜 상품(2위권)을 배제하고, near-gate가 1위 정체성을 PARTIAL로 보존한
        채 조기 반환해 ch1 상품이 무성 소멸한다 (실사고 #16: 155g 베이글
        62표가 −135g 이벤트를 near-gate로 가로채 135g 상품 12표/conf 1.0이
        미과금 — CLOSE 냉동 재solve도 다품종 금지라 복구 불가).

        무게로 정체성을 고르는 게 아니다(I-V 유지) — 이미 설명된 정체성을
        제거하고 남은 득표 순위에 다시 맡길 뿐. 채택은 COMPLETE로 개선될
        때만 (악화 금지, I3 태도). ERROR 이벤트는 재판정하지 않는다 (I1).

        한계 (기록): 같은 상품이 두 트레이에 있고 한쪽 delta가 오염된 경우,
        제거 후 남은 후보의 무게 우연 적합이 오과금할 수 있다. 그 경우 기존
        동작(near-gate PARTIAL 미과금)은 매출 누락이었고, 재판정 흔적이
        reason 접미사(+pool_exhaustion)와 trace로 아카이브에 남아 사후 식별
        가능하다 — 미과금 확정보다 관측 가능한 과금 시도를 택한다."""
        consumed = {
            pc.product.class_id
            for _, j in results
            if j.status is JudgmentStatus.COMPLETE
            for pc in j.products
        }
        if not consumed:
            return results
        out: list[tuple[ChannelWeightEvent, JudgmentResult]] = []
        for ev, j in results:
            if j.status not in (JudgmentStatus.PARTIAL, JudgmentStatus.NO_DETECTION):
                out.append((ev, j))
                continue
            remaining = tuple(
                c for c in ctx.vision_candidates if c.class_id not in consumed
            )
            if not remaining or len(remaining) == len(ctx.vision_candidates):
                out.append((ev, j))  # 풀 변화 없음(소진 정체성 미포함) 또는 전멸
                continue
            rj = self._complete_retry(
                ctx, ev, remaining, trace,
                "multi_tray_pool_exhaustion_retry", "+pool_exhaustion",
            )
            out.append((ev, rj if rj is not None else j))  # 악화 금지 — 원 판정 유지
        return out

    def _collision_complete_retry(
        self,
        ctx: JudgmentContext,
        results: list[tuple[ChannelWeightEvent, JudgmentResult]],
        trace: TriggerTrace,
    ) -> list[tuple[ChannelWeightEvent, JudgmentResult]]:
        """동일 무게 충돌의 중복 COMPLETE만 남은 후보로 재판정한다."""
        complete_by_class: dict[int, list[int]] = {}
        guard_by_class: dict[int, list[int]] = {}
        for index, (_, judgment) in enumerate(results):
            if judgment.status is not JudgmentStatus.COMPLETE:
                continue
            for product_count in judgment.products:
                class_id = product_count.product.class_id
                complete_by_class.setdefault(class_id, []).append(index)
                if judgment.reason == "same_weight_collision_guard":
                    guard_by_class.setdefault(class_id, []).append(index)

        duplicate_indexes: set[int] = set()
        for class_id, guard_indexes in guard_by_class.items():
            indexes = complete_by_class[class_id]
            if len(indexes) < 2:
                continue
            if any(index not in guard_indexes for index in indexes):
                duplicate_indexes.update(guard_indexes)
            else:
                duplicate_indexes.update(guard_indexes[1:])
        if not duplicate_indexes:
            return results

        consumed = {
            product_count.product.class_id
            for index, (_, judgment) in enumerate(results)
            if index not in duplicate_indexes
            for product_count in judgment.products
        }
        for class_id, indexes in complete_by_class.items():
            if any(index not in duplicate_indexes for index in indexes):
                consumed.add(class_id)
        out = list(results)
        for index in sorted(duplicate_indexes):
            ev, judgment = results[index]
            remaining = tuple(
                candidate
                for candidate in ctx.vision_candidates
                if candidate.class_id not in consumed
            )
            if not remaining:
                continue
            retried = self._complete_retry(
                ctx, ev, remaining, trace,
                "multi_tray_collision_complete_retry", "+collision_complete_retry",
            )
            if retried is not None:
                out[index] = (ev, retried)
                consumed.update(
                    product_count.product.class_id for product_count in retried.products
                )
            else:
                out[index] = (ev, judgment)
        return out

    def _collision_partial_retry(
        self,
        ctx: JudgmentContext,
        results: list[tuple[ChannelWeightEvent, JudgmentResult]],
        trace: TriggerTrace,
    ) -> list[tuple[ChannelWeightEvent, JudgmentResult]]:
        """collision COMPLETE와 같은 class의 PARTIAL을 남은 후보로 보정한다."""
        collision_classes = {
            pc.product.class_id
            for _, judgment in results
            if judgment.status is JudgmentStatus.COMPLETE
            and judgment.reason == "same_weight_collision_guard"
            for pc in judgment.products
        }
        if not collision_classes:
            return results
        out = list(results)
        for index, (ev, judgment) in enumerate(results):
            if judgment.status is not JudgmentStatus.PARTIAL:
                continue
            if not any(pc.product.class_id in collision_classes for pc in judgment.products):
                continue
            alternatives = [
                (candidate, product)
                for candidate in ctx.vision_candidates
                if candidate.class_id not in collision_classes
                for product in ctx.active_products
                if product.class_id == candidate.class_id
                and product.stock_qty > 0
                and product.unit_weight > 0
                and abs(abs(ev.delta_grams) - product.unit_weight)
                <= ctx.profile.tolerance_grams * 3.0
            ]
            if not alternatives:
                continue
            candidate, product = max(
                alternatives, key=lambda item: (item[0].vote_count, item[0].confidence)
            )
            out[index] = (
                ev,
                JudgmentResult(
                    JudgmentStatus.PARTIAL,
                    (ProductCount(product, 1),),
                    confidence=candidate.confidence * 0.5,
                    reason="multi_tray_collision_alternative_partial",
                    strategy="multi_tray_collision_alternative_partial",
                ),
            )
            trace.reason_codes.append(f"multi_tray_collision_partial_retry:ch{ev.channel}")
        return out

    def _segment_target_retry(
        self, ctx: JudgmentContext, judgment: JudgmentResult, analysis, trace: TriggerTrace
    ) -> JudgmentResult:
        """오염 delta 이중 타깃 재시도 (이슈 #10).

        취출 시 손이 선반을 누르는 접촉 하중(press transient)이 delta 또는
        세그먼트 한쪽을 왜곡한다 — 어느 쪽이 진실에 가까운지는 케이스마다
        다르므로(실측: delta가 맞는 세션과 세그먼트가 맞는 세션이 공존)
        delta 타깃을 우선하되, **실패했고 오염 서명(|delta − sum(segments)|
        > gap)이 있을 때만** 세그먼트 합을 타깃으로 라우터를 1회 재실행한다.

        비용: YOLO 재실행 없음 — 이미 집계된 vision_candidates로 순수 CPU
        재판정(수 ms). 깨끗한 트리거(delta == seg합)는 발동 자체가 없다.
        재시도도 COMPLETE에 못 미치면 원 판정 유지 (악화 금지, I3 태도).
        """
        if judgment.status is JudgmentStatus.COMPLETE or ctx.vision_only:
            return judgment
        if ctx.delta_weight >= 0 or not analysis.segments:
            return judgment
        seg_sum = sum(s.delta_grams for s in analysis.segments)
        if seg_sum >= 0 or abs(ctx.delta_weight - seg_sum) <= self._segment_retry_gap:
            return judgment
        trace.reason_codes.append("segment_target_retry")  # I8: 시도 자체를 기록
        retry = self._router.judge(replace(ctx, delta_weight=seg_sum))
        if retry.status is not JudgmentStatus.COMPLETE or not retry.products:
            return judgment
        return replace(retry, reason=retry.reason + "+segment_target_retry")

    def _run_vision(
        self,
        req: TriggerRequest,
        profile: SensorProfile,
        snapshot: ProductSnapshot,
        delta: float,
        trace: TriggerTrace,
    ) -> tuple[VisionCandidate, ...]:
        voting = VotingEnsemble(**self._voting_params)
        evidence = None
        if self._motion_evidence_enabled:
            floor = (
                self._motion_evidence_floor
                if self._motion_evidence_floor is not None
                else profile.motion_evidence_floor_px
            )
            evidence = MotionEvidence(
                floor_px=floor,
                held_min_head=self._held_min_head,
                unmeasurable_policy=self._motion_unmeasurable,
                measurable_min_obs=self._motion_measurable_min_obs,
                direction_configs=(
                    self._freezer_direction_configs if not profile.weight_is_discriminative
                    else None
                ),
            )
            voting.attach_motion_evidence(evidence)
        filtered_out: dict[str, int] = {}  # 진단(work item 3): 카메라별 필터 제거 개수
        detector_seconds = 0.0
        # P0-2 (원본 _inference_allowed_class_ids 동형): 판매중 상품의 매핑된
        # class만 추론 허용 — 미매핑 센티널(-1)은 제외. hand는 top에 항상,
        # side에는 side_hand_enabled일 때만 포함한다 (기본 off = 원본 동작 —
        # hand-path 추적이 top 소관이던 원본과 달리, 켜면 side도 손 근접
        # 게이팅으로 정지 진열 오투표를 거른다. 이슈 #18).
        # 매핑된 상품이 0개면 빈 목록 = fail-closed (검출 0, 어댑터 계약).
        product_ids = sorted({p.class_id for p in snapshot.products if p.class_id >= 0})
        if not product_ids:
            trace.reason_codes.append("no_mapped_class_ids")
        with_hand = tuple(dict.fromkeys((*product_ids, HAND_CLASS_ID)))
        allowed_by_camera: dict[str, tuple[int, ...]] = {
            "top": with_hand,
            "side": with_hand if self._side_hand_enabled else tuple(product_ids),
        }
        # 트리거 단위 상태 초기화: 단계별 제거 카운터(issue #6 2차) + 손 궤적·
        # 정지 트랙(이슈 #10 — 이전 영상의 좌표가 다음 영상 필터 기준이 되던 결함)
        self._filters.reset_trigger_state()
        # top ROI 방향 게이트 (P1-5): delta가 0이면 top ROI 미적용 (원본 동형)
        self._filters.set_trigger_delta(delta)
        def consume(camera: str, pos: int, raw: list, latch: HandLatch) -> int:
            """추론 1프레임 결과 소비 — 필터→기록→증거→투표→래치. 필터 제거 수 반환.

            배치/비배치 공통 단일 경로: 순서·의미가 프레임별 detect와 동일해야
            배치 활성화가 판정을 바꾸지 않는다 (T2-2 승인 조건)."""
            detections = self._filters.apply(camera, raw)
            trace.yolo_calls += 1
            if self._save_detections:
                # 검출 0 프레임도 기록한다 — 렌더에서 "게이트 스킵"과
                # "추론했으나 무검출"을 구분할 유일한 근거.
                self._record_frame_detections(trace, camera, pos, detections)
            tids = (
                # pos 전달 = T1 트랙별 위치 계측 (motion_evidence.py)
                evidence.observe(camera, detections, pos=pos)
                if evidence is not None
                else None
            )
            hand_now = any(d.is_hand for d in detections)
            voting.add_frame(
                camera, detections, track_ids=tids, pos=pos,
                # 래치는 아직 이전 프레임 상태 — 현재 프레임 손은 hand_now가
                # 커버하고, 래치의 퇴장 유예(pending) 구간은 active가 커버한다.
                hand_active=hand_now or latch.active,
            )
            latch.update_after_inference(hand_now)
            return len(raw) - len(detections)

        # T2-2: batch_size > 1(마이크로배치) 또는 tensor_input(T2-1 단독 —
        # 1프레임 배치로 GPU 전처리만)일 때 배치 경로. detect_batch를 제공하지
        # 않는 검출기는 어느 쪽이든 프레임별 경로 유지 (duck-typing).
        batch_detect = (
            getattr(self._detector, "detect_batch", None)
            if (self._batch_size > 1 or self._tensor_input)
            else None
        )
        streams: dict[str, object] = {}

        def _camera_iters():
            """(camera, frame_iter) 시퀀스 — 스트림 오픈 시점이 모드를 가른다.

            프리페치 활성: 전 카메라를 **트리거 시작 시점에** 함께 연다 (T2-3
            — top 추론 중 side 디코드가 백그라운드에서 진행). 비활성(기본):
            현행과 동일하게 **카메라 차례가 왔을 때** 연다 — LazyAviFrames의
            __getitem__이 곧 ffmpeg spawn이라, 미리 열면 기본값에서도 side
            디코더가 조기 기동해 "기본값 = 현행 동작" 계약이 깨진다.
            어느 모드든 streams에 등록해 outer finally가 정리한다 (I1: 오픈
            실패 전파 전에 앞서 만든 프리페처부터 닫는다)."""
            if self._prefetch_depth > 0:
                for camera in CAMERAS:
                    frames = req.frames.get(camera)
                    if frames is None:
                        continue  # 빈 스트림(list)/미제공 모두 순회 0회
                    streams[camera] = PrefetchFrames(
                        iter(frames), depth=self._prefetch_depth
                    )
                yield from streams.items()
                return
            for camera in CAMERAS:
                frames = req.frames.get(camera)
                if frames is None:
                    continue
                it = iter(frames)
                streams[camera] = it
                yield camera, it

        try:
            for camera, frame_iter in _camera_iters():
                latch = HandLatch()  # 카메라별 래치 (hand-path는 카메라별, L3 계약과 동형)
                gate = MotionGate(profile, latch)
                camera_filtered_out = 0
                pos = -1  # held-object A-1 계측: 게이트 스킵 포함 디코드 위치
                allowed = allowed_by_camera.get(camera, tuple(product_ids))
                pending: list[tuple[int, object]] = []  # 배치 대기 (pos, full)

                def flush_pending(
                    # B023 대응: 루프 변수는 기본 인자로 바인딩 — 정의 시점
                    # 값으로 고정해 카메라 반복 간 오염 가능성을 원천 차단.
                    *,
                    _camera=camera,
                    _latch=latch,
                    _allowed=allowed,
                    _pending=pending,
                ) -> None:
                    """대기 배치 1회 추론 후 프레임별 순차 소비 (T2-2)."""
                    nonlocal camera_filtered_out, detector_seconds
                    started = time.perf_counter()
                    results = batch_detect(
                        [f for _, f in _pending], allowed_class_ids=_allowed
                    )
                    detector_seconds += time.perf_counter() - started
                    for (bpos, _), raw in zip(_pending, results, strict=True):
                        camera_filtered_out += consume(_camera, bpos, list(raw), _latch)
                    _pending.clear()

                try:
                    for frame in frame_iter:
                        pos += 1
                        # FrameBundle이면 게이트는 다운스케일 뷰, 검출기는 풀 프레임
                        decision = gate.evaluate(getattr(frame, "gate_view", frame))
                        if not decision.infer:
                            continue
                        if batch_detect is None:
                            started = time.perf_counter()
                            raw = list(
                                self._detector.detect(
                                    getattr(frame, "full", frame),
                                    allowed_class_ids=allowed,
                                )
                            )
                            detector_seconds += time.perf_counter() - started
                            camera_filtered_out += consume(camera, pos, raw, latch)
                        else:
                            # I16 주의: 배치 대기 중에는 래치 갱신이 늦으므로
                            # 게이트가 최대 batch-1 프레임을 구식 래치로 판단
                            # 한다 — keepalive가 강제 추론 상한 (ctor 주석).
                            pending.append((pos, getattr(frame, "full", frame)))
                            if len(pending) >= self._batch_size:
                                flush_pending()
                    if pending:
                        flush_pending()  # 잔여분 — 어댑터가 배치 크기로 패딩
                finally:
                    # 예외로 스트림을 버릴 때도 cv2/subprocess 리소스가 즉시
                    # 해제되도록 제너레이터를 명시적으로 닫는다 (list 등 close 없는
                    # 이터레이터는 getattr로 안전 무시).
                    closer = getattr(frame_iter, "close", None)
                    if closer is not None:
                        closer()
                trace.processed_frames[camera] = gate.processed_frames
                trace.gate_skipped_frames[camera] = gate.gate_skipped_frames
                filtered_out[camera] = camera_filtered_out
        finally:
            # 프리페처 백그라운드 스레드 정리 — 앞 카메라 예외로 아예 순회하지 않은
            # 카메라(side 등)의 선행 디코드도 여기서 멈춘다 (close 멱등).
            for stream in streams.values():
                closer = getattr(stream, "close", None)
                if closer is not None:
                    try:
                        closer()
                    except Exception:  # noqa: BLE001 — 정리 실패는 비치명
                        pass
        trace.vote_summary = {
            "classes": voting.debug_summary(),
            "filtered_out_by_camera": filtered_out,
            # issue #6 2차 진단 확장: 필터 단계별(side_roi/hand_path) 제거 수와
            # 투표 진입 컷(entry_conf) 탈락 수 — "후보 0"이 어디서 죽었는지
            # (모델 미검출/필터/진입 컷/결합 임계) 세션 아카이브에서 즉시 구분.
            "filter_drops_by_stage": self._filters.drop_stats,
            "entry_dropped_by_camera": dict(voting.entry_dropped),
            # 변위 증거 진단 (issue #16 후속): 카메라×클래스별 통과/최대경로/
            # 임계 — rejected_by: "no_motion"의 근거를 아카이브에서 재구성.
            "motion_evidence": evidence.summary() if evidence is not None else None,
            # T2 held 강등 관측 (shadow/active 공통): 카메라×클래스별
            # [held 표, 전체 표] — 승격 게이트는 analyze-sessions가 라벨과
            # 대조한다 (정답 클래스 held 플래그 = 승격 보류 신호).
            "held_shadow": voting.held_summary(),
            # 튜브 진단 (판정 영향 0): 클래스별 유효표·결정적 소수 표 수·
            # 튜브 conf + 튜브 구성(tubes) — "한 궤적, 여러 클래스"(의류 산탄)
            # 실패 모드를 아카이브에서 확인하는 관측치. 구 tube_shadow(갭 4종
            # 승격 장치)는 2026-07-30 폐기.
            "tube_diag": _with_tubes(voting.tube_summary(), evidence),
        }
        trace.timing_ms["detector"] = detector_seconds * 1000.0
        if voting.ratio_denominator != "gate":
            # 분모 의미가 바뀐 세션임을 아카이브에 명시 — 과거 세션과
            # vote_ratio를 섞어 비교할 때의 단일 정의(함정 #4) 보호.
            trace.vote_summary["ratio_denominator"] = voting.ratio_denominator
        if evidence is not None and not profile.weight_is_discriminative:
            trace.take_windows = evidence.take_windows({
                camera: self._voting_params.get(f"entry_conf_{camera}", 0.0)
                for camera in CAMERAS
            })
            trace.take_pairs = evidence.take_pairs({
                camera: self._voting_params.get(f"entry_conf_{camera}", 0.0)
                for camera in CAMERAS
            }, trace.take_windows)
            trace.take_overlaps = evidence.take_overlaps({
                camera: self._voting_params.get(f"entry_conf_{camera}", 0.0)
                for camera in CAMERAS
            }, trace.take_windows)
            frames, uncertain, crossed = evidence.action_frames({
                camera: self._voting_params.get(f"entry_conf_{camera}", 0.0)
                for camera in CAMERAS
            })
            for direction, observations in frames.items():
                action_voting = VotingEnsemble(**self._voting_params)
                for (camera, pos), detections in sorted(observations.items()):
                    action_voting.add_frame(camera, detections, pos=pos)
                trace.directional_candidates[direction] = action_voting.combine()
                observed_ids = {d.class_id for detections in observations.values()
                                for d in detections}
                accepted_ids = {c.class_id for c in trace.directional_candidates[direction]}
                if observed_ids - accepted_ids:
                    uncertain.add(direction)
                if direction == "take":
                    first_by_camera: dict[str, dict[int, int]] = {}
                    for (camera, pos), detections in sorted(observations.items()):
                        first = first_by_camera.setdefault(camera, {})
                        for detection in detections:
                            if detection.class_id in accepted_ids:
                                first.setdefault(detection.class_id, pos)
                    orders = [tuple(sorted(first, key=first.get))
                              for first in first_by_camera.values() if first]
                    distinct = all(len(first) == len(set(first.values()))
                                   for first in first_by_camera.values())
                    if orders and distinct and all(order == orders[0] for order in orders):
                        trace.directional_take_order = orders[0]
            trace.uncertain_directions = sorted(uncertain)
            trace.crossed_directions = sorted(crossed)
        candidates = voting.combine()
        if not profile.weight_is_discriminative and delta < 0:
            supported = {w.class_id for w in trace.take_windows}
            supported.update(c.class_id for c in trace.directional_candidates.get("take", ())
                             if c.vote_count >= 3)
            revived = voting.share_rejected_candidates(supported)
            for c in revived:
                trace.reason_codes.append(f"freezer_take_candidate_restored:class{c.class_id}")
            candidates = tuple(sorted((*candidates, *revived),
                                      key=lambda c: (-c.vote_count, -c.confidence)))
        return candidates

    def _record_frame_detections(
        self, trace: TriggerTrace, camera: str, pos: int, detections
    ) -> None:
        """추론 프레임 1장의 bbox 기록 (save_detections 탭).

        판정 로직에 실제로 기여한 검출만 남긴다 (2026-07-28 사용자 결정):
        입력은 이미 필터 체인 통과분이고, 여기서 투표 진입 conf
        (VotingEnsemble entry_conf_top/side와 동일 소스 self._voting_params,
        기본 0.0) 미만의 비손 검출을 추가로 거른다 — 진입 컷 탈락 표는
        투표에 들어가지 않으므로 오버레이 대상이 아니다. hand는 투표하지
        않지만 래치(I16)·hand_path 기준으로 판정에 기여하므로 체인 통과분을
        그대로 남긴다. bbox는 detect 입력 프레임(480×480 크롭) 좌표계
        그대로 — 크롭 원점은 trace.camera_crops 스탬프가 계약한다."""
        if trace.frame_detections is None:
            trace.frame_detections = []
            if self._camera_crops is not None:
                trace.camera_crops = dict(self._camera_crops)
        entry = self._voting_params.get(f"entry_conf_{camera}", 0.0)
        trace.frame_detections.append(
            {
                "camera": camera,
                "pos": pos,
                "detections": [
                    {
                        "class_id": d.class_id,
                        "conf": round(d.confidence, 4),
                        "bbox": [round(float(v), 1) for v in d.bbox],
                        "hand": d.is_hand,
                    }
                    for d in detections
                    if d.is_hand or d.confidence >= entry
                ],
            }
        )

    @staticmethod
    def _outcome(
        session_id, req, delta, segments, judgment, trace, candidates=()
    ) -> TriggerOutcome:
        event = TriggerEvent(
            session_id,
            req.zone,
            req.ts,
            delta,
            tuple(segments),
            judgment,
            req.seq,
            vision_candidates=tuple(candidates),
            video_paths=tuple(req.video_paths.items()),
            change_timestamps=tuple(req.change_timestamps),
            freezer_return=trace.freezer_return,
            freezer_movement=trace.freezer_movement,
            loadcell_evidence=trace.loadcell_evidence,
        )
        return TriggerOutcome(event, trace)


def carried_take_retry(
    router: JudgmentRouter, ctx: JudgmentContext, judgment: JudgmentResult,
    vote_summary: Mapping | None, min_share: float,
) -> tuple[JudgmentResult, tuple[VisionCandidate, ...]] | None:
    """냉동 취출 판정이 COMPLETE가 아니면, 손에 들고 들어온 후보를 빼고 1회 재판정한다.

    공유 카메라라 다른 층에서 꺼내 손에 든 상품이 이 층 클립을 덮는다 (2026-11-26
    ses-7-1795671117 1층: 4층 핫도그 163표가 클립 시작부터 보여 실제 취출한 만두
    5·6표가 share 하한에 탈락 → 12×2 PARTIAL). 손에 든 후보는 T2 held 판정(프리롤부터
    관측되고 앞부분에서 움직인 트랙, held_shadow)이 후보 표의 절반 이상인 클래스다.
    그 후보를 뺀 최다 득표 x min_share로 share 탈락 후보를 되살려 같은 무게로 다시
    판정하고, COMPLETE일 때만 채택한다(아니면 None — 기존 판정 유지). held 판정이
    꺼져 있으면(held_shadow 없음) 동작하지 않는다. 채택한 층은 정산에서 review다."""
    if (judgment.status is JudgmentStatus.COMPLETE or ctx.delta_weight >= 0
            or ctx.profile.weight_is_discriminative or not vote_summary):
        return None
    carried = _carried_classes(ctx.vision_candidates, vote_summary)
    keep = [c for c in ctx.vision_candidates if c.class_id not in carried]
    if not carried or not keep:
        return None
    floor = max(c.vote_count for c in keep) * min_share
    revived = tuple(
        VisionCandidate(int(cid), row["weighted_conf"], row["votes"], row["ratio"])
        for cid, row in (vote_summary.get("classes") or {}).items()
        if row.get("rejected_by") == "share" and int(cid) not in carried
        and row["votes"] >= floor
    )
    retry = router.judge(replace(ctx, vision_candidates=(*keep, *revived)))
    if retry.status is not JudgmentStatus.COMPLETE or not retry.products:
        return None
    return (replace(retry, reason=f"carried_retry[{retry.reason}]",
                    strategy=f"carried_retry[{retry.strategy}]"), revived)


def _carried_classes(
    candidates: Sequence[VisionCandidate], vote_summary: Mapping | None,
) -> set[int]:
    """손에 든 후보: T2 held 표(held_shadow, 카메라 합)가 후보 표의 절반 이상인 클래스.
    held 판정이 꺼져 있으면(held_shadow 없음) 빈 집합이다."""
    held_votes: Counter[int] = Counter()
    for by_class in ((vote_summary or {}).get("held_shadow") or {}).values():
        for cid, (held, _total) in by_class.items():
            held_votes[int(cid)] += held
    return {c.class_id for c in candidates
            if c.vote_count > 0 and held_votes[c.class_id] * 2 >= c.vote_count}


_SEEN_VOTES = 3  # 영상이 그 상품을 봤다고 볼 최소 표 (정산 _COMBO_VOTE_FLOOR·혼합 분해와 같다)


def _distinct_product_fits(weight: float, product: ActiveProduct,
                           products: Sequence[ActiveProduct], tol: float) -> bool:
    """무게가 product와 확실히 다른(단위무게 차 > tol) 다른 상품 1개가 이 무게를 허용오차 안에서
    설명하는가. 무게가 같은 쌍(5·6, 10·11)은 무게로 가를 수 없으므로 근거로 쓰지 않는다."""
    return any(
        p.class_id != product.class_id and p.unit_weight > 0
        and abs(p.unit_weight - product.unit_weight) > tol
        and abs(weight - p.unit_weight) <= tol
        for p in products
    )


def tray_shared_identity_judgment(
    ctx: JudgmentContext, tray_judgments: Sequence[JudgmentResult],
    tray_deltas: Sequence[float], vote_summary: Mapping | None, *,
    count_unit_slack: float = 5.0,
) -> JudgmentResult | None:
    """냉동 멀티 트레이의 상품 트레이가 모두 같은 한 상품 C를 PARTIAL로 봐서 가드 ②가
    전부 뺐고 트레이 걸침 재판정도 안 될 때, 트레이 무게가 뒷받침하는 개수만큼 C를
    PARTIAL로 청구한다 (2026-11-26 ses-4-1795673607 3층: ch0 −405 / ch1 −490 둘 다 6
    PARTIAL → 청구 없음. 6은 99표·손에 든 흔적 없음).

    영상이 C 하나만 봤을 때만 쓴다 — 다른 후보는 모두 3표 미만이거나 투표 필터에서
    탈락했다. 다른 상품도 영상에 보였으면 다른 트레이가 그 상품일 수 있다.

    개수는 트레이마다 센다. 트레이 무게가 C n개(n≥1)의 근접 밴드(2×gate_n, 트리거
    near-gate와 같은 폭) 안이고, 무게가 C와 확실히 다른 다른 상품 1개가 그 무게를 허용오차
    안에서 설명하지 않으면 n개다 — 두 트레이에서 C를 하나씩 꺼냈는데 각각 15~30g 어긋나
    PARTIAL이 된 경우는 2개다. 무게가 비슷한 다른 상품을 모델이 못 본 트레이(8 500g 옆
    1 523g)는 세지 않는다. 센 트레이가 없으면, 한 트레이라도 C 1개 무게(허용오차 포함)만큼
    빠졌을 때만 1개다(ses-4: −405는 35g, −490은 120g 어긋남 → 1개, 남은 무게는 reason에).
    다음이면 청구하지 않는다(가드 ② 유지).
    - C가 손에 든 후보다(held 다수).
    - 센 트레이가 없고 C 1개만큼 빠진 트레이도 없다 — 어느 트레이에서도 C를 들어 올렸다고
      볼 수 없다(가드 ②가 막는 대칭 오염 모양).
    존 상태는 PARTIAL이고 정산 note를 남긴다."""
    if (ctx.profile.weight_is_discriminative or ctx.delta_weight >= 0
            or len(tray_judgments) < 2 or len(tray_deltas) != len(tray_judgments)):
        return None
    if any(j.status is not JudgmentStatus.PARTIAL or not j.products for j in tray_judgments):
        return None
    identities = {frozenset(pc.product.class_id for pc in j.products) for j in tray_judgments}
    if len(identities) != 1 or len(identity := next(iter(identities))) != 1:
        return None
    (class_id,) = identity
    if any(c.class_id != class_id and c.vote_count >= _SEEN_VOTES
           for c in ctx.vision_candidates):
        return None
    product = tray_judgments[0].products[0].product
    unit = product.unit_weight
    if unit <= 0 or class_id in _carried_classes(ctx.vision_candidates, vote_summary):
        return None
    gate, tol = ctx.profile.count_gate, ctx.profile.tolerance_grams
    count = 0
    for delta in tray_deltas:
        n = round(-delta / unit)
        if (n >= 1 and abs(-delta - n * unit) <= 2.0 * (gate + count_unit_slack * (n - 1))
                and not _distinct_product_fits(-delta, product, ctx.active_products, tol)):
            count += n
    if count == 0:
        deepest = max((-d for d in tray_deltas), default=0.0)
        if deepest + tol < unit:
            return None
        count = 1
    count = min(count, product.stock_qty) if product.stock_qty > 0 else count
    reasons = "+".join(j.reason or j.status.value for j in tray_judgments)
    return JudgmentResult(
        JudgmentStatus.PARTIAL, (ProductCount(product, count),),
        min(j.confidence for j in tray_judgments),
        reason=(f"multi_tray_shared_identity[{reasons}]"
                f":unexplained={-ctx.delta_weight - count * unit:.1f}g"),
        strategy="multi_tray_shared_identity",
    )


def tray_spanning_judgment(
    router: JudgmentRouter, ctx: JudgmentContext, tray_judgments: Sequence[JudgmentResult],
    segments: Sequence,
) -> JudgmentResult | None:
    """냉동 멀티 트레이에서 판정한 트레이가 모두 같은 한 상품을 PARTIAL로 봤고(가드 ②가
    대칭 오염으로 둘 다 빼는 모양) 그 트레이들이 같은 순간 함께 빠졌으면, 한 상품이 두
    트레이에 걸쳐 있던 것으로 보고 함께 빠진 무게로 1회 재판정한다 (2026-11-26,
    ses-1-1795668469 5층 11: ch0 −410 / ch1 −55 → 함께 빠진 −518.3g). 같은 상품 1개
    COMPLETE일 때만 채택하고, 아니면 None(기존 판정 유지)."""
    if len(tray_judgments) < 2 or not ctx.active_products:
        return None
    if any(j.status is not JudgmentStatus.PARTIAL for j in tray_judgments):
        return None
    identities = {frozenset(pc.product.class_id for pc in j.products) for j in tray_judgments}
    if len(identities) != 1 or len(identity := next(iter(identities))) != 1:
        return None
    drop = spanning_drop(segments, product_size_floor(p.unit_weight for p in ctx.active_products))
    if drop is None:
        return None
    retry = router.judge(replace(ctx, delta_weight=drop, segments=()))
    if (retry.status is not JudgmentStatus.COMPLETE
            or {pc.product.class_id for pc in retry.products} != identity
            or sum(pc.count for pc in retry.products) != 1):
        return None
    return replace(retry, reason=f"multi_tray_spanning[{retry.reason}]:drop={drop:.1f}g",
                   strategy=f"multi_tray_spanning[{retry.strategy}]")


def _freezer_masked_movement(
    profile: SensorProfile, segments: Sequence, products: Sequence[ActiveProduct],
    trace: TriggerTrace,
) -> bool:
    """D2 (2026-11-26): 냉동에서 순변화는 작아도 한 트리거 안에서 상품 크기
    (가장 가벼운 상품의 절반) 이상 빠지고 올라간 구간이 모두 있으면, 같은 층 취출과
    다른 상품 반납이 상쇄됐을 수 있으므로 영상 추론을 건너뛰지 않는다
    (ses-2-1795594482 1층: 102 취출 + 99 반납 = −16.8g, 세그먼트 −905/+385).
    트리거 판정은 무청구로 두고, 청구는 CLOSE 혼합 분해가 반납 이력과 함께
    검증할 때만 생긴다."""
    if profile.weight_is_discriminative:
        return False
    if has_masked_movement(segments, product_size_floor(p.unit_weight for p in products)):
        trace.reason_codes.append("freezer_masked_movement")
        return True
    return False
