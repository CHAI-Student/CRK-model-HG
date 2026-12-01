"""로드셀 분석 — D4: 구간화는 판단 엔진이 아니라 ingest 소속.

순서 고정 (QA Q3 ①): 반품(+delta)은 stabilization(마지막 안정 구간이
stabilization_wait 이상 지속) 완료 후에만 정산 변화량에 포함한다. 미완인
채널은 pending_returns에 보존하고, 다른 채널의 확인된 변화는 유지한다.

드리프트 대응 (QA Q3 ②): delta·segment는 절대값이 아니라 안정 plateau 간
평균 차이로만 계산 → 냉동 사이클의 느린 영점 드리프트는 plateau 평균에
흡수된다(재영점 효과). 구간 스텝 임계는 SensorProfile 소속.

계약: 물리 로드셀 채널은 평균이 아니라 합산해 존 총량으로 쓴다 (다이어그램 11).
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from crk_model.core.profiles import SensorProfile
from crk_model.core.types import ChannelWeightEvent, LoadcellSample, WeightSegment


@dataclass(frozen=True)
class _Plateau:
    start: int
    end: int
    mean: float


@dataclass(frozen=True)
class ChannelTerminalLevel:
    """채널별 trigger 시작/종료 안정값 진단 — 결제 delta의 근거를 남긴다."""

    channel: int
    start_median: float
    end_median: float
    start_span: float
    end_span: float


@dataclass(frozen=True)
class LoadcellAnalysis:
    delta_weight: float
    segments: tuple[WeightSegment, ...]
    stabilized: bool
    baseline: float
    reason: str = ""
    # 게이트(|delta| >= min_weight_change)를 넘은 채널별 이벤트. 2개 이상이면
    # pipeline이 이벤트별로 라우터를 돌려 단품 매칭으로 분해한다 (2단계).
    events: tuple[ChannelWeightEvent, ...] = ()
    terminal_levels: tuple[ChannelTerminalLevel, ...] = ()
    # 음수 순변화 안에 마지막 증가가 있어도 기존 delta/stabilized는 그대로 둔다.
    # 혼합 반납을 추가로 연결할 때만 기존 stabilization_wait 충족 여부를 사용한다.
    trailing_return_stabilized: bool = True
    # 아직 안정되지 않은 양수 채널은 delta/events에 포함하지 않는다.
    # 다음 트리거가 같은 증가를 확인해도 앞뒤에서 두 번 합산되지 않는다.
    pending_returns: tuple[ChannelWeightEvent, ...] = ()
    observed_delta_weight: float | None = None


def pending_return_analysis(
    events: Sequence[ChannelWeightEvent], pending: Sequence[ChannelWeightEvent],
    baseline: float, terminals: tuple[ChannelTerminalLevel, ...] = (),
) -> LoadcellAnalysis:
    """확인된 채널과 반납 대기 채널을 분리한다. 대기량을 청구/차감하지 않는다."""
    delta = sum(e.delta_grams for e in events)
    return LoadcellAnalysis(
        delta, tuple(sorted((s for e in events for s in e.segments), key=lambda s: s.start_ts)),
        False, baseline, "needs_return_stabilization", events=tuple(events),
        terminal_levels=terminals, trailing_return_stabilized=False,
        pending_returns=tuple(pending),
        observed_delta_weight=delta + sum(e.delta_grams for e in pending),
    )


def terminal_levels(
    samples: Sequence[LoadcellSample], window: int = 3
) -> tuple[ChannelTerminalLevel, ...]:
    """각 채널의 첫/마지막 window 프레임 median과 흔들림 폭을 계산한다."""
    if len(samples) < window * 2:
        return ()
    levels: list[ChannelTerminalLevel] = []
    for channel in range(len(samples[0].values)):
        start = sorted(sample.values[channel] for sample in samples[:window])
        end = sorted(sample.values[channel] for sample in samples[-window:])
        midpoint = window // 2
        levels.append(
            ChannelTerminalLevel(
                channel=channel,
                start_median=start[midpoint],
                end_median=end[midpoint],
                start_span=start[-1] - start[0],
                end_span=end[-1] - end[0],
            )
        )
    return tuple(levels)


class LoadcellAnalyzer:
    name = "plateau"  # MODEL__LOADCELL__ANALYZER 식별자 (bocpd 대응물과 대칭)

    def __init__(
        self,
        profile: SensorProfile,
        *,
        stable_window: int = 3,
        stability_threshold_grams: float = 2.5,
        stabilization_wait_s: float = 1.0,
    ):
        # 기본값의 시간 의미 (IO-BOARD 2.0.3 이후 샘플링 0.8s 기준):
        # - stable_window=3 → plateau 성립에 연속 2.4s 안정 필요.
        #   (구 기본 5는 0.1s 샘플링 시절 값 — 0.8s에서는 4s가 되어 과도)
        # - stability_threshold_grams=2.5 → 5g 양자화 와이어에서 bin 경계
        #   토글 1회가 섞인 창(std≈2.36)까지 안정으로 허용. 2.0이면 경계에
        #   걸린 참값이 영영 plateau를 못 만든다.
        self._profile = profile
        self._window = stable_window
        self._std_threshold = stability_threshold_grams
        self._stab_wait = stabilization_wait_s

    @property
    def stabilization_wait_s(self) -> float:
        return self._stab_wait

    def analyze(self, samples: Sequence[LoadcellSample]) -> LoadcellAnalysis:
        """존 분석 진입점 — 다채널 샘플은 채널(트레이)별로 분석해 결합한다.

        하드웨어 실측(2026-07): 존의 두 로드셀은 각자 트레이로 하중이
        분리되어 있고 채널 간 크로스토크 < 5g(1 양자화 스텝). 따라서
        상품 이벤트는 항상 단일 채널에 온전히 실리며, 합산 분석은
        조용한 트레이의 노이즈를 delta에 섞고 동시 이벤트를 뭉갠다.
        채널별로 plateau 분석을 돌리고 |delta| >= min_weight_change인
        채널만 존 delta에 기여시킨다. 반환 계약(reason 문자열 포함)은
        기존 합산 분석과 동일하다.
        """
        if not samples:
            return LoadcellAnalysis(0.0, (), False, 0.0, "insufficient_samples")
        n_ch = len(samples[0].values)
        if n_ch <= 1:
            return self._analyze_series(samples)

        # 1패스: 채널별 분석 + 분류
        settled: list[tuple[int, LoadcellAnalysis]] = []  # plateau >=2, 안정 완료
        pending: list[tuple[int, LoadcellAnalysis]] = []  # 반품 stabilization 대기
        flat_baseline = 0.0                       # 무이벤트(평탄) 트레이 baseline
        for ch in range(n_ch):
            series = [LoadcellSample(s.ts, (s.values[ch],)) for s in samples]
            a = self._analyze_series(series)
            if a.reason == "insufficient_samples":
                return a
            if a.stabilized:
                settled.append((ch, a))
                continue
            if a.reason == "needs_return_stabilization":
                pending.append((ch, a))
                continue
            totals = [s.total for s in series]
            mean = sum(totals) / len(totals)
            std = (sum((x - mean) ** 2 for x in totals) / len(totals)) ** 0.5
            if std <= self._std_threshold:
                # 전 구간 평탄(plateau 1개) = 무이벤트 트레이 — 존 확정을
                # 막지 않고 baseline에만 기여한다.
                flat_baseline += mean
                continue
            # 움직였는데 안정에 실패한 트레이 → 존 delta 확정 불가
            return LoadcellAnalysis(0.0, (), False, 0.0, a.reason)

        baseline = flat_baseline + sum(a.baseline for _, a in settled) + sum(
            a.baseline for _, a in pending
        )

        # 대기 중인 양수 채널 때문에 안정된 다른 채널까지 지우지 않는다.
        if pending:
            events = tuple(
                ChannelWeightEvent(ch, a.delta_weight, a.segments)
                for ch, a in settled
                if abs(a.delta_weight) >= self._profile.min_weight_change_grams
            )
            return pending_return_analysis(
                events, tuple(ChannelWeightEvent(ch, a.observed_delta_weight, ())
                              for ch, a in pending), baseline, terminal_levels(samples),
            )

        gated = [
            (ch, a) for ch, a in settled
            if abs(a.delta_weight) >= self._profile.min_weight_change_grams
        ]
        if gated:
            delta = sum(a.delta_weight for _, a in gated)
            segments = sorted(
                (seg for _, a in gated for seg in a.segments),
                key=lambda seg: seg.start_ts,
            )
            events = tuple(
                ChannelWeightEvent(ch, a.delta_weight, a.segments)
                for ch, a in gated
            )
            return LoadcellAnalysis(
                delta, tuple(segments), True, baseline, events=events,
                trailing_return_stabilized=all(a.trailing_return_stabilized for _, a in gated),
            )
        if settled:
            # 변화는 관측됐지만 전부 게이트 미달 — 합산 delta를 그대로 내보내
            # pipeline의 below_min_weight_change 스킵이 판단하게 한다 (구
            # 합산 분석과 동일 계약).
            return LoadcellAnalysis(
                sum(a.delta_weight for _, a in settled), (), True, baseline
            )
        # 전 채널 평탄: 변화 자체가 없음 (구 합산 분석의 flat 동작과 동일)
        return LoadcellAnalysis(
            0.0, (), False, baseline, "insufficient_stable_regions"
        )

    def _analyze_series(self, samples: Sequence[LoadcellSample]) -> LoadcellAnalysis:
        if len(samples) < self._window * 2:
            return LoadcellAnalysis(0.0, (), False, 0.0, "insufficient_samples")

        plateaus = self._stable_plateaus([s.total for s in samples])
        if len(plateaus) < 2:
            return LoadcellAnalysis(0.0, (), False, 0.0, "insufficient_stable_regions")

        baseline = plateaus[0].mean
        delta = plateaus[-1].mean - baseline

        # QA Q3 ①: 반품은 stabilization 완료 후에만 구간화 (순서 고정)
        if delta > 0:
            last = plateaus[-1]
            duration = samples[last.end].ts - samples[last.start].ts
            if duration < self._stab_wait:
                return pending_return_analysis(
                    (), (ChannelWeightEvent(0, delta, ()),), baseline, terminal_levels(samples),
                )

        segments: list[WeightSegment] = []
        for prev, cur in zip(plateaus, plateaus[1:], strict=False):
            step = cur.mean - prev.mean
            if abs(step) >= self._profile.segment_step_grams:
                segments.append(
                    WeightSegment(samples[prev.end].ts, samples[cur.start].ts, step)
                )
        trailing_return_stabilized = True
        if plateaus[-1].mean - plateaus[-2].mean >= self._profile.segment_step_grams:
            last = plateaus[-1]
            trailing_return_stabilized = (
                samples[last.end].ts - samples[last.start].ts >= self._stab_wait
            )
        return LoadcellAnalysis(
            delta, tuple(segments), True, baseline,
            trailing_return_stabilized=trailing_return_stabilized,
        )

    def _stable_plateaus(self, totals: list[float]) -> list[_Plateau]:
        n = len(totals)
        w = self._window
        stable = [False] * n
        for i in range(w - 1, n):
            window = totals[i - w + 1 : i + 1]
            mean = sum(window) / w
            std = (sum((x - mean) ** 2 for x in window) / w) ** 0.5
            if std <= self._std_threshold:
                # 윈도우 끝 인덱스만 마킹 — 전체 마킹은 계단 경계에서
                # 인접 plateau를 하나로 병합시킴 (구간 소실)
                stable[i] = True
        plateaus: list[_Plateau] = []
        start = None
        for i in range(n + 1):
            if i < n and stable[i]:
                if start is None:
                    start = i
            elif start is not None:
                seg = totals[start:i]
                plateaus.append(_Plateau(start, i - 1, sum(seg) / len(seg)))
                start = None
        return plateaus
