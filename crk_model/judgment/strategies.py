"""판정 전략들 — 다이어그램 5의 분기 순서를 보존한 선언적 구현 (D3).

순서 원칙 (QA Q2 전문가 보정): "누적 + 특이도 우선" — 특수한 전제를 가진
전략이 앞, 일반 폴백이 뒤. freezer 1순위(센서 물리)와 segment>aggregate
(시계열 정보 보존)는 필연적 순서.

모든 성공 결과는 라우터에서 enforce_full_delta_match(I6)를 거친다.

I-V (이슈 #15 신설 불변식): weight_is_discriminative=False(freezer)에서
청구 정체성은 vision 득표 순위에서만 유도한다. 무게의 권한은 ⑴ 지목된
정체성의 개수 산정·검증, ⑵ 정체성의 반증뿐이며, 무게 적합성이 정체성을
선택하는 경로는 금지(허용된 유일한 예외: freezer_vision_first ④의
유일-적합 구제). 이에 따라 무게로 후보 중 정체성을 고르는 전략들
(segment_weight_matching / stage_count_combo / same_weight_collision_guard /
strict / same_product_count / relaxed)은 precondition에서 freezer를 배제한다.
freezer에서 정체성을 청구할 수 있는 전략: vision_only,
freezer_vision_first(밴드·근접·조합·유일적합), vision_first_identity_partial,
detected_single_item_fallback(top 고정) — 전부 "정체성은 vision, 무게는
개수/검증"을 지킨다.
"""
from __future__ import annotations

import itertools
from collections.abc import Iterable, Sequence
from dataclasses import replace

from crk_model.core.types import (
    ActiveProduct,
    JudgmentResult,
    JudgmentStatus,
    ProductCount,
    VisionCandidate,
)
from crk_model.judgment.interfaces import JudgmentContext
from crk_model.judgment.strict import Combination, StrictWeightMatcher


def enforce_full_delta_match(
    result: JudgmentResult,
    delta_weight: float,
    tolerance: float,
    *,
    count_unit_slack: float = 0.0,
) -> JudgmentResult:
    """I6: delta 전량 설명 못 하면 COMPLETE 금지 → PARTIAL 강등 (부분 설명 과금 금지).

    count_unit_slack > 0이면 허용오차가 청구 총 개수에 비례해 넓어진다
    (tolerance + slack×(n−1)) — I3 gate_n과 같은 산식 (설계 3a). DB unit_weight
    편차는 개수에 비례 누적되므로, gate_n으로 적합을 인정해 놓고 I6이 flat
    tolerance로 강등하면 두 게이트가 서로 모순된다. 호출부(라우터)가 freezer
    프로파일에서만 slack을 전달한다 — 냉장은 무게가 판별자라 flat 유지."""
    if result.status is not JudgmentStatus.COMPLETE:
        return result
    total = sum(pc.count for pc in result.products)
    tol_n = tolerance + count_unit_slack * max(0, total - 1)
    if abs(result.explained_weight - abs(delta_weight)) <= tol_n:
        return result
    return replace(
        result,
        status=JudgmentStatus.PARTIAL,
        reason=result.reason + "+full_delta_unexplained",
    )


def _product_by_class(ctx: JudgmentContext) -> dict[int, ActiveProduct]:
    # issue #6 결함 수정: class_id<=0은 hand(0) 또는 미매핑 센티널(-1) —
    # 정체성 조회 딕셔너리에 절대 들어오면 안 된다(여러 미매핑 상품이 -1로
    # 뭉쳐 하나로 충돌하는 것도 방지).
    return {
        p.class_id: p for p in ctx.active_products if p.stock_qty > 0 and p.class_id > 0
    }  # I5


def _ranked_by_votes(ctx: JudgmentContext) -> list[VisionCandidate]:
    """vision 후보 득표 순위 — 득표 내림차순, 동률은 conf 내림차순 (안정 정렬)."""
    return sorted(ctx.vision_candidates, key=lambda c: (-c.vote_count, -c.confidence))


def _fit_count(target: float, p: ActiveProduct) -> tuple[int, float]:
    """단일 정체성 개수 역산: n = round(target/unit_weight)를 [1, stock]으로 자르고(I12)
    잔차 |target − n×unit_weight|와 함께 반환. unit_weight 가드는 호출부 몫."""
    n = min(max(1, round(target / p.unit_weight)), p.stock_qty)  # I12
    return n, abs(target - n * p.unit_weight)


def _match_segments(
    matcher: StrictWeightMatcher,
    candidates: Sequence[VisionCandidate],
    deltas: Iterable[float],
    ctx: JudgmentContext,
) -> tuple[list[Combination], dict[str, ProductCount]] | None:
    """구간마다 strict 매칭 후 product_id별 개수 합산 (segment·stage 공유).
    한 구간이라도 매칭 실패면 None."""
    bests: list[Combination] = []
    merged: dict[str, ProductCount] = {}
    for delta in deltas:
        best = matcher.best(candidates, delta, ctx.active_products, ctx.profile.tolerance_grams)
        if best is None:
            return None
        bests.append(best)
        for pc in best.products:
            pid = pc.product.product_id
            prev = merged.get(pid)
            merged[pid] = ProductCount(pc.product, (prev.count if prev else 0) + pc.count)
    return bests, merged


def _merged_segment_result(
    merged: dict[str, ProductCount], scores: list[float], reason: str
) -> JudgmentResult | None:
    """구간 합산 COMPLETE (product_id 순, 구간 점수 평균). 합산 count > stock이면 무효(I12)."""
    for pc in merged.values():
        if pc.count > pc.product.stock_qty:  # I12
            return None
    return JudgmentResult(
        JudgmentStatus.COMPLETE,
        tuple(sorted(merged.values(), key=lambda pc: pc.product.product_id)),
        confidence=sum(scores) / len(scores),
        reason=reason,
    )


class VisionOnlyStrategy:
    """순위 0: 로드셀 없음/강제 vision — count=1, conf×0.7."""

    name = "vision_only"

    def precondition(self, ctx: JudgmentContext) -> bool:
        return ctx.vision_only

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        by_class = _product_by_class(ctx)
        for cand in _ranked_by_votes(ctx):
            if cand.class_id in by_class:
                p = by_class[cand.class_id]
                return JudgmentResult(
                    JudgmentStatus.COMPLETE,
                    (ProductCount(p, 1),),
                    confidence=cand.confidence * 0.7,
                    reason="vision_only",
                )
        return JudgmentResult(JudgmentStatus.NO_DETECTION, reason="no_vision_candidates")


class FreezerVisionFirstStrategy:
    """순위 1: 냉동고 — vision 정체성 우선, 무게는 개수 게이트(±15g, I3)로만.

    I-V (이슈 #15 신설 불변식): weight_is_discriminative=False에서 무게의
    권한은 ⑴ vision이 지목한 정체성의 개수 산정·검증(게이트)과 ⑵ 정체성의
    반증(잔차가 커서 "이것만으로 설명 불가")에 한정된다. 무게 적합성으로
    정체성을 **선택**하는 것은 금지 — ±15g 창은 여러 상품이 우연히 걸릴
    만큼 넓고, 실제로 득표 1위(65표, 0.86)가 3g 차이로 게이트를 놓치자
    16표 배경 후보가 "무게가 맞아서" COMPLETE 채택되는 사고가 났다
    (이슈 #15: 같은 상품 2회 연속 취출이 로드셀 20g 차이로 서로 다른 두
    상품으로 과금). 오검출 억제는 perception 계층(모션 변위 증거/share
    floor)의 책임이고, 판정층은 득표 순위를 신뢰한다 — 층별 단일 책임.

    무게 게이트는 n-스케일이다 (이슈 #16 설계,
    docs/devdoc/design/0722_issue16_arbitration_design.md):
    `gate_n(n) = count_gate + count_unit_slack×(n−1)`. DB unit_weight 편차
    (정책상 DB는 고정, 실측과 10~30g 편차)와 접촉 오염은 개수·픽 횟수에
    비례해 누적되므로 flat ±15g는 n≥4에서 정답 상품의 자기 적합을 깨뜨리고
    우연 적합(5×155≈4×185)에 확정을 넘겼다 (실사고: 베이글 5개 → 만두 4개
    오과금). n=1 동작은 기존과 동일.

    단계 (해당 없으면 다음 단계로):
    ① 밴드 내 단일: 자격 후보 전원의 적합을 수집한 뒤 결정한다 (선착 폐지 —
       득표순 첫 적합 반환은 "1위가 무게로 탈락하면 무게가 2위를 선택"하는
       I-V 위반 통로였다). 자격 = top의 single_share(기본 50%) 이상 득표
       **또는** conf ≥ conf_override(기본 0.9) & refit_share 이상 득표
       (진열 오염이 득표 순위를 왜곡해도 max-conf는 독립적 신호 — 실사고:
       conf 1.0 진짜 상품이 19표 vs 오염 63표로 자격 미달). 적합이 여럿이면
       vision 증거로 중재: 최고 conf가 최다 득표 적합보다 conf_margin(기본
       0.15) 이상 우세할 때만 conf 승(reason "…single_arbitrated"), 아니면
       득표 서열. 잔차는 중재 기준이 아니다 (무게 = 거부권 원칙).
       적합 수집 직후 **개수 오컴**을 한 번 통과한다 (_occam_filter): n=1
       적합이 있으면 그보다 잘 맞지 않는 n≥2 적합은 실격 — 무게가 역산한
       개수 가설이 vision이 본 그대로의 단품을 밀어내는 통로를 막는다
       (0730 시나리오 실패 6/7건의 서명). count_occam=False로 롤백.
       margin 비교는 conf 상한 1.0에서 포화시킨다(min(0.99, vt+margin)) —
       vt conf > 0.85면 어떤 후보도 margin 우세가 원리적으로 불가능해지는
       구조적 결함 (실기 ses-10 z1: 정답 conf 1.0이 0.855+0.15=1.005에 패배).
       단 vt conf가 conf_override(0.9) 이상이면 포화하지 않는다 — 둘 다
       천장권이면 conf 차이는 압축 노이즈, 득표 서열 유지 (8차 ses-4 실사고).
    ①⁺ 세그먼트 근거 조합 도전 (기본 off, _segment_combo_challenge): 단위무게가
       비슷한 두 상품을 1개씩 꺼낸 delta는 "A×2"와 "A1+B1"을 무게로 구분할 수
       없고, ①이 ③보다 먼저라 항상 ×N 단일이 이긴다 (2-4 실측: 메로나+월드콘
       = −150 → 월드콘×2). removal 세그먼트가 분리 취출을 증언할 때만 ③ 조합이
       ① 승자를 뒤집는다 — 동시 취출(한 세그먼트)에서는 도전 자체가 봉쇄된다.
    ② top 근접 실패 (gate_n < 잔차 ≤ near_factor×gate_n): 접촉 하중 오염이
       실측 8~18g(segment_retry_gap 주석) — "delta가 오염됐다"가 "정체성이
       틀렸다"보다 우세. top 정체성·개수를 보존한 PARTIAL 반환
       (freezer_vision_first_near_gate, conf×0.6). 단, 강등 후 confidence가
       partial_min_confidence 미만이면 후보 쇼핑 없이 NO_DETECTION으로 종료한다.
       이슈 #15의 −370g 케이스는 gate_n(2)=20 ≥ 잔차 18이라 이제 ①에서
       COMPLETE로 격상된다 (과금 동일).
    ③ 조합: **top 정체성 포함 필수**(최선 증거는 설명에 반드시 참여) +
       멤버는 combo_share(기본 30%) 이상 득표 — 배경 후보가 오염 잔차의
       filler로 끼어드는 것(이슈 #10 메로나 79×3)을 차단.
    ④ 유일-적합 구제: top이 결정적으로 반증된 경우(잔차 > near), 나머지
       정체성 중 적합이 **정확히 하나**면 채택
       (freezer_vision_first_unique_refit, conf×0.8; tolerance 초과 잔차는
       라우터 I6이 PARTIAL로 강등). 적합은 2계층 — 하드 게이트(±gate) 내
       유일 적합이면 near 밴드(gate<r≤near) 적합과 무관하게 채택하고
       (이슈 #16 2차: near 밴드는 top 오염 가정용 창이지 대안의 적합 창이
       아니다), 하드 게이트 적합이 없으면 near 밴드 유일 적합을 쓴다.
       하드 게이트 안에 둘 이상이면 무게로는 고를 수
       없다는 뜻(I-V) → 불발. 단, refit_share(기본 10%) 미만 득표 후보는
       적합 후보에서 아예 배제한다 — 이슈 #10 ses-1-1783924418에서 3표
       (top 171의 1.75%) 멜로나가 79×3=237로 유일하게 걸려 COMPLETE
       채택되던 사고: "vision이 사실상 못 본" 후보는 구제 대상도, 모호성
       판단 대상도 아니다.
    전 단계 불발 시 None → vision_first_identity_partial이 top 정체성을
    count=1 PARTIAL로 보존한다.
    """

    name = "freezer_vision_first"
    # ① 근접 동률 무게 중재 (session49: 10표/conf0.99 vs 9표/conf0.97 — 득표차
    # 1·conf차는 conf_margin 이내라 노이즈 수준인데도 종전엔 무조건 top-vote가
    # 이겼다). 득표 격차가 이 이하 + conf 격차가 conf_margin 이하일 때만 잔차
    # 우위로 승자를 넘긴다 — _SELF_FIT_MARGIN_G(cross_zone.py)와 같은 성격의
    # 사설 안전판 상수라 노브로 노출하지 않는다.
    _NEAR_TIE_VOTE_GAP = 1
    _NEAR_TIE_RESIDUAL_MARGIN_G = 10.0
    # 탐색 상한 (노브 비노출 코드 상수): ③ 종류 수 · 득표순 정체성 풀 · ③ 총 개수
    _MAX_KINDS = 4
    _IDENTITY_POOL = 6
    _MAX_TOTAL_ITEMS = 12

    def __init__(
        self,
        single_share: float = 0.5,
        combo_share: float = 0.3,
        near_factor: float = 2.0,
        refit_share: float = 0.1,
        count_unit_slack: float = 5.0,
        # 개수당 게이트 가산(g) — gate_n(n) = gate + slack×(n−1). 0 = flat 게이트
        # (구 동작). 원본 SAME_PRODUCT_COUNT_TOLERANCE_GRAMS(개당 5g) 대응.
        conf_override: float = 0.9,
        # ① 자격의 conf 문턱 — share 미달이어도 이 conf 이상(+refit_share 득표)
        # 이면 적합 시도 자격. 2.0 = 사실상 비활성 (구 동작).
        conf_margin: float = 0.15,
        # ① 복수 적합 중재에서 conf 우세로 득표 서열을 뒤집는 최소 격차.
        # 2.0 = 항상 득표 서열 (구 동작에 근사).
        refit_arb_conf_floor: float = 0.8,
        # ④ 복수 적합 중재의 절대 conf 하한: margin 우세만으로는 "덜 흐린
        # 유령"이 이긴다 — 실기 ses-1-1784791905 ch1에서 13(conf 0.69)이
        # 24(0.35)를 margin으로 꺾고 오과금됐고, 정당 케이스(ses-3-1784790444
        # ch0의 40)는 conf 0.82였다. 중재 승자는 자체로도 선명해야 한다.
        # 2.0 = 중재 비활성 (유일-적합만, 구 동작).
        count_occam: bool = True,
        # ① 개수 오컴 (0730 냉동 시나리오 배치, _occam_filter 참조): 무게가
        # 역산한 n≥2 가설은, 같은 delta를 더 작은 잔차로 설명하는 n=1 적합이
        # 있으면 적합 후보에서 실격. False = 구 동작 (롤백).
        segment_combo: bool = False,
        # ①⁺ 세그먼트 근거 조합 도전 (_segment_combo_challenge 참조): removal
        # 세그먼트가 분리 취출을 증언할 때만 ③ 조합이 ①의 ×N 확정을 뒤집는다.
        # 실측 근거가 2-4 한 건이고 세그먼트 구조가 아카이브로 미확인이라
        # **기본 off** — 레포 관행(신규 판정 기제는 기본값 = 기존 동작).
        segment_combo_min_segments: int = 2,
        # 도전 자격의 removal 세그먼트 최소 수 (ⓒ). 올리면 더 보수적. ①의
        # 이종 혼합 의심 강등(_mixed_kind_suspect)도 같은 문턱을 공유한다 —
        # "분리 취출을 증언하는 세그먼트 수"는 두 기제가 같은 개념.
        partial_min_confidence: float = 0.18,
        # ② near-gate의 무게 미검증 PARTIAL 청구 하한. 9.2/9.4와 같은
        # MODEL__JUDGMENT__PARTIAL_MIN_CONFIDENCE를 공유한다. 하한 미달은
        # 다른 후보/후단 전략으로 폴스루하지 않고 NO_DETECTION (후보 쇼핑 금지).
        mixed_kind_demotion: bool = False,
        # ①의 단일 종 ×N(count>=2) 확정이, 실제로는 무게가 우연히 완전
        # 설명하는 이종 혼합 취출을 덮어쓰는 경우의 안전망(session40 실기:
        # 데리야끼가 득표 붕괴로 밀려나고 쿠키앤크림×5가 잔차 4g로 확정). 무게로는
        # 혼합 여부를 구분할 수 없으므로(단위무게 유사) 정체성·개수는 그대로 두고
        # 과신만 낮춘다(COMPLETE→PARTIAL). segment_combo와 별개의 스위치다
        # — segment_combo는 "조합 실패 시 단일을 그대로 유지"가 기존 회귀
        # 계약(테스트)이라 같은 스위치를 공유하면 깨진다. 임계값은 새 숫자를
        # 따로 두지 않고 segment_combo_min_segments와 "표 1개 이상"을 재사용한다.
        # 기본 off (레포 관행 — 신규 판정 기제는 기본값 = 기존 동작).
    ):
        self._single_share = single_share
        self._combo_share = combo_share
        self._near_factor = near_factor
        self._refit_share = refit_share
        self._unit_slack = count_unit_slack
        self._conf_override = conf_override
        self._conf_margin = conf_margin
        self._refit_arb_floor = refit_arb_conf_floor
        self._count_occam = count_occam
        self._segment_combo = segment_combo
        self._segment_combo_min_segments = segment_combo_min_segments
        self._mixed_kind_demotion = mixed_kind_demotion
        self._partial_min_conf = partial_min_confidence

    @property
    def near_factor(self) -> float:
        """판정과 CLOSE 복구·반납이 공유하는 근접 수량 게이트 배수."""
        return self._near_factor

    def _mixed_kind_suspect(
        self,
        ctx: JudgmentContext,
        identities: list[tuple[ActiveProduct, VisionCandidate]],
        winner_product: ActiveProduct,
        count: int,
    ) -> bool:
        """session40 안전망 — 단일 종 ×N(count>=2) 확정이 실제로는 무게로
        구분 불가능한 이종 혼합 취출을 덮어쓴 것일 수 있는지 관측만 한다
        (판정을 뒤집지 않음, COMPLETE→PARTIAL 강등의 트리거일 뿐). 신규 노브
        없이 기존 개념 재사용: removal 세그먼트 수는 ①⁺ 조합 도전과 같은
        segment_combo_min_segments 문턱을 쓰고(분리 취출 증언), 경쟁 종은
        "실제로 한 표라도 받았는가"만 본다(완전 미탐지는 구제 대상이 아니라
        판단 재료도 아니다 — 임의 최소 득표수를 새로 정하지 않는다)."""
        if count < 2 or self._split_removals(ctx) is None:
            return False
        return any(
            p.class_id != winner_product.class_id and cand.vote_count > 0
            for p, cand in identities
        )

    def _split_removals(self, ctx: JudgmentContext) -> int | None:
        """removal 세그먼트 수(분리 취출 증언), segment_combo_min_segments 미달이면
        None — ①⁺ 도전 ⓒ와 _mixed_kind_suspect가 공유하는 문턱."""
        removals = sum(1 for s in ctx.segments if s.delta_grams < 0)
        return None if removals < self._segment_combo_min_segments else removals

    @staticmethod
    def _occam_filter(
        fits: list[tuple[ActiveProduct, VisionCandidate, int, float]],
    ) -> list[tuple[ActiveProduct, VisionCandidate, int, float]]:
        """① 개수 오컴 — "무게가 지어낸 n≥2 가설"의 실격 (0730 시나리오 실측).

        `_fit_count()`는 개수를 무게에서 역산하고(n = round(target/unit_weight)),
        게이트는 gate_n(n) = gate + slack×(n−1)로 n에 비례해 넓어진다. 그래서
        저중량 상품은 n을 키워 거의 모든 중량대를 덮는 "만능 filler"가 된다 —
        라라스윗 70g은 n=2에서 [120,160], n=3에서 [185,235]. 그런데 ①의 중재는
        득표·conf만 보므로 **잔차 0짜리 n=1 정답이 잔차 15~24짜리 저중량 ×N에게
        득표만으로 진다**. 0730 냉동 시나리오 실패 7건 중 6건이 이 서명이었다:

          2-8  잭슨빌 155×1 (잔차 0)    → 라라스윗 70×2 (잔차 15, gate_n(2)=20)
          5-3  청양만두 225×1 (잔차 8.8) → 라라스윗 70×3 (잔차 23.8, gate_n(3)=25)
          6-1  잭슨빌 155×1 (잔차 0)    → 요맘때 95×2  (잔차 5)

        규칙: n=1 적합이 존재하면, 그 최소 잔차보다 **엄격히 더 잘 맞지 않는**
        n≥2 적합을 후보에서 제외한다. n=1 적합이 없으면(진짜 다량 취출) 무발동.

        I-V 정합 (이슈 #15): 이것은 정체성 **선택**이 아니라 개수 가설의 자격
        심사다 — "지목된 정체성의 개수 산정·검증"은 I-V가 무게에 명시적으로
        부여한 권한(⑴)이다. #15 사고는 1위가 게이트를 **넘지 못해** 탈락한 뒤
        배경 후보가 채택된 것인데, 여기서는 경쟁자가 전부 이미 게이트 안이고
        뒤집히는 방향이 항상 "무게를 더 잘 설명 + 개수가 더 적음"이라 반대다.
        살아남은 후보들의 최종 선택은 종전 그대로 vision 증거가 한다.

        ④ 유일-적합 구제에는 적용하지 않는다 — 거기서 후보를 줄이면 "정확히
        하나" 성립이 늘어 **채택이 증가**하는 방향이라 실패 방향이 뒤집힌다.
        """
        best_single = min((r for _, _, n, r in fits if n == 1), default=None)
        if best_single is None:
            return fits
        return [f for f in fits if f[2] == 1 or f[3] < best_single]

    def _arb_threshold(self, rival_conf: float) -> float:
        """중재 승리에 필요한 bc conf — 상한 포화 (docstring ①).

        margin ≥ 1.0은 비활성 센티널(env 롤백 계약 "2.0=비활성")이라 포화를
        적용하지 않는다 — 포화하면 conf ≥ 0.99 후보가 비활성 설정에서도
        중재를 발동해 버린다.

        rival 자신이 결정적 conf(conf_override) 이상이면 포화를 적용하지
        않는다 — 둘 다 천장 압축 구간이면 conf 차이는 정보가 없고, 득표가
        판별자다 (8차 ses-4: vt 0.96/126표의 정답 24를 bc 1.0/66표의 반납
        상품 27이 포화 중재로 뒤집은 실사고. 포화가 이득이었던 7차 ses-10은
        vt 0.855로 이 문턱 아래라 유지된다)."""
        raw = rival_conf + self._conf_margin
        if self._conf_margin >= 1.0 or rival_conf >= self._conf_override:
            return raw
        return min(0.99, raw)

    def precondition(self, ctx: JudgmentContext) -> bool:
        return (
            not ctx.profile.weight_is_discriminative
            and bool(ctx.vision_candidates)
            and ctx.delta_weight < 0
        )

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        target = abs(ctx.delta_weight)
        gate = ctx.profile.count_gate
        by_class = _product_by_class(ctx)
        identities = [
            (by_class[c.class_id], c)
            for c in _ranked_by_votes(ctx)
            if c.class_id in by_class and by_class[c.class_id].unit_weight > 0
        ][: self._IDENTITY_POOL]
        if not identities:
            return None
        top_p, top_c = identities[0]

        def gate_n(n: int) -> float:
            # n-스케일 게이트 (설계 3a): DB 편차·접촉 오염은 개수에 비례 누적
            return gate + self._unit_slack * (n - 1)

        # ① 밴드 내 단일 (I3 게이트, 설계 3b/3c) — 자격 후보 전원의 적합을
        # 수집한 뒤 vision 증거로 결정. 선착 반환 금지 (docstring ①).
        def eligible(cand: VisionCandidate) -> bool:
            if cand.vote_count >= self._single_share * top_c.vote_count:
                return True
            return (
                cand.confidence >= self._conf_override
                and cand.vote_count >= self._refit_share * top_c.vote_count
            )

        fits: list[tuple[ActiveProduct, VisionCandidate, int, float]] = []
        for p, cand in identities:
            if not eligible(cand):
                continue
            count, residual = _fit_count(target, p)
            if residual <= gate_n(count):
                fits.append((p, cand, count, residual))
        if self._count_occam:
            fits = self._occam_filter(fits)
        winner: tuple[ActiveProduct, VisionCandidate, int, float] | None = None
        arbitrated = False
        near_tie = False
        if len(fits) == 1:
            winner = fits[0]
        elif len(fits) >= 2:
            ranked_fits = sorted(
                fits, key=lambda f: (-f[1].vote_count, -f[1].confidence)
            )
            lead, runner = ranked_fits[0], ranked_fits[1]
            vote_gap = lead[1].vote_count - runner[1].vote_count
            conf_gap = lead[1].confidence - runner[1].confidence
            if (
                vote_gap <= self._NEAR_TIE_VOTE_GAP
                and conf_gap <= self._conf_margin
                and runner[3] + self._NEAR_TIE_RESIDUAL_MARGIN_G <= lead[3]
            ):
                # 득표·conf가 통계적으로 구분 안 되는 근접 동률일 때만 잔차가
                # 더 좋은 쪽으로 (session49) — 일반 서열 다툼은 아래 vt/bc가
                # 그대로 처리한다.
                winner, near_tie = runner, True
            else:
                vt = max(fits, key=lambda f: (f[1].vote_count, f[1].confidence))
                bc = max(fits, key=lambda f: (f[1].confidence, f[1].vote_count))
                if bc is vt:
                    winner = vt  # 득표·conf 증거 일치
                elif bc[1].confidence >= self._arb_threshold(vt[1].confidence):
                    # 상한 포화 (docstring ①): vt conf가 0.85를 넘으면 +margin이
                    # 1.0을 초과해 중재가 원리적으로 봉쇄된다 — conf 척도는
                    # 천장에서 압축되므로 0.99 이상은 결정적 우세로 취급.
                    winner, arbitrated = bc, True  # conf 결정적 우세 (설계 3b)
                elif vt[1] is top_c:
                    winner = vt  # 전역 득표 1위가 적합 — 종전 서열 존중
                # else: 전역 top 미적합 + conf 격차 부족 → 모호, ② near로 폴스루
        if winner is not None:
            # ①⁺ 세그먼트 근거 조합 도전 (_segment_combo_challenge, 기본 off):
            # "A×2"와 "A1+B1"은 무게로 구분 불가 — 분리 취출의 물증(removal
            # 세그먼트)이 있을 때만 조합이 ①을 뒤집을 수 있다.
            challenge = self._segment_combo_challenge(
                ctx, identities, top_c, winner, target, gate
            )
            if challenge is not None:
                return self._combo_result(
                    *challenge, "freezer_vision_first_segment_combo"
                )
            p, cand, count, _ = winner
            if self._mixed_kind_demotion and self._mixed_kind_suspect(
                ctx, identities, p, count
            ):
                # 무게로는 "쿠키앤크림×5"와 "쿠키앤크림×4+데리야끼×1"을 구분할
                # 수 없다(단위무게가 비슷) — 정체성/개수는 그대로 두고 과신만
                # 낮춘다(session40). 실제 구제는 perception 득표 복원이 정답.
                return JudgmentResult(
                    JudgmentStatus.PARTIAL,
                    (ProductCount(p, count),),
                    confidence=cand.confidence * 0.5,
                    reason="freezer_vision_first_single_mixed_kind_suspected",
                )
            return JudgmentResult(
                JudgmentStatus.COMPLETE,
                (ProductCount(p, count),),
                confidence=cand.confidence,
                reason=(
                    "freezer_vision_first_single_near_tie_weight"
                    if near_tie
                    else "freezer_vision_first_single_arbitrated"
                    if arbitrated
                    else "freezer_vision_first_single"
                ),
            )

        # ② top 근접 실패 → 정체성 교체 대신 오염 가정, 개수 보존 PARTIAL
        n_top, r_top = _fit_count(target, top_p)
        if r_top <= self._near_factor * gate_n(n_top):
            confidence = top_c.confidence * 0.6
            if confidence < self._partial_min_conf:
                # 저증거 top을 버린 뒤 다른 후보를 고르면 conf 하한이 정체성을
                # 선택하는 후보 쇼핑이 된다. 후단 9.2/9.3 우회도 막기 위해
                # 명시적 NO_DETECTION으로 이 이벤트의 판정을 종료한다.
                return JudgmentResult(
                    JudgmentStatus.NO_DETECTION,
                    confidence=confidence,
                    reason="freezer_vision_first_near_gate_low_conf",
                )
            return JudgmentResult(
                JudgmentStatus.PARTIAL,
                (ProductCount(top_p, n_top),),
                confidence=confidence,
                reason="freezer_vision_first_near_gate",
            )

        # ③ k정체성 조합 (top 포함 필수, 멤버 combo_share 이상, I3 필수)
        combo = self._best_combo(identities, top_c, target, gate)
        if combo is not None:
            subset, alloc, _ = combo
            return self._combo_result(subset, alloc, "freezer_vision_first_combo")

        # ④ 유일-적합 구제 — top 결정적 반증 시, 나머지 중 near 내 적합이
        # 정확히 하나일 때만 (둘 이상이면 무게로는 못 고른다, I-V).
        # refit_share 미만 득표는 적합/모호성 판단에서 제외 (docstring ④).
        # 적합은 2계층으로 나눈다 (이슈 #16 재현 2차): 하드 게이트(±gate) 적합이
        # 유일하면 near 밴드(gate<r≤near) 적합은 모호성 근거가 아니다 — near
        # 밴드는 top의 접촉 오염 가정(②)을 위한 창이지 대안 정체성의 적합
        # 창이 아니다. 실사고: −135g 이벤트에서 135g 상품(잔차 0)이 115g
        # 상품(잔차 20, near 밴드)과 "적합 2개=모호"로 묶여 불발 → 미과금.
        # 하드 게이트 안에 2개 이상이면 여전히 모호 (I-V: ±15g 창은 우연이
        # 겹칠 만큼 넓다 — 그 원칙은 유지).
        fits_gate: list[tuple[ActiveProduct, VisionCandidate, int]] = []
        fits_near: list[tuple[ActiveProduct, VisionCandidate, int]] = []
        for p, cand in identities[1:]:
            if cand.vote_count < self._refit_share * top_c.vote_count:
                continue
            count, residual = _fit_count(target, p)
            if residual <= gate_n(count):
                fits_gate.append((p, cand, count))
            elif residual <= self._near_factor * gate_n(count):
                fits_near.append((p, cand, count))
        chosen: tuple[ActiveProduct, VisionCandidate, int] | None = None
        refit_arbitrated = False
        if len(fits_gate) == 1:
            chosen = fits_gate[0]
        elif len(fits_gate) >= 2:
            # 하드 게이트 복수 적합 — conf 결정 우세 시에만 중재 (실기
            # ses-3-1784790444 ch0: 정답 40(5표/conf0.82, 잔차 2.3)의 유일
            # 적합을 35×2(4표/conf0.35, 잔차 −6.7)가 "적합 2개=모호"로 막아
            # 오염 top의 identity partial이 과금됐다). I-V 유지: 무게는 이미
            # 거부권을 행사했고(전원 게이트 통과) 선택은 vision 증거인데,
            # refit 풀은 구조상 전부 저득표라 득표 차(1~2표)는 증거 자격이
            # 없다 — 최고 conf 적합이 **다른 모든 적합**보다 conf_margin 이상
            # 우세할 때만 채택하고, 아니면 종전대로 모호·불발 (실기 ses-6
            # ch0: 30(0.80) vs 44(0.87)는 격차 0.07 < margin → 계속 불발이
            # 옳고, 기존 모호성 픽스처(conf 동률)도 계속 불발).
            bc = max(fits_gate, key=lambda f: (f[1].confidence, f[1].vote_count))
            if bc[1].confidence >= self._refit_arb_floor and all(
                # ① 과 동일한 상한 포화 (_arb_threshold) — 경쟁 적합 conf >
                # 0.85면 +margin이 1.0을 초과해 중재 봉쇄되는 같은 구조적 결함.
                f is bc or bc[1].confidence >= self._arb_threshold(f[1].confidence)
                for f in fits_gate
            ):
                # 절대 하한: margin 우세만으로는 "덜 흐린 유령"이 이긴다
                # (실기 ses-1 ch1: 0.69가 0.35를 꺾고 오과금 — 승자는 자체로
                # 선명(≥0.8)해야 한다. 정당 케이스 ses-3 ch0은 0.82).
                chosen, refit_arbitrated = bc, True
        elif not fits_gate and len(fits_near) == 1:
            chosen = fits_near[0]
        if chosen is not None:
            p, cand, count = chosen
            return JudgmentResult(
                JudgmentStatus.COMPLETE,
                (ProductCount(p, count),),
                confidence=cand.confidence * 0.8,
                reason=(
                    "freezer_vision_first_refit_arbitrated"
                    if refit_arbitrated
                    else "freezer_vision_first_unique_refit"
                ),
            )
        return None

    def _best_combo(
        self,
        identities: list[tuple[ActiveProduct, VisionCandidate]],
        top_c: VisionCandidate,
        target: float,
        gate: float,
    ) -> tuple[tuple, tuple, float] | None:
        """③ 조합 탐색 (③과 ①⁺ 도전이 공유하는 단일 소스).

        top 정체성 포함 필수 + 멤버 combo_share 이상 + flat 게이트. 종류 수 k를
        2부터 올리며 **처음 성립하는 k**에서 멈춘다(종류 최소). 같은 k 안에서는
        잔차 → 득표합 순으로 최선을 고른다.

        반환: (subset, alloc, residual) 또는 None.
        """
        rest = [
            (p, c)
            for p, c in identities[1:]
            if c.vote_count >= self._combo_share * top_c.vote_count
        ]
        for k in range(2, min(self._MAX_KINDS, len(rest) + 1) + 1):
            best: tuple[tuple[float, int], tuple, tuple] | None = None
            for tail in itertools.combinations(rest, k - 1):
                subset = (identities[0],) + tail
                for alloc in self._allocations([p for p, _ in subset], target, gate):
                    weight = sum(c * p.unit_weight for (p, _), c in zip(subset, alloc, strict=True))
                    key = (
                        abs(target - weight),
                        -sum(cand.vote_count for _, cand in subset),
                    )
                    if best is None or key < best[0]:
                        best = (key, subset, alloc)
            if best is not None:
                (residual, _), subset, alloc = best
                return subset, alloc, residual
        return None

    @staticmethod
    def _combo_result(subset: tuple, alloc: tuple, reason: str) -> JudgmentResult:
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            tuple(ProductCount(p, c) for (p, _), c in zip(subset, alloc, strict=True)),
            confidence=sum(cand.confidence for _, cand in subset) / len(subset),
            reason=reason,
        )

    def _segment_combo_challenge(
        self,
        ctx: JudgmentContext,
        identities: list[tuple[ActiveProduct, VisionCandidate]],
        top_c: VisionCandidate,
        winner: tuple[ActiveProduct, VisionCandidate, int, float],
        target: float,
        gate: float,
    ) -> tuple[tuple, tuple] | None:
        """①⁺ 세그먼트 근거 조합 도전 (0730 시나리오 2-4). 기본 off.

        문제: 단위무게가 비슷한 두 상품 A·B를 1개씩 꺼낸 delta는 "A×2" "B×2"
        "A1+B1"을 **무게로는 구분할 수 없다**. ①이 ③보다 먼저이므로 항상 ×N
        단일이 이긴다 (실측 2-4: 메로나 80 + 월드콘 70 = −150 → 월드콘 70×2
        = 140, 잔차 10 ≤ gate_n(2)=20으로 ①이 확정. 정답 조합은 잔차 0인데
        도달조차 못 한다). 개수 오컴(_occam_filter)은 여기서 무발동이다 —
        경쟁 적합이 전부 n=2라 n=1 기준점이 없다.

        해결의 열쇠는 vision도 잔차도 아니라 **로드셀 세그먼트**다: 순차 취출은
        분리된 removal 세그먼트를 남기고(냉동 segment_step=20g이라 70~80g 취출은
        확실히 분리된다), 동시 취출은 한 세그먼트로 뭉친다. "몇 번의 분리된
        취출이 있었나"는 I-V가 무게에 부여한 권한(⑴ 개수 산정) 안이다.

        도전 자격 (전부 충족해야 하고, 하나라도 어긋나면 ① 유지 = fail-safe):
          ⓐ ① 승자의 개수 ≥ 2 — 단품 확정은 절대 건드리지 않는다.
          ⓑ ① 승자의 잔차 > 0 — 완벽 설명은 도전 대상이 아니다.
          ⓒ removal 세그먼트 ≥ min_segments(기본 2) — 분리 취출의 물증.
          ⓓ 조합이 ③과 **동일한 자격 규칙**으로 성립 (top 포함, combo_share,
             flat 게이트) 하고 종류 ≥ 2.
          ⓔ 조합 잔차 < ① 잔차 (엄격히 더 잘 설명).
          ⓕ 조합 총 개수 ≤ ① 개수 — 오컴 유지. "1종 2개"를 "2종 3개"로 부풀리는
             도전 금지.
          ⓖ 조합 총 개수 ≤ removal 세그먼트 수 — 조합이 주장하는 물건 수만큼
             분리된 취출이 실제로 관측됐어야 한다.

        ⓒ가 핵심 방어선이다: 동시 다량 취출(3-2 널담 2개 동시, 1세그먼트)은
        조합 잔차가 더 작아도(널담1+잭슨빌1 = 307.5, 잔차 2.5 < ①의 5) 도전
        자체가 봉쇄된다 — 세그먼트가 "한 번의 취출"이라고 말하고 있기 때문.
        """
        if not self._segment_combo:
            return None
        _, _, count, residual = winner
        if count < 2 or residual <= 0:  # ⓐⓑ
            return None
        removals = self._split_removals(ctx)
        if removals is None:  # ⓒ
            return None
        combo = self._best_combo(identities, top_c, target, gate)  # ⓓ
        if combo is None:
            return None
        subset, alloc, combo_residual = combo
        if len(subset) < 2 or combo_residual >= residual:  # ⓓⓔ
            return None
        if sum(alloc) > count or sum(alloc) > removals:  # ⓕⓖ
            return None
        return subset, alloc

    def _allocations(self, products: list[ActiveProduct], target: float, gate: float):
        """각 종류 최소 1개(부분집합 크기가 곧 종류 수)로 target±gate를 설명하는
        개수 배분을 백트래킹으로 열거. I12(stock)·총 개수 상한·무게 초과 가지치기.

        의도적으로 flat 게이트 유지 (설계 3a의 예외): 조합은 우연 적합 공간이
        조합적으로 커지고 실사고(#10 메로나 filler)가 조합형이었다 — n-스케일
        확대는 ①(동일 정체성 n개)과 ④(유일-적합)에만 적용한다."""

        def rec(i: int, counts: list[int], weight: float, items: int):
            if i == len(products):
                if abs(target - weight) <= gate:  # I3
                    yield tuple(counts)
                return
            p = products[i]
            for c in range(1, p.stock_qty + 1):  # I12
                w = weight + c * p.unit_weight
                if w > target + gate or items + c > self._MAX_TOTAL_ITEMS:
                    break
                counts.append(c)
                yield from rec(i + 1, counts, w, items + c)
                counts.pop()

        yield from rec(0, [], 0.0, 0)


class AugmentStageWeightGateStage:
    """순위 2 (Stage — 결정자 아님): 세그먼트별 목표 무게를 힌트로 주입 (D3 구분 예시)."""

    name = "augment_stage_weight_gate"

    def apply(self, ctx: JudgmentContext) -> JudgmentContext:
        removal = [s.delta_grams for s in ctx.segments if s.delta_grams < 0]
        if not removal:
            return ctx
        hints = dict(ctx.stage_hints)
        hints["segment_targets"] = tuple(abs(d) for d in removal)
        return replace(ctx, stage_hints=hints)


class SegmentWeightMatchingStrategy:
    """순위 3: 분리 가능한 로드셀 제거 구간을 개별 매칭 (QA Q3 — 시계열 정보 보존).

    합계 348g은 조합이 모호해도, 구간(-170 → -178)은 각각 유일해진다.
    """

    name = "segment_weight_matching"

    def __init__(self, matcher: StrictWeightMatcher | None = None):
        self._matcher = matcher or StrictWeightMatcher()

    def precondition(self, ctx: JudgmentContext) -> bool:
        # I-V (이슈 #15): 구간별 무게로 후보 중 정체성을 고르는 전략 —
        # freezer에서는 무게가 정체성 판별자 자격이 없으므로 배제.
        # freezer 다품종은 freezer_vision_first 조합(top 포함)이 담당.
        if not ctx.profile.weight_is_discriminative:
            return False
        removal = [s for s in ctx.segments if s.delta_grams < 0]
        return len(removal) >= 2 and bool(ctx.vision_candidates)

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        removal = [s for s in ctx.segments if s.delta_grams < 0]
        matched = _match_segments(
            self._matcher, ctx.vision_candidates, (s.delta_grams for s in removal), ctx
        )
        if matched is None:
            return None  # 한 구간이라도 실패 → aggregate 경로로 폴백
        best_by_segment, merged = matched
        scores = [best.match_score for best in best_by_segment]
        repeated = self._strong_repeated_candidate(ctx, removal, best_by_segment)
        if repeated is not None:
            candidate, product = repeated
            merged = {product.product_id: ProductCount(product, len(removal))}
            scores = [candidate.confidence] * len(removal)
        return _merged_segment_result(
            merged,
            scores,
            "segment_weight_matching+strong_repeated_candidate"
            if repeated is not None else "segment_weight_matching",
        )

    @staticmethod
    def _strong_repeated_candidate(ctx, removal, best_by_segment):
        if len(removal) < 2:
            return None
        if any(len(best.products) != 1 or best.products[0].count < 2 for best in best_by_segment):
            return None
        selected_class = best_by_segment[0].products[0].product.class_id
        if any(best.products[0].product.class_id != selected_class for best in best_by_segment):
            return None
        selected = next((c for c in ctx.vision_candidates if c.class_id == selected_class), None)
        if selected is None:
            return None
        products = {p.class_id: p for p in ctx.active_products if p.stock_qty > 0}
        alternatives = []
        for candidate in ctx.vision_candidates:
            product = products.get(candidate.class_id)
            if (
                product is None
                or candidate.class_id == selected_class
                or candidate.confidence <= selected.confidence
                or candidate.vote_count < selected.vote_count * 3
            ):
                continue
            if any(
                abs(abs(segment.delta_grams) - product.unit_weight)
                > ctx.profile.tolerance_grams * 2
                for segment in removal
            ):
                continue
            alternatives.append((candidate, product))
        if not alternatives:
            return None
        return max(alternatives, key=lambda item: (item[0].vote_count, item[0].confidence))


class StageCountCombinationStrategy:
    """stage(세그먼트) 단위 개수 조합 매칭 (원본 `_try_stage_count_combination_match`).

    AugmentStageWeightGateStage가 넣는 stage_hints["segment_targets"]
    (세그먼트별 |delta| 목표 무게 목록)를 소비하는 유일한 전략 — 넣기만 하고
    아무도 안 쓰던 힌트를 실제로 사용한다.

    원본 핵심 차별점: 병합 후보 풀로 strict를 돌리되 **total_count>=2인 조합만
    채택**한다 (단일 매치는 strict/relaxed가 이미 담당 — 이 전략은 "여러 개
    반복 구매"를 stage 증거로 구제하는 자리, freezer repeat-count 실패 계열
    커밋 07518f7/d86e879/b923e16).

    다이어그램 5 기준 두 자리 (docstring 근거) — 라우터에 두 인스턴스로 배치해
    `require_no_vision`로 각 인스턴스의 유효 구간을 분리, 원본 순서를 보존한다:
    - `require_no_vision=True` → 후보 없음 체인의 첫 단계
      (다이어그램 5 순위 4의 SC1, NoCandidateFallback 앞).
    - `require_no_vision=False`(기본) → strict 실패 후 폴백
      (다이어그램 5 원본 4780행 stage_strict_result 호출 지점, strict 뒤).
    두 인스턴스는 상태 없이 같은 클래스를 공유하며 name도 동일 — 텔레메트리는
    "stage_count_combo" 히트 총합으로 집계된다(어느 자리에서 맞았는지는
    miss_log 부재로 유추 가능).
    """

    name = "stage_count_combo"

    def __init__(
        self, matcher: StrictWeightMatcher | None = None, require_no_vision: bool = False
    ):
        self._matcher = matcher or StrictWeightMatcher()
        self._require_no_vision = require_no_vision

    def precondition(self, ctx: JudgmentContext) -> bool:
        # I-V (이슈 #15): stage 무게로 정체성을 고르는 전략 — freezer 배제.
        # 특히 require_no_vision=True 인스턴스는 전 재고 센티널 후보로 순수
        # 무게 식별을 하므로(178g 사건과 동형) freezer에서 치명적이었다.
        if not ctx.profile.weight_is_discriminative:
            return False
        if self._require_no_vision and ctx.vision_candidates:
            return False
        targets = ctx.stage_hints.get("segment_targets")
        return bool(targets) and len(targets) >= 2

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        targets = ctx.stage_hints["segment_targets"]
        pool = [p for p in ctx.active_products if p.stock_qty > 0]
        candidates = ctx.vision_candidates or tuple(
            VisionCandidate(p.class_id, 0.0, 0, 0.0) for p in pool
        )
        matched = _match_segments(
            self._matcher, candidates, (-abs(target) for target in targets), ctx
        )
        if matched is None:
            return None
        bests, merged = matched
        total_count = sum(pc.count for pc in merged.values())
        if total_count < 2:  # 원본: 단일 매치는 이 전략의 몫이 아님
            return None
        return _merged_segment_result(
            merged, [best.match_score for best in bests], "stage_count_combo"
        )


class NoCandidateFallbackStrategy:
    """순위 4 (후보 없음 체인): weight_only → forced_final. I6이 과잉 과금을 차단.

    결함 수정 (원본 `_is_vision_first_identity_policy()` 분기 이식): freezer
    (profile.weight_is_discriminative=False)는 로드셀 오차가 5~15g라 무게가
    정체성 판별자 자격이 없다 (QA Q1, 178g 사건). vision 후보가 아예 없는데
    weight_only로 "식별"해 버리면 178g 사건과 동일한 오청구 위험이 재발한다.
    → freezer는 여기서 품목 식별을 포기하고 loadcell_identity_suppressed로
    NO_DETECTION 반환 (원본 `_create_loadcell_identity_suppressed_result`).
    냉장고(weight_is_discriminative=True)는 기존 weight_only 그대로 유지.

    issue #6 결함 수정 (오청구 재발 방지): weight_only는 더 이상 다품목 조합
    탐색(StrictWeightMatcher.best, 최대 6개/3종)을 쓰지 않는다 — vision 증거가
    전혀 없는 상태에서 다품목 조합이 우연히 무게 합을 맞추는 것은 사실상 우연의
    일치이고, 이것이 issue #6 실제 오청구(2품목 우연 일치, confidence 0.3, 둘 다
    오판)의 원인이었다. 원본 `judge_by_weight_only`/`_try_loadcell_nearest_single`
    (engine/decision_engine.py)처럼 단일 품목 최근접 매칭만 시도하고, 서로 다른
    품목이 섞인 조합은 여전히 금지한다 — 과청구가 미청구보다 나쁘다는 fail-closed
    방향(I13/D9)을 여기도 적용한다.

    후속 수정 (동일 상품 다수 개수 지원): "단일 품목"을 count=1로 고정하면
    동일 상품 n개 제거(delta = n × unit_weight)가 no_detection으로 빠지는
    과잉 제약이었다. 각 상품 p에 대해 n ∈ 1..min(stock, max_items)에서
    |target − n×unit_weight| ≤ tolerance인 (p, n) 쌍을 전수 수집해, 정확히
    1쌍이면 채택하고 2쌍 이상(서로 다른 product_id가 걸리는 경우)이면 여전히
    weight_only_ambiguous로 거부한다. 다품목 조합(서로 다른 상품 섞기)은
    계속 금지 — 이번 확장은 "동일 상품 n개"만 구제한다.
    """

    name = "no_candidate_fallback"

    def __init__(self, matcher: StrictWeightMatcher | None = None):
        self._matcher = matcher or StrictWeightMatcher()

    def precondition(self, ctx: JudgmentContext) -> bool:
        return not ctx.vision_candidates and not ctx.vision_only

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        if not ctx.profile.weight_is_discriminative:
            return JudgmentResult(
                JudgmentStatus.NO_DETECTION, reason="loadcell_identity_suppressed"
            )
        # weight_only: vision 필터 없이 전 재고 대상. 각 상품 p에 대해
        # n=1..min(stock, matcher.max_items)를 전수 탐색해 (p, n) 쌍을 모은다
        # (동일 상품 n개 제거 지원). 서로 다른 상품을 섞는 조합은 여전히 금지
        # (same_product_count/segment/strict 등 vision-backed 전략의 몫).
        target = abs(ctx.delta_weight)
        tol = ctx.profile.tolerance_grams
        pool = [p for p in ctx.active_products if p.stock_qty > 0 and p.unit_weight > 0]
        max_n = self._matcher.max_items
        matches: list[tuple[float, ActiveProduct, int]] = []
        for p in pool:
            upper = min(p.stock_qty, max_n)  # I12
            for n in range(1, upper + 1):
                err = abs(target - n * p.unit_weight)
                if err <= tol:
                    matches.append((err, p, n))
        if not matches:
            return JudgmentResult(
                JudgmentStatus.NO_DETECTION, reason="no_candidates_forced_final"
            )
        if len(matches) >= 2:
            # 모호: 허용오차 내에 그럴듯한 (품목, 개수) 쌍이 2개 이상 — 서로
            # 다른 품목이 걸리는 경우뿐 아니라 같은 품목에 대해 서로 다른 n이
            # 동시에 허용오차를 통과하는 경우도 포함한다(원본의 best/second-best
            # 근접-동률 거부를 tolerance 창 스타일로 적용) — 과청구가 미청구보다
            # 나쁘다(I13/D9) → 청구하지 않는다.
            return JudgmentResult(
                JudgmentStatus.NO_DETECTION, reason="weight_only_ambiguous"
            )
        _, p, n = matches[0]
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            (ProductCount(p, n),),
            confidence=0.3,
            reason="weight_only",
        )


class MinWeightGateStrategy:
    """순위 5: 무게 변화 미미 → NO_DETECTION (존 타입별 게이트, QA Q8)."""

    name = "min_weight_gate"

    def precondition(self, ctx: JudgmentContext) -> bool:
        return (
            bool(ctx.vision_candidates)
            and abs(ctx.delta_weight) < ctx.profile.min_weight_change_grams
        )

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        return JudgmentResult(
            JudgmentStatus.NO_DETECTION, reason="below_min_weight_change"
        )


class SameWeightCollisionGuardStrategy:
    """순위 6: 동일 무게 후보 충돌 시 vision confidence 우위로 방어 (178g 사건 계열)."""

    name = "same_weight_collision_guard"

    def precondition(self, ctx: JudgmentContext) -> bool:
        # I-V (이슈 #15): 무게 창(±tol)이 정체성 후보군을 만드는 전략 —
        # freezer 배제 (freezer의 동일 무게 충돌은 freezer_vision_first의
        # 득표 순위가 이미 해소한다).
        return (
            ctx.profile.weight_is_discriminative
            and bool(ctx.vision_candidates)
            and ctx.delta_weight < 0
        )

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        target = abs(ctx.delta_weight)
        tol = ctx.profile.tolerance_grams
        by_class = _product_by_class(ctx)
        conf = {c.class_id: c.confidence for c in ctx.vision_candidates}
        singles = [
            p for cid, p in by_class.items()
            if cid in conf and abs(target - p.unit_weight) <= tol
        ]
        if len(singles) < 2:
            return None
        # 충돌: 동일 무게대 후보 ≥ 2 → 가장 높은 vision confidence 채택
        singles.sort(key=lambda p: -conf[p.class_id])
        if abs(singles[0].unit_weight - singles[1].unit_weight) > tol:
            return None
        p = singles[0]
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            (ProductCount(p, 1),),
            confidence=conf[p.class_id],
            reason="same_weight_collision_guard",
        )


class StrictStrategy:
    """순위 7: 무게 우선 백트래킹 조합 (기본 경로, 다이어그램 6)."""

    name = "strict"

    def __init__(self, matcher: StrictWeightMatcher | None = None):
        self._matcher = matcher or StrictWeightMatcher()

    def precondition(self, ctx: JudgmentContext) -> bool:
        # I-V (이슈 #15): 무게 우선 조합 탐색이 vision 후보 중 정체성을
        # 선택하는 기본 경로 — freezer에서는 freezer_vision_first가 불발한
        # 뒤 이 전략이 같은 무게 산술로 오식별을 재생산하는 누수가 있었다
        # (65표 top 게이트 탈락 후 16표 배경 후보 조합 채택). freezer 배제.
        return ctx.profile.weight_is_discriminative and bool(ctx.vision_candidates)

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        best = self._matcher.best(
            ctx.vision_candidates, ctx.delta_weight, ctx.active_products,
            ctx.profile.tolerance_grams,
        )
        if best is None:
            return None  # strict_mismatch → 다음 전략 (I8 사유는 라우터 미스 로그)
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            best.products,
            confidence=best.match_score,
            reason="strict",
        )


class SameProductCountStrategy:
    """순위 8: strict 실패 시 동일 품목 n개 조합 (freezer repeat-count 계열)."""

    name = "same_product_count"

    def precondition(self, ctx: JudgmentContext) -> bool:
        # I-V (이슈 #15): 후보들 중 무게 오차 최소를 고르는 전략 — freezer
        # 배제 (freezer의 동일 상품 n개는 freezer_vision_first ①/②가 담당).
        return ctx.profile.weight_is_discriminative and bool(ctx.vision_candidates)

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        target = abs(ctx.delta_weight)
        tol = ctx.profile.tolerance_grams
        by_class = _product_by_class(ctx)
        conf = {c.class_id: c.confidence for c in ctx.vision_candidates}
        best: tuple[float, ActiveProduct, int] | None = None
        for cid, p in by_class.items():
            if cid not in conf or p.unit_weight <= 0:
                continue
            n = round(target / p.unit_weight)
            if n < 2 or n > p.stock_qty:  # I12
                continue
            err = abs(target - n * p.unit_weight)
            if err <= tol and (best is None or err < best[0]):
                best = (err, p, n)
        if best is None:
            return None
        _, p, n = best
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            (ProductCount(p, n),),
            confidence=conf[p.class_id],
            reason="same_product_count",
        )


class RelaxedStrategy:
    """순위 9: combination(tolerance×2) 전용 — 무게 조합 재시도.

    원본은 이 자리에서 combination 실패 시 곧장 count=1 partial까지
    반환했지만(`_judge_relaxed`의 `_create_partial_result`), 그러면 원본의
    `result.is_success`(COMPLETE·PARTIAL 둘 다 성공 취급) 판정 때문에
    `_try_detected_single_item_fallback`·`_try_vision_first_identity_partial`이
    사실상 도달 못 하는 사문화된 코드가 된다(원본도 실제로 이런 특성을
    가짐 — `judge_by_weight_only`가 `UNCERTAIN`을 내는 좁은 코너케이스에서만
    도달). CRK-model-HG는 결제 정확도상 "무게 미검증 count=1"보다 "무게로
    뒷받침된 count 격상"을 먼저 시도하는 편이 낫다고 판단해 **의도적으로
    다르게** 함: partial(count=1, 무검증)은 RelaxedIdentityPartialStrategy로
    분리해 combination/DetectedSingle/VisionFirstIdentityPartial 다음의
    "최후 수단"으로 순서를 낮췄다.
    """

    name = "relaxed"
    _RELAX_FACTOR = 2.0  # tolerance 배수 (env 비노출 코드 상수)

    def __init__(self, matcher: StrictWeightMatcher | None = None):
        self._matcher = matcher or StrictWeightMatcher()

    def precondition(self, ctx: JudgmentContext) -> bool:
        # I-V (이슈 #15): tolerance×2 무게 조합 — freezer 배제. freezer의
        # "top 반증 후 완화 재시도"는 freezer_vision_first ④(유일-적합
        # 구제, 같은 2×gate 창 + 유일성 조건)가 안전한 형태로 대체한다.
        return ctx.profile.weight_is_discriminative and bool(ctx.vision_candidates)

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        relaxed_tol = ctx.profile.tolerance_grams * self._RELAX_FACTOR
        best = self._matcher.best(
            ctx.vision_candidates, ctx.delta_weight, ctx.active_products, relaxed_tol
        )
        if best is None:
            return None
        # 주의: I6은 원래 tolerance로 강제되므로, relaxed 결과가 전량 설명이
        # 안 되면 라우터에서 PARTIAL로 강등된다 (부분 설명 과금 금지).
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            best.products,
            confidence=best.match_score * 0.8,
            reason="relaxed_combination",
        )


class RelaxedIdentityPartialStrategy:
    """일반(무게가 정체성 판별자인) 프로파일의 최종 정체성 보존 폴백
    (원본 `_judge_relaxed`의 `_create_partial_result` 계열, reason="relaxed_partial").

    detected_single·vision-first identity partial까지 실패한 뒤에야 오는
    "정말 마지막 수단" — count=1, 무게 무검증. freezer는 VisionFirstIdentity
    PartialStrategy가 이미 이 역할(더 보수적인 버전, 무게검증 1회 시도)을
    전담하므로 여기서는 제외한다.
    """

    name = "relaxed_partial"

    def __init__(self, min_confidence: float = 0.18, impossible_factor: float = 3.0):
        # 청구 conf 하한 (원본 multi_kind_min_confidence=0.18 동형) — 실기
        # ses-3-1784788285: 5표/청구 conf 0.157짜리 identity partial이 잔차
        # 65g 오상품을 과금했다. 무게 미검증 count=1 청구는 최소한의 vision
        # 증거를 요구한다. 0 = 비활성 (구 동작).
        self._min_conf = min_confidence
        # 무게 반증 거부권 (이슈 #22 ses-4 z3): 이 프로파일은 무게가 판별자
        # (weight_is_discriminative)인데, 최종 폴백이 무게를 전혀 안 보면
        # 교차존 오염으로 득표 1위가 된 이웃 존 상품이 그대로 청구된다 —
        # Δ-80g 이벤트에 단위무게 525g 상품 count=1 청구 (1개만 꺼내도
        # -525g여야 하므로 물리적으로 불가능). unit_weight가 "한 번의
        # 취출로 관측 가능한 최대 감소량 + tolerance×이 계수"를 넘는 후보는
        # 청구 부적격 — 9.3(detected_single, tolerance×3 창)이 이미 반증한
        # top을 9.4가 무검증으로 되살리지 않도록 같은 ×3 창을 쓴다.
        # conf 하한과 달리 다음 후보로 넘어간다: 하한은 증거 강도 문턱이라
        # 폴스루가 후보 쇼핑이 되지만, 이것은 무게의 거부권(물리적 배제)이라
        # 남은 후보 중 증거 서열 그대로 고르는 것이 맞다. 0 = 비활성 (구 동작).
        self._impossible_factor = impossible_factor

    def precondition(self, ctx: JudgmentContext) -> bool:
        return bool(ctx.vision_candidates) and ctx.profile.weight_is_discriminative

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        by_class = _product_by_class(ctx)
        ranked = _ranked_by_votes(ctx)
        # 취출 1개 가설의 무게 상한: 최대 removal 세그먼트(동일 트리거 안에
        # 반품이 섞여 net delta가 줄어든 경우 보호) 또는 |delta| 중 큰 쪽.
        removal_bound = max(
            [abs(s.delta_grams) for s in ctx.segments if s.delta_grams < 0]
            + [abs(ctx.delta_weight)]
        )
        refute_ceiling = (
            removal_bound + ctx.profile.tolerance_grams * self._impossible_factor
        )
        for cand in ranked:
            if cand.class_id not in by_class:
                continue
            p = by_class[cand.class_id]
            if self._impossible_factor > 0 and p.unit_weight > refute_ceiling:
                continue  # 무게 반증 — 1개 취출조차 불가능한 정체성 (docstring)
            confidence = cand.confidence * 0.5
            if confidence < self._min_conf:
                # 저증거 청구 금지 (I13 fail-closed). 다음 순위로 넘어가지
                # 않는다 — 하위 후보를 뒤지는 것은 "청구되는 후보"를 증거
                # 순위가 아니라 하한 통과 여부가 고르게 만드는 후보 쇼핑이다.
                return None
            return JudgmentResult(
                JudgmentStatus.PARTIAL,
                (ProductCount(p, 1),),
                confidence=confidence,
                reason="relaxed_partial",
            )
        return None


class VisionFirstIdentityPartialStrategy:
    """relaxed 실패 + vision-first(freezer) 프로파일 전용 (원본
    `_try_vision_first_identity_partial`).

    최상위 vision 후보의 "정체성"만 보존한다 — 무게가 판별자 자격이 없으므로
    개수는 함부로 청구하지 않는 보수적 partial. 원본과 동일하게 무게검증을
    한 번 시도해서:
    - count*unit_weight가 tolerance 내로 delta를 설명하면 → COMPLETE
      (reason="vision_identity_weight_validated")
    - 설명 못 하면 → count=1로 강등한 PARTIAL
      (reason="vision_first_identity_partial", I8: 원본 계열 보존)
    """

    name = "vision_first_identity_partial"

    def __init__(self, min_confidence: float = 0.18):
        # 청구 conf 하한 (원본 multi_kind_min_confidence=0.18 동형, 실기
        # ses-3-1784788285 오과금 대응): 무게 미검증 count=1 partial은 최소한의
        # vision 증거(청구 conf ≥ 하한)를 요구한다 — 5표/conf 0.31(청구 0.157)
        # 후보가 잔차 65g인데도 과금되던 구멍. COMPLETE(무게 검증) 경로는
        # 무관. 0 = 비활성 (구 동작).
        self._min_conf = min_confidence

    def precondition(self, ctx: JudgmentContext) -> bool:
        return (
            not ctx.profile.weight_is_discriminative
            and bool(ctx.vision_candidates)
            and ctx.delta_weight < 0
        )

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        target = abs(ctx.delta_weight)
        tol = ctx.profile.tolerance_grams
        by_class = _product_by_class(ctx)
        for cand in _ranked_by_votes(ctx):
            p = by_class.get(cand.class_id)
            if p is None or p.unit_weight <= 0:
                continue
            count, residual = _fit_count(target, p)
            if residual <= tol:
                return JudgmentResult(
                    JudgmentStatus.COMPLETE,
                    (ProductCount(p, count),),
                    confidence=cand.confidence,
                    reason="vision_identity_weight_validated",
                )
            # 개수 확정 실패 → 정체성만 보존 (count=1), 신뢰도 보수적으로 강등
            confidence = cand.confidence * 0.5
            if confidence < self._min_conf:
                # 저증거 청구 금지 (I13). 다음 순위로 넘어가지 않는다 —
                # 하위 후보로의 폴스루는 무게/하한이 정체성을 고르는
                # 후보 쇼핑이 된다 (I-V의 원본 계열 보존 의도 유지).
                return None
            return JudgmentResult(
                JudgmentStatus.PARTIAL,
                (ProductCount(p, 1),),
                confidence=confidence,
                reason="vision_first_identity_partial",
            )
        return None


class RelaxedLoadcellOnlyStrategy:
    """다이어그램 5 순위 8의 4단계: relaxed의 마지막 시도 loadcell_only
    (원본 `judge_by_weight_only` — vision 후보와 무관하게 전 재고에서
    nearest-single 탐색, 낮은 신뢰도, count=1 고정).

    vision 후보는 있었지만 그 후보들의 class_id가 active_products(allowlist)
    어디에도 매칭되지 않는 경우("allowlist 매칭 전부 실패")의 최후 시도 —
    vision 후보가 allowlist와 매칭되는 경우는 DetectedSingleItemFallback·
    RelaxedIdentityPartialStrategy가 더 정교하게(정체성 보존) 담당하므로,
    이 전략의 실질 영역은 vision-allowlist 불일치 케이스로 좁힌다(안 그러면
    vision 후보가 하나라도 있으면 항상 먼저 발동해 뒤의 정체성 보존 전략들을
    가려버림).

    freezer는 여기서도 억제한다 — NoCandidateFallback의 결함 수정과 동일
    원리(무게가 정체성 판별자 자격이 없으므로 loadcell만으로 "이 상품이다"라고
    청구하면 178g 사건이 재발한다).
    """

    name = "relaxed_loadcell_only"

    def precondition(self, ctx: JudgmentContext) -> bool:
        if not ctx.vision_candidates or not ctx.profile.weight_is_discriminative:
            return False
        by_class = _product_by_class(ctx)
        return all(c.class_id not in by_class for c in ctx.vision_candidates)

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        target = abs(ctx.delta_weight)
        pool = [p for p in ctx.active_products if p.stock_qty > 0]
        if not pool:
            return None
        best_err, best_p = min(
            ((abs(target - p.unit_weight), p) for p in pool), key=lambda t: t[0]
        )
        if best_err >= 5.0:  # 원본: nearest-single 거부 임계 5g
            return None
        match_score = max(0.0, 1.0 - best_err / 5.0)
        return JudgmentResult(
            JudgmentStatus.PARTIAL,
            (ProductCount(best_p, 1),),
            confidence=match_score * 0.7,
            reason="relaxed_loadcell_only",
        )


class DetectedSingleItemFallbackStrategy:
    """relaxed 실패 후 (다이어그램 5 순위 9와 10 사이) — 원본
    `_try_detected_single_item_fallback` (커밋 3a5c306 "strict 미스지만 단일
    감지 품목이 무게 허용치에 맞는 경우 구제").

    strict/relaxed가 모두 실패했지만, vision이 감지한 품목이 사실상 1종뿐이고
    그 unit_weight × n이 |delta|를 tolerance 내로 설명하면 (n ≤ stock, I12)
    구제한다. "사실상 1종뿐"의 조작적 정의: 최상위 vision 후보(가장 표가 많고
    confidence가 높은 것) 하나만 확인 — 2종 이상이 유의미하게 감지된 경우는
    이 전략의 대상이 아니다(모호성 방지, strict/same_product_count의 몫).

    자체 tolerance는 원래 tolerance보다 완화한다 (원본도
    `detected_single_fallback_tolerance_grams`로 strict/relaxed와 다른 별도
    소스를 씀). 우리 StrictWeightMatcher는 완전 탐색(exhaustive)이라 원래
    tolerance·relaxed(×2 tolerance) 범위 내에서 성립하는 단일 품목 매치는
    strict/relaxed가 이미 찾아내므로, 이 전략이 relaxed보다 더 나아가 구제할
    수 있는 영역은 그 바깥(원래 tolerance의 ×3)뿐이다 — "정말 strict/relaxed가
    다 놓친 마지막 한 번의 관대한 재시도"라는 원본 취지를 그대로 반영.

    신뢰도는 원본처럼 보수적으로 상한을 둔다 (원본 `min(0.65, ...)` 계수
    0.45×weight_score + 0.25×vision_conf + 0.10 이식).
    """

    name = "detected_single_item_fallback"
    _TOLERANCE_FACTOR = 3.0  # tolerance 배수 (env 비노출 코드 상수, docstring)

    def precondition(self, ctx: JudgmentContext) -> bool:
        return ctx.delta_weight < 0 and bool(ctx.vision_candidates)

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        target = abs(ctx.delta_weight)
        tol = ctx.profile.tolerance_grams * self._TOLERANCE_FACTOR
        by_class = _product_by_class(ctx)
        top = _ranked_by_votes(ctx)[0]
        p = by_class.get(top.class_id)
        if p is None or p.unit_weight <= 0:
            return None
        n, residual = _fit_count(target, p)
        if residual > tol:
            return None
        weight_score = max(0.0, 1.0 - residual / tol) if tol > 0 else 0.0
        confidence = min(0.65, max(0.05, 0.45 * weight_score + 0.25 * top.confidence + 0.10))
        return JudgmentResult(
            JudgmentStatus.COMPLETE,
            (ProductCount(p, n),),
            confidence=confidence,
            reason="detected_single_item_fallback",
        )


class FinalFallbackStrategy:
    """순위 10: 최후 — 설명 불가 delta는 NO_DETECTION (사유 명시, I8)."""

    name = "forced_final"

    def precondition(self, ctx: JudgmentContext) -> bool:
        return True

    def solve(self, ctx: JudgmentContext) -> JudgmentResult | None:
        return JudgmentResult(
            JudgmentStatus.NO_DETECTION, reason="forced_final_no_match"
        )
