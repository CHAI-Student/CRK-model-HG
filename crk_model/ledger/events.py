"""이벤트 소싱 (D5): 트리거 = 불변 이벤트 축적. 확정 후 이벤트는 거부+기록 (I11 지원)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from crk_model.core.types import (
    ChannelWeightEvent,
    JudgmentResult,
    LoadcellSample,
    TakePair,
    TakeWindow,
    VisionCandidate,
    WeightSegment,
)


@dataclass(frozen=True)
class LoadcellEvidence:
    """확인된 채널과 대기 채널, 원시 관측. 겹친 트리거의 동일 변화를 검증한다.

    observed_delta_weight에는 대기량도 포함된다. 정산에는 TriggerEvent.delta_weight의
    확인된 변화만 사용한다. 원시 샘플은 채널/시각/값의 일치를 확인하는 근거다.
    """

    observed_delta_weight: float
    events: tuple[ChannelWeightEvent, ...]
    pending_returns: tuple[ChannelWeightEvent, ...]
    samples: tuple[LoadcellSample, ...]
    stabilization_wait_s: float = 1.0


@dataclass(frozen=True)
class FreezerReturnEvidence:
    """양수인 최종 delta의 반납 영상 증거. 종류 연결과 무게 안정 여부만 보존한다."""

    candidates: tuple[VisionCandidate, ...]
    stabilized: bool
    source: str  # return_direction | video


@dataclass(frozen=True)
class ChannelWeightEvidence:
    """물리 채널별 변화와 시작/종료 안정 구간. 트리거 간 연결에만 사용한다.

    delta_grams는 분석기가 채택한 변화량(비활성 채널은 0)이다. 안정 구간의
    시간과 값은 원시 샘플에서 보존하며, 상품 무게로 역산하지 않는다.
    """

    channel: int
    delta_grams: float
    start_median: float
    end_median: float
    start_span: float
    end_span: float
    start_ts: float
    start_end_ts: float
    end_start_ts: float
    end_ts: float


@dataclass(frozen=True)
class FreezerMovementEvidence:
    """최종 delta와 별도로 보존하는 냉동 영상·채널 증거.

    방향 관측만으로 행동을 확정하지 않는다. CLOSE에서 취출 이력과 최종
    순변화를 함께 검증한다. take_order는 같은 영상 안의 관측 순서이며,
    프레임 번호를 벽시계 시간으로 환산한 값이 아니다.
    """

    take_candidates: tuple[VisionCandidate, ...]
    return_candidates: tuple[VisionCandidate, ...]
    stabilized: bool
    channel_deltas: tuple[float, ...] = ()
    take_order: tuple[int, ...] = ()
    # channel_deltas와 같은 채널 순서. 시작/종료 3샘플 중앙값 차이이며,
    # 양 끝의 흔들림 폭이 프로파일 기준 이내일 때만 전체 채널을 보존한다.
    stable_channel_deltas: tuple[float, ...] = ()
    take_windows: tuple[TakeWindow, ...] = ()
    take_pairs: tuple[TakePair, ...] = ()
    channel_weights: tuple[ChannelWeightEvidence, ...] = ()
    # 같은 카메라·프레임의 거의 겹친 서로 다른 라벨. 상품 수가 아니다.
    take_overlaps: tuple[TakePair, ...] = ()


@dataclass(frozen=True)
class TriggerEvent:
    session_id: str
    zone: int
    ts: float
    delta_weight: float
    segments: tuple[WeightSegment, ...]
    judgment: JudgmentResult
    seq: int | None = None  # D2: 카메라 시퀀스 (선택 — 없어도 동작)
    status: str = "ok"  # "ok" | "error" (I1: 처리 실패는 에러로 전파)
    # 진단 강화 (issue #6): 투표 앙상블 최종 후보 전체(채택 안 된 것 포함).
    # 오판정 사후 분석의 핵심 — 어떤 후보들이 경쟁했는지 남긴다.
    vision_candidates: tuple[VisionCandidate, ...] = ()
    # 원본 YAML의 video_paths 대응 — 오판정 시 해당 AVI를 즉시 찾는 용도.
    # frozen dataclass라 dict 대신 hashable한 (camera, path) 튜플로 보관한다.
    video_paths: tuple[tuple[str, str], ...] = ()
    # 0711 교차존 오염 (docs/devdoc/design/cross_zone_penalty.md): 카메라가 보내는 에피소드 내
    # 서브이벤트(change) 벽시계 앵커 — 연장 병합된 에피소드의 t0/t2를 CLOSE
    # 2차 패스가 재구성하는 근거. IO-BOARD 단일 클럭(F7)이라 존 간 비교 가능.
    # 구버전 카메라는 빈 튜플 — segments/ts 폴백 (cross_zone.sub_event_anchors).
    change_timestamps: tuple[float, ...] = ()
    # None은 구 기록/냉장. 신규 냉동 반납은 영상 증거가 없어도 빈 후보를 명시한다.
    freezer_return: FreezerReturnEvidence | None = None
    freezer_movement: FreezerMovementEvidence | None = None
    loadcell_evidence: LoadcellEvidence | None = None


@dataclass
class EventLog:
    _events: dict[str, list[TriggerEvent]] = field(default_factory=lambda: defaultdict(list))
    _finalized: set[str] = field(default_factory=set)
    rejected: list[TriggerEvent] = field(default_factory=list)

    def append(self, event: TriggerEvent) -> bool:
        if event.session_id in self._finalized:
            # I11: 확정 후 유입 이벤트는 정산에 반영 불가 — 유실 대신 기록
            self.rejected.append(event)
            return False
        self._events[event.session_id].append(event)
        return True

    def events_for(self, session_id: str) -> tuple[TriggerEvent, ...]:
        return tuple(self._events.get(session_id, ()))

    def mark_finalized(self, session_id: str) -> None:
        self._finalized.add(session_id)

    def prune(self, keep_session_ids: set[str]) -> None:
        """무한 성장 방지 (24h+ soak): keep_session_ids 밖의 세션 이벤트·확정
        마커를 제거한다. 호출측(ModelService)이 최근 K개 세션(I11: 현재+직전
        보존)만 keep_session_ids로 넘겨야 한다 — 여기서는 순수하게 교집합만
        수행한다."""
        for sid in [s for s in self._events if s not in keep_session_ids]:
            del self._events[sid]
        self._finalized &= keep_session_ids
