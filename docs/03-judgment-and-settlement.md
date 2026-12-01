# 03. 판정과 정산

> 대상: 개발·QA · 최종 갱신: 2026-12-01
> 선행 문서: [02. 시스템 아키텍처](02-system-architecture.md)

이 문서는 "무엇을 몇 개 가져갔는가"를 정하는 **판정층**(`crk_model/judgment/`)과,
문이 닫힌 뒤 세션 전체를 한 번에 재해석하는 **정산층**(`crk_model/ledger/`)을
다룹니다. 두 층은 같은 물리 상수(`SensorProfile`)를 공유하고 같은 게이트 산식을
씁니다 — 판정과 정산이 서로 다른 기준을 쓰면 한쪽이 인정한 결과를 다른 쪽이
뒤집습니다.

순서: §1~4 판정 · **§5 설계 결정과 불변식(D1~D10 / I1~I17)** · §6~8 정산 ·
§9 승격 대기와 폐기 항목.

---

## 1. 판정의 두 증거 — 권한 분리와 불변식 I-V

판정에는 증거가 둘뿐입니다 — **영상**(YOLO 투표)과 **무게**(로드셀 delta).
둘의 권한 배분은 캐비닛 종류에 따라 다르며, 그 근거는 센서 물리입니다.

| | 냉장 (`REFRIGERATOR`) | 냉동 (`FREEZER`) |
|---|---|---|
| `tolerance_grams` | 5.0 | 15.0 |
| `count_gate` (I3) | 5.0 (tolerance 상속) | 15.0 |
| `weight_is_discriminative` | **True** | **False** |
| `segment_step_grams` | 5.0 | 20.0 (컴프레서 사이클·드리프트 방어) |
| `min_weight_change_grams` | 5.0 | 5.0 |
| 무게의 역할 | **정체성 판별자** | **관측 후보의 수량 검증·반증** |

물리 제약(C3): 로드셀(LABD-B3/K3)의 보증 분해능은 5g이고 IO-BOARD 엣지 단이 5g
양자화를 적용합니다 — 냉장에서 5g 미만 임계는 물리적으로 무의미합니다. 냉동고는
노이즈가 **5~15g**이라 "185g인가 170g인가"를 무게로 가릴 수 없습니다. 값은
`crk_model/core/profiles.py`에 코드 상수로 있습니다(env가 아님 — 존 타입별 물리
특성이므로 배포 설정으로 흔들리면 안 됩니다).

### 불변식 I-V (이슈 #15 신설)

> `weight_is_discriminative=False`(냉동)에서 **청구 종류의 후보와 우선순위는 영상 근거에서
> 유도한다.** 무게는 관측된 후보의 개수를 검증하고 불가능한 해를 제외한다.
> 미관측 상품을 재고 목록에서 무게로 찾아 청구하지 않는다. CLOSE의 하중 보정·미청구
> 복구는 아래 전제를 만족하는 영상 후보 안에서 유일한 수량 해를 검증하는 제한된 경로다.

발단은 실사고였습니다 — 득표 1위(65표, conf 0.86)가 3g 차이로 ±15g 게이트를
놓치자 16표짜리 배경 후보가 "무게가 맞아서" COMPLETE로 채택됐습니다. 같은 상품을
2회 연속 취출한 세션이 로드셀 20g 차이 때문에 서로 다른 두 상품으로 과금됐습니다.
±15g 창은 여러 상품이 우연히 걸릴 만큼 넓기 때문입니다.

I-V의 구조적 표현은 **precondition 배제**입니다. 무게로 후보 중 정체성을 고르는
전략 7종 — `segment_weight_matching`, `stage_count_combo`,
`same_weight_collision_guard`, `strict`, `same_product_count`, `relaxed`,
`relaxed_loadcell_only` — 은 냉동 존에서 precondition이 스스로 꺼집니다.
`no_candidate_fallback`은 precondition은 통과하지만 solve가
`loadcell_identity_suppressed`로 **식별 자체를 포기**합니다(무후보 상태에서
전 재고를 대상으로 무게 식별하는 것이 "178g 사건"의 형태였습니다).

트리거 라우터에서 냉동 정체성을 청구할 수 있는 전략은 `vision_only`,
`freezer_vision_first`, `vision_first_identity_partial`,
`detected_single_item_fallback`(vision 최상위 후보 고정) 넷뿐입니다.

트리거의 `freezer_vision_first` ④에는 유일-적합 구제가 있습니다 — top 정체성이
결정적으로 반증됐을 때(잔차 > near 밴드), 남은 정체성 중 게이트 내 적합이 **정확히
하나**면 채택합니다. 복수 적합이면 별도의 영상 confidence 우세 조건
(`REFIT_ARB_CONF_FLOOR`·`CONF_MARGIN`)을 만족할 때만 중재하고, 아니면 불발입니다.

CLOSE는 세션 전체의 취출·반납 및 다른 층에 배정된 관측을 함께 확인합니다.
따라서 전체 영상 득표 1위만으로는 연결되지 않았던 미청구 취출을 복구할 수 있습니다.
현재 공통 정책은 다음과 같습니다.

- **같은 판정 설정:** `ModelService`가 운영 설정으로 만든 라우터를 트리거와
  `CloseSettler`에 함께 주입합니다. 초기 하중·교차층·고스트·중복 후보 제거·혼합 이동의
  재판정도 그 라우터를 사용합니다. `gate_n = count_gate + COUNT_UNIT_SLACK×(n−1)`과
  근접 밴드 `NEAR_FACTOR×gate_n`은 취출 복구·근접 청구 보존·관련 반납 검증에 공유합니다.
  별도 목적의 안정성/반납 허용오차까지 이 배수로 바꾸지는 않습니다.
- **복구의 증거 조건:** `freezer_episode_take`는 진입 confidence를 통과한 이동 구간,
  전체 후보, 채널/안정 무게의 일치가 필요합니다. 다른 층에서 이미 설명한 같은 관측을
  재사용하지 않습니다. 여러 종류를 함께 복구할 때는 반복된 분리 박스(`TakePair`)가
  필요하고, 허용 범위의 수량 해가 정확히 하나여야 합니다. 초기 하중과 트레이 하중 보정은
  §6의 별도 전제를 함께 만족해야 합니다. 미청구 수량 복구에서 해가 여럿이면 복구하지 않습니다.
- **confidence의 적용 범위:** bbox confidence, 카메라 가중 결합 점수, 최종 판정 점수는
  서로 다릅니다. `PARTIAL_MIN_CONFIDENCE`는 기존 near-gate/identity 폴백 전략의 하한이며
  모든 PARTIAL 결과에 적용하는 공통 결제 컷이 아닙니다. 이동·유일 수량 해를 검증한
  `freezer_episode_take`에는 이 최종 점수 하한을 추가하지 않고 PARTIAL로 남깁니다.
  ses-18 삼계탕의 최종 점수 `0.1507`도 이 경로로 유지합니다. 진입 bbox 필터를 낮춘 것이 아닙니다.
- **시간순 보호:** 반납 이전 취출과 이후 취출을 별도 구간으로 검토합니다. 반납을 가로질러
  무게를 합치거나, 앞서 반납한 상품을 나중 취출의 후보·수량으로 되살리지 않습니다.
  복구/반납 이력 뒤의 독립 취출은 마지막 재검증을 받을 수 있습니다. 시간·채널이 겹치거나
  뒤에 다시 반납이 있으면 해당 이력을 통째로 재해석하지 않습니다.

오검출 억제는 지각층(`perception/` — 모션 변위 증거, share floor)의 책임이고
판정층은 득표 순위를 신뢰합니다. 층별 단일 책임을 깨면 같은 방어를 두 곳에서
서로 다른 기준으로 하게 됩니다.

## 2. 전략 라우터

`crk_model/judgment/router.py`의 `default_pipeline()`은 **순서가 데이터(리스트)로
선언**돼 있습니다. 순서를 바꾸려면 리스트 diff 한 줄입니다. 원칙은 "누적 + 특이도
우선" — 특수한 전제를 가진 전략이 앞, 일반 폴백이 뒤입니다.

두 종류의 항목이 섞여 있고, 이 구분이 인터페이스에 표현돼 있습니다
(`judgment/interfaces.py`).

- **Stage** — 판정하지 않고 `JudgmentContext`만 변형합니다 (`apply`).
- **Strategy** — 결정자. `precondition`을 만족하면 `solve`를 시도하고, `None`이면
  다음 항목으로 넘어갑니다. **첫 non-None이 즉시 반환**됩니다.

```mermaid
flowchart TD
    CTX["JudgmentContext<br/>zone · SensorProfile · delta_weight<br/>segments · vision_candidates · active_products"] --> S0
    HIT["COMPLETE 후보"]
    PART["PARTIAL"]

    subgraph SPEC["특이도 우선 구간"]
        S0{"0 vision_only<br/>로드셀 신뢰 불가"} -- 해당 --> R0["최다 득표 후보 count=1<br/>conf×0.7"]
        S0 -- 아니오 --> S1{"1 freezer_vision_first<br/>냉동 & removal & 후보 있음"}
        S1 -- "① 밴드 내 단일 (gate_n 통과)<br/>③ top 포함 k정체성 조합<br/>④ 유일-적합 구제" --> HIT
        S1 -- "② top 근접 실패<br/>(gate_n < 잔차 ≤ near×gate_n)" --> PART
        S1 -- 전 단계 불발 --> S2["2 augment_stage_weight_gate — Stage<br/>removal 세그먼트별 목표무게 힌트 주입"]
        S2 --> S3{"3 segment_weight_matching<br/>냉장 & 제거 구간 ≥2 & 후보 있음"}
        S3 -- "구간별 개별 매칭 합산" --> HIT
        S3 -- 실패 --> S35{"3.5 stage_count_combo<br/>냉장 & 후보 0 전용"}
    end

    subgraph NOCAND["후보 없음 체인"]
        S35 -- "세그먼트 조합 총 개수 ≥2" --> HIT
        S35 -- 실패 --> S4{"4 no_candidate_fallback<br/>후보 0 — 항상 확정 반환"}
        S4 -- "냉동 → 식별 포기" --> SUP["NO_DETECTION<br/>loadcell_identity_suppressed"]
        S4 -- "냉장 → weight_only<br/>단일 품목 (p,n) 유일 매칭만" --> HIT
        S4 -- "매칭 2쌍 이상" --> AMB["NO_DETECTION<br/>weight_only_ambiguous"]
    end

    subgraph MAIN["기본 경로 (후보 있음)"]
        S4 -. "후보 있으면 skip" .-> S5{"5 min_weight_gate<br/>abs delta < 프로파일 최소치"}
        S5 -- 미미 --> ND1["NO_DETECTION<br/>below_min_weight_change"]
        S5 -- 통과 --> S6{"6 same_weight_collision_guard<br/>냉장 & 동일 무게대 후보 ≥2"}
        S6 -- "최고 conf 채택" --> HIT
        S6 -- 해당없음 --> S7{"7 strict<br/>냉장 — 무게 우선 백트래킹"}
        S7 -- "조합 발견 (I5·I12 강제)" --> HIT
        S7 -- 실패 --> S75{"7.5 stage_count_combo<br/>재시도 (후보 유무 무관)"}
        S75 -- 성공 --> HIT
        S75 -- 실패 --> S8{"8 same_product_count<br/>냉장 — 동일 품목 n개"}
        S8 -- 성공 --> HIT
    end

    subgraph RELAX["relaxed 계열 — COMPLETE 격상 우선, partial은 최후"]
        S8 -- 실패 --> S9{"9 relaxed<br/>냉장 — combination tolerance×2"}
        S9 -- 성공 --> HIT
        S9 -- 실패 --> S91{"9.1 relaxed_loadcell_only<br/>냉장 & 후보-allowlist 완전 불일치"}
        S91 -- "nearest-single 5g 내" --> PART
        S91 -- 해당없음 --> S92{"9.2 vision_first_identity_partial<br/>냉동 전용"}
        S92 -- "무게 검증 통과" --> HIT
        S92 -- "개수 확정 실패 → 정체성만 보존" --> PART
        S92 -- 해당없음 --> S93{"9.3 detected_single_item_fallback<br/>최상위 후보 & tolerance×3 내 설명"}
        S93 -- 성공 --> HIT
        S93 -- 실패 --> S94{"9.4 relaxed_partial<br/>냉장 — 무게 반증 배제 후 최다 득표 count=1"}
        S94 -- 성공 --> PART
        S94 -- 실패 --> S10["10 forced_final<br/>NO_DETECTION (사유 명시, I8)"]
    end

    HIT --> I6{"enforce_full_delta_match (I6)<br/>delta 전량 설명?"}
    I6 -- yes --> DONE["COMPLETE"]
    I6 -- no --> DEMOTE["PARTIAL 강등<br/>+full_delta_unexplained"]
    PART --> DONE2["PARTIAL (I6 비대상)"]

    classDef gate fill:#fff3d6,stroke:#e0a800;
    classDef nd fill:#fee,stroke:#c66;
    class S5,I6 gate;
    class SUP,AMB,ND1,S10 nd;
```

### I6 — 전량 설명 검사는 라우터가 전건 적용

`enforce_full_delta_match`는 전략이 아니라 **라우터**가 모든 반환값에 적용합니다.
`abs(explained_weight − abs(delta_weight)) > tol_n`이면 COMPLETE를 PARTIAL로
강등하고 reason에 `+full_delta_unexplained`를 붙입니다. **부분만 설명하고
전액 청구하는 것을 금지**하는 장치입니다.

두 가지 주의점이 있습니다.

- `tol_n = tolerance + count_unit_slack × (n−1)` — 냉동 존에서만 slack이 전달되고
  냉장은 항상 flat(slack=0)입니다. 냉동에서 `gate_n`으로 적합을 인정해 놓고 I6이
  flat tolerance로 강등하면 두 게이트가 서로 모순되기 때문입니다.
- `ctx.vision_only=True`인 경로는 **I6을 거치지 않습니다** — 설명할 delta 자체가
  없는 상태이기 때문입니다.

전략이 `None`을 반환하면 라우터가 `miss_log`에 `{name}_mismatch`를 남기고(deque,
상한 256), 채택된 전략은 `telemetry` 카운터를 올립니다. 실전에서 안 맞는 전략을
데이터로 제거할 근거가 여기서 나옵니다. 파이프라인이 소진되는 경우는 구조상
없지만(`forced_final`이 항상 잡습니다) 방어적으로 `pipeline_exhausted`를 반환합니다.

## 3. 전략별 요약

세션 아카이브 YAML의 `judgment.strategy`와 `[OPS][CLOSE]`의 `judgments=`에
찍히는 값이 아래 **이름(name)** 그대로입니다. `judgment.reason`은 더 세분화된
코드입니다(예: `freezer_vision_first`의 reason은 `_single` / `_single_arbitrated` /
`_near_gate` / `_combo` / `_unique_refit` / `_refit_arbitrated` 6종).

| 순위 | 이름 | 전제 (precondition) | 무엇을 결정하나 | 실패 시 |
|---|---|---|---|---|
| 0 | `vision_only` | `vision_only=True` | 최다 득표 후보 count=1, conf×0.7 | 후보 없으면 `no_vision_candidates` NO_DETECTION (확정 반환) |
| 1 | `freezer_vision_first` | 냉동 & 후보 있음 & delta<0 | 정체성=vision top, 개수=무게 게이트. 4단계(①단일 ②근접 PARTIAL ③조합 ④유일-적합) | → 9.2 (정체성 보존 partial) |
| 2 | `augment_stage_weight_gate` | **Stage** — 결정자 아님 | `stage_hints["segment_targets"]` 주입 (removal 세그먼트별 목표 무게) | 해당 없음 (removal 세그먼트 없으면 무변경) |
| 3 | `segment_weight_matching` | 냉장 & removal 구간 ≥2 & 후보 있음 | 구간별로 개별 매칭해 합산 — 합계로는 모호한 조합을 시계열로 분해 | 한 구간이라도 실패 → 다음 |
| 3.5 | `stage_count_combo` | 냉장 & 후보 **0** & 세그먼트 목표 ≥2 | 세그먼트 단위 개수 조합 (총 개수 ≥2만 채택) | → 4 |
| 4 | `no_candidate_fallback` | 후보 0 & `vision_only=False` | 냉동: 식별 포기(`loadcell_identity_suppressed`) / 냉장: 단일 품목 (p,n) 유일 매칭만 | **항상 확정 반환** — 후보없음 체인의 종점 |
| 5 | `min_weight_gate` | 후보 있음 & `abs(delta) < min_weight_change` | 저무게 변화 → NO_DETECTION | 해당 없음 (확정 반환) |
| 6 | `same_weight_collision_guard` | 냉장 & 후보 있음 & delta<0 | 동일 무게대 후보 2개 이상 충돌 시 최고 conf 채택 | 충돌 아님 → 다음 |
| 7 | `strict` | 냉장 & 후보 있음 | 무게 우선 백트래킹 조합(최대 6개/3종), I5·I12는 탐색 공간에서 강제 | `strict_mismatch` → 7.5 |
| 7.5 | `stage_count_combo` | 냉장 & 세그먼트 목표 ≥2 | 위와 동일 (strict 실패 후 구제) | → 8 |
| 8 | `same_product_count` | 냉장 & 후보 있음 | 동일 품목 n개(n≥2) 중 무게 오차 최소 | → 9 |
| 9 | `relaxed` | 냉장 & 후보 있음 | tolerance×2로 조합 재시도, conf×0.8 (I6이 다시 강등할 수 있음) | → 9.1 |
| 9.1 | `relaxed_loadcell_only` | 냉장 & 후보 있음 & **모든 후보가 allowlist 불일치** | 전 재고 nearest-single, 5g 내만, count=1 PARTIAL | 5g 초과 → 9.2 |
| 9.2 | `vision_first_identity_partial` | 냉동 & 후보 있음 & delta<0 | 무게 검증 통과 시 COMPLETE(`vision_identity_weight_validated`), 실패 시 정체성만 count=1 PARTIAL | 청구 conf < 하한이면 **폴스루 없이 None** |
| 9.3 | `detected_single_item_fallback` | 후보 있음 & delta<0 (프로파일 무관) | vision 최상위 후보 1종만 확인, tolerance×3 내면 구제. conf 상한 0.65 | → 9.4 |
| 9.4 | `relaxed_partial` | 냉장 & 후보 있음 | **무게 반증 거부권**(단위무게 > 최대 removal 관측량 + tolerance×3인 후보 배제 — 이슈 #22) 후 최다 득표 count=1 PARTIAL, conf×0.5 | 생존 후보 없음 또는 청구 conf < 하한이면 **폴스루 없이 None** |
| 10 | `forced_final` | 항상 True | `forced_final_no_match` NO_DETECTION | — |

두 가지 설계 판단을 명시해 둡니다.

- **9.1~9.4의 순서는 레거시와 의도적으로 다릅니다.** 레거시는 `relaxed`가 자체
  partial(count=1)까지 반환해 버려 뒤의 폴백들이 사실상 도달 불가였습니다.
  "무게로 뒷받침된 count 격상"이 "무게 미검증 count=1"보다 결제 정확도상 우선해야
  하므로, `relaxed_partial`을 최종 폴백(9.4)으로 내렸습니다. 근거는
  `crk_model/judgment/router.py` docstring에 기록돼 있습니다.
- **conf 하한 미달 시 하위 후보로 폴스루하지 않습니다.** 폴스루하면 "청구되는
  후보"를 증거 순위가 아니라 하한 통과 여부가 고르게 되는 **후보 쇼핑**이 됩니다.
  유일한 예외는 9.4의 무게 반증 거부권(이슈 #22) — 증거 강도가 아니라 물리적
  배제(단위무게상 1개 취출조차 불가능)라 배제 후 남은 서열대로 고르는 것이 맞고,
  conf 하한은 생존 후보에 다시 폴스루 없이 적용됩니다.

## 4. 판정 노브

값은 `crk_model/core/config.py`(`Settings`)에서 확인하고, `ModelService`가
`FreezerVisionFirstStrategy`·`JudgmentRouter`에 주입합니다. 모든 노브는 "구 동작으로
되돌리는 센티널"을 갖습니다 — 실기에서 문제가 생기면 코드 배포 없이 롤백합니다.

| 노브 (env `MODEL__JUDGMENT__*`) | 기본값 | 하는 일 | 막는 실기 사고 | 비활성 값 |
|---|---|---|---|---|
| `SINGLE_SHARE` | 0.5 | ① 단일 적합 시도 자격: top 득표의 이 비율 이상 | 득표 1위가 3g 차로 게이트를 놓치면 16표 배경 후보가 "무게가 맞아서" 채택되던 경로 (이슈 #15) | 1.0 (top만) |
| `COMBO_SHARE` | 0.3 | ③ 조합 멤버 자격 하한 | 배경 후보가 오염 잔차의 filler로 끼어드는 것 — 메로나 79g×3 (이슈 #10) | 1.0 |
| `NEAR_FACTOR` | 2.0 | ② `gate_n`의 이 배수까지를 접촉 하중 오염 마진으로 간주 | 실측 8~18g 오염 delta 때문에 top 정체성을 **교체**해 버리는 것. 정체성·개수 보존 PARTIAL로 착지 | 1.0 |
| `REFIT_SHARE` | 0.1 | ④ 유일-적합 구제 자격 하한 | 3표(top 171표의 1.75%) 멜로나가 79×3=237로 유일 적합이 되어 COMPLETE 채택 (ses-1-1783924418) | 1.0 |
| `COUNT_UNIT_SLACK` | 5.0 | `gate_n(n) = count_gate + slack×(n−1)` — 판정·정산 공용 산식 | flat ±15g가 n≥4에서 정답 상품의 자기 적합을 깨고 우연 적합(5×155 ≈ 4×185)에 확정을 넘김 — 베이글 5개 → 만두 4개 오과금 (이슈 #16) | 0 (flat) |
| `CONF_OVERRIDE` | 0.9 | ① share 미달이어도 이 conf 이상(+`REFIT_SHARE` 득표)이면 적합 시도 자격. ④ 중재 포화 해제 문턱도 겸함 | 진열 오염이 득표 순위를 왜곡한 경우 — conf 1.0의 진짜 상품 19표 vs 오염 63표 | 2.0 |
| `CONF_MARGIN` | 0.15 | ①·④ 복수 적합 중재에서 conf가 득표 서열을 뒤집는 최소 격차 | 최다 득표 적합이 오염이고 최고 conf 적합이 정답인 경우 | 2.0 |
| `PARTIAL_MIN_CONFIDENCE` | 0.18 | 무게 미검증 partial 청구의 conf 하한 (② near-gate·9.2·9.4). near-gate 미달은 후단 우회 없이 NO_DETECTION | 5표/conf 0.157 identity partial 및 이슈 #26 ses-25의 2표 동률/conf 0.0927 near-gate 오과금 | 0 |
| `PARTIAL_IMPOSSIBLE_FACTOR` | 3.0 | 9.4 무게 반증 거부권 — 단위무게가 최대 removal 관측량 + tolerance×이 계수를 넘는 후보는 청구 부적격(냉장 전용) | 다종 동시 취출의 교차존 오염 표로 득표 1위가 된 이웃 존 상품(525g)이 Δ-80g 이벤트에 count=1 청구 — 1개 취출조차 물리적으로 불가능 (이슈 #22 ses-4 z3) | 0 |
| `REFIT_ARB_CONF_FLOOR` | 0.8 | ④ 복수 적합 중재 승자의 **절대** conf 하한 | margin 우세만으로는 "덜 흐린 유령"이 이긴다 — 13(conf 0.69)이 24(0.35)를 꺾고 오과금(ses-1-1784791905 ch1). 정당 케이스(ses-3-1784790444 ch0)는 0.82 | 2.0 |
| `COUNT_OCCAM` | 1 | ① 개수 오컴 — n=1 적합이 있으면 그보다 잘 맞지 않는 n≥2 적합을 실격 | 저중량 상품이 n을 키워 아무 중량대나 덮는 "만능 filler" — 잭슨빌 155×1(잔차 0)이 라라스윗 70×2(잔차 15)에 득표로 패배 (0730 시나리오 실패 6/7건) | 0 |
| `STRICT_COUNT_OCCAM` | 1 | 위 규칙의 **냉장 strict판** — `StrictWeightMatcher`가 단일 종 n≥2 조합을 n=1 적합보다 엄격히 잘 맞을 때만 유지 (매처 소비 전략 전부·multi_tray 채널 포함) | Δ-275에서 오로나민×1(잔차 0)과 단백질바 55×5(잔차 0)가 동률 → match_score의 conf 항만으로 ×5 승리, 54x6 오과금 (이슈 #23 0806 3-1) | 0 |
| `SEGMENT_COMBO` / `SEGMENT_COMBO_MIN_SEGMENTS` | 0 / 2 | ①⁺ 세그먼트 근거 조합 도전 — removal 세그먼트가 분리 취출을 증언할 때만 ③ 조합이 ①의 ×N 확정을 뒤집음 | 단위무게가 비슷한 2종을 1개씩 꺼낸 delta가 항상 ×N 단일로 확정 — 메로나 80+월드콘 70 = −150 → 월드콘×2 (0730 2-4). 실측 1건이라 **기본 off** | 0 |

출처: 위 실측 수치는 `docs/devdoc/fix_logs.md`의 이슈 #10·#15·#16·#22 및 0731 항목과
`crk_model/judgment/strategies.py`의 각 노브 주석에 근거가 남아 있습니다.

### conf 중재의 상한 포화

conf 척도는 천장에서 압축됩니다. `vt conf = 0.855`면 `+margin(0.15) = 1.005`가
되어 **어떤 후보도 margin 우세가 원리적으로 불가능**해집니다(실기 ses-10 z1:
정답 conf 1.0이 패배). 그래서 중재 문턱을 `min(0.99, rival + margin)`으로
포화시킵니다.

단 두 경우는 포화하지 않습니다.

- `margin ≥ 1.0` — 비활성 센티널이므로, 포화하면 conf ≥ 0.99 후보가 비활성
  설정에서도 중재를 발동해 버립니다.
- `rival conf ≥ CONF_OVERRIDE(0.9)` — 둘 다 천장권이면 conf 차이는 압축 노이즈이고
  득표가 판별자입니다. 8차 ses-4에서 vt 0.96/126표의 정답을 bc 1.0/66표의 반납
  상품이 포화 중재로 뒤집은 실사고 대응입니다.

### ③ 조합만 flat 게이트인 이유

`gate_n`(n-스케일)은 ①(동일 정체성 n개)과 ④(유일-적합)에만 적용하고, ③ 조합의
개수 배분 열거(`_allocations`)는 **의도적으로 flat 게이트**를 유지합니다. 조합은
우연 적합 공간이 조합적으로 커지고, 실사고(#10 메로나 filler)가 조합형이었습니다.

## 5. 설계 결정과 불변식

재설계 시 확정한 설계 결정 D1~D10과 불변식 I1~I17(+I-V)은 **예외 처리가 아니라
구조**로 표현돼 있습니다. 대부분은 실제 사고(오과금·매출 누락)의 재발 방지책입니다.

### 설계 결정 D1~D10

| 결정 | 채택안 | 구현 위치 |
|---|---|---|
| D1 확정 모델 | 인과 배리어(I17), 고정 debounce는 상한 타임아웃으로 강등, 만료 시 에러 세션 | [`ledger/barrier.py`](../crk_model/ledger/barrier.py), [`gateway/state_machine.py`](../crk_model/gateway/state_machine.py) |
| D2 공통 시간축 | 카메라 seq 워터마크 (선택 — 없어도 동작) | `barrier.set_close_watermark`, `TriggerEvent.seq` |
| D3 판정 구조 | Stage/Strategy 분리 + 선언적 순서 + `SensorProfile` 파라미터화 + 전략 텔레메트리 | [`judgment/`](../crk_model/judgment/), [`core/profiles.py`](../crk_model/core/profiles.py) |
| D4 구간화 위치 | ingest 소속, stabilize 후 순서 고정. primary는 BOCPD(2026-07-23 승격), plateau는 롤백 스위치 | [`ingest/loadcell.py`](../crk_model/ingest/loadcell.py), [`ingest/bocpd.py`](../crk_model/ingest/bocpd.py) |
| D5 정산 구조 | 이벤트 소싱 + close-time **단일** 정산기 (구/신 병행 diff는 승격 완료로 은퇴) | [`ledger/settler.py`](../crk_model/ledger/settler.py), [`ledger/journal.py`](../crk_model/ledger/journal.py) |
| D6 프레임 공급 | 모션 게이트 + 손 래치 + keepalive + 냉동 별도 임계 | [`frames/motion_gate.py`](../crk_model/frames/motion_gate.py) |
| D7 조기 종료 | **2026-11-25 제거** (이슈 #22 0805 기본 OFF 강등 후 기능째 제거) → [07. 배제·폐기 기록](07-rejected-and-retired.md) | — |
| D8 배치 | 기본 OFF, 고정 배치 + 패딩, 카메라 분리. **파이프라인의 마이크로배치 루프로 구현** (설계 단계의 `frames/batch.py` 수집기는 2026-07-30 삭제) | [`service/pipeline.py`](../crk_model/service/pipeline.py), [`adapters/yolo_detector.py`](../crk_model/adapters/yolo_detector.py) |
| D9 에러 세션 | 계약 enum, 기본 fail-closed | [`core/policy.py`](../crk_model/core/policy.py), `ledger/settler.py` |
| D10 모듈 경계 | 모듈 경계 = 테스트 경계 | 패키지 구조, `tests/` |

### 불변식 I1~I17

| 불변식 | 내용 | 구현 위치 |
|---|---|---|
| I1 | 처리 실패는 무검출이 아니라 `status="error"` 이벤트 — 조용한 0원 확정 금지 | `service/pipeline.py`(except 절), `ledger/events.py`, `adapters/avi_frames.py` |
| I2 | 빈 allowlist에서 추론 금지 (fail-closed) + `last_valid` 폴백 | [`service/snapshot.py`](../crk_model/service/snapshot.py) |
| I3 | 냉동 개수 게이트(±15g) — **판정·정산 양쪽** 필수. 정산에서 게이트 실패 시 재solve 확정 금지 | `core/profiles.py`, `judgment/strategies.py`, `ledger/settler.py` |
| I4 | conf 하한은 카메라별 투표 결합 **후**에만 — 검출 단계(conf 0.01)에서 자르지 않음 | `perception/detector.py`, `perception/filters.py`, `perception/voting.py` |
| I5 | 품절(`stock_qty=0`)·미검출 후보는 탐색 공간에서 원천 배제 | `judgment/strict.py`, `judgment/strategies.py`(`_product_by_class`) |
| I6 | `enforce_full_delta_match` 라우터 전건 적용 — 부분 설명 과금 금지 | [`judgment/strategies.py`](../crk_model/judgment/strategies.py), `judgment/router.py` |
| I7 | 트리거 멱등 TTL(MD5 zone+경로) + 단일 소비자 큐 | [`ingest/idempotency.py`](../crk_model/ingest/idempotency.py), `service/worker.py` |
| I8 | 모든 판정·정산·배리어 미충족에 기계 판독 가능한 사유 코드(reason/notes/pending) | `core/types.py`, `ledger/settler.py`, `ledger/barrier.py` |
| I9 | 924 시나리오 계약은 게이트 G1에서 인수 (코드가 아니라 검증 항목) | → [06. 검증 보고서](06-verification-report.md) |
| I10 | `InterimSummary`/`FinalizedSettlement` 타입 분리 — 결제 빌더가 잠정 타입을 `TypeError`로 거부 | [`core/types.py`](../crk_model/core/types.py), `gateway/state_machine.py` |
| I11 | 정산 멱등 (`session_id` → 항상 같은 객체) + 확정 후 유입 이벤트는 거부하고 기록 | `ledger/settler.py`, `ledger/events.py` |
| I12 | `count ≤ stock_qty` — 탐색 공간에서 강제 | `judgment/strict.py`, `judgment/strategies.py`, `ledger/settler.py` |
| I13 | 에러 트리거를 안은 세션의 무성 확정 금지 (D9 정책으로만 처리). 저증거 청구 금지도 같은 태도 | `core/policy.py`, `ledger/settler.py`, `judgment/strategies.py` |
| I14 | 반품 정산이 존별 count를 음수로 만들 수 없음 (환수 > 청구 금지) | `ledger/settler.py`(`_Basket.remove_one`) |
| I15 | **폐지** — 2026-11-25 조기 종료 제거로 제한할 대상이 없음 | — |
| I16 | 손 래치 활성 중 프레임 스킵 금지 | [`frames/motion_gate.py`](../crk_model/frames/motion_gate.py), `perception/filters.py` |
| I17 | 세션 확정은 시간이 아니라 인과 배리어 충족으로 | `ledger/barrier.py`, `gateway/state_machine.py`, `service/worker.py` |
| **I-V** | 냉동에서 무게는 정체성을 **선택**할 수 없다 (개수 산정·검증·반증만) — §1 | `judgment/strategies.py`(전략별 precondition) |

## 6. close 정산 4층

### 냉동 취출·반납: 기존 delta + 비전 SKU 연결 (2026-11-13)

취출·반납은 기존 로드셀 분석의 최종 무게 변화로 처리한다. 음수는 취출, 양수는
반납이며 안정화·채널별 게이트·수량 라우터·세그먼트 재시도도 기존 경로를 사용한다.
중간 양수/음수 구간을 별도 행동으로 분해하지 않는다. 예를 들어 +80→−450g은
최종 −370g 취출로 일반 판정에 전달한다. 경계 미통과나 영상 방향 때문에 무게
판정을 미확정으로 바꾸지 않는다.

신규 냉동 반납은 `freezer_return`에 방향별 반납 영상 후보(없으면 전체 영상 후보),
무게 안정 여부와 증거 출처를 남긴다. 정산은 기존 ghost/cross-zone 보정 후 시간순으로
진행하며, 비전 SKU를 먼저 확인한 뒤 해당 SKU의 잔여 취출만 대상으로 수량을 검증한다.
후보는 3표 이상·차순위의 1.5배 이상이어야 한다. 다른 잔여 SKU도 선두의 절반 이상
관측되면 복수 종류 반납 가능성이 있어 보류한다. 여러 상품 ID가 같은 클래스에 매핑돼도 보류한다.

한 종류의 취출은 실제 `abs(delta)/수량`을 기록해 반납 무게와 비교한다. 등록490g,
취출465g, 반납466.7g이면 실제 차이1.7g으로 매칭한다. 여러 종류를 한 번에 취출한
이벤트는 SKU별 측정량을 분리할 수 없어 각 등록 무게를 사용한다. 같은 SKU의 여러 층
잔여 수량을 합쳐 최대12개까지 반납할 수 있으며 냉동 반납 허용오차(±25g,
`FREEZER_RETURN_TOLERANCE_GRAMS`, 2026-11-26 — 같은 상품도 꺼낼 때와 넣을 때 실측이
20~25g 다르다. 취출 판정 허용오차 ±15g은 그대로)에 맞는 수량이 유일해야 한다.
같은 SKU 안에서 동일 층을 우선하고, 다른 층의 앞선 취출도 연결한다. 층간 net 보정과
상품 원장 보호로 최종 재solve가 반납을 다시 추가하거나 다른 SKU로 바꾸지 못하게 한다.

같은 층 반납 보완 (2026-11-25, 로드셀 무게 안정화 판단 이후): 비전이 반납 SKU를
정하지 못했을 때(`missing_identity`·`ambiguous_identity`)는 **같은 층** 잔여 취출 중
실측 무게가 맞는 SKU가 정확히 하나면 그 SKU를 차감한다(`freezer_return_same_floor_weight`).
무게가 맞는 SKU가 둘 이상(같은 무게 SKU)이거나, 영상에 다른 후보만 보였으면 확정하지
않는다. 그래도 안 되면 같은 층의 미청구 취출(무게는 빠졌는데 청구 상품이 없는 취출)과
반납 무게가 count gate(±15g) 안이면 서로 상쇄한다(`freezer_unbilled_take_returned`).
영상 증거 없는 무게 반납도 다른 층 상품을 찾기 전에 이 상쇄를 먼저 본다.

2026-11-30 같은 층 보완 확대(ses-51): 반납 방향 SKU가 `weight_mismatch`로 반박됐어도,
**그 반납 후보들을 제외한 같은 층 잔여 취출** 중 ±25g 안에 맞는 SKU가 하나뿐이고
그 SKU가 이번 트리거 영상에 3표 이상 보였으면 차감한다
(`freezer_return_same_floor_weight:vision=weight_mismatch`, 해당 층 `review`).
반박된 SKU 자체를 다른 측정값으로 다시 매칭하거나 다른 층의 SKU를 이 규칙으로 찾지 않는다.

세션 무게 반납 (2026-11-26): 비전 반납 SKU를 이 세션에서 꺼낸 적 없거나(`no_prior_take`)
1·2위를 가르지 못했으면(`ambiguous_identity`), **모든 층** 잔여 취출 중 반납 무게가 맞는
SKU가 하나뿐이고 그 SKU가 이번 영상에 3표 이상 관측됐을 때만 그 SKU로 차감한다
(`freezer_return_session_weight`). 같은 무게 SKU·개수 갈림, 여러 SKU 조합도 같은 무게를
설명하는 경우, 영상에 없는 SKU는 확정하지 않는다. 무게가 고른 연결이라 반납·출발 층 모두
`review`다.
2026-12-01부터 `weight_mismatch`도 이 세션 연결을 검사하되, 반증된 반납 후보 자체를
재선택하지 않는다. 전체 영상에 관측된 다른 SKU의 유일한 연결만 허용한다.

같은 층·세션 보완 조건을 못 채운 무게 불일치, 안정화 미완료, 영상 정체성 없는 다른 층 반납은
임의 차감하지 않고 notes와 `review`/`partial`로 남긴다. 이 상태가 자동 결제 차단을
뜻하지는 않는다.

2026-11-26 정산 입력 보완 (`ledger/freezer_close_checks.py`, 상품 크기 기준 = 가장 가벼운
등록 상품의 절반):
- 트레이 분리: 한 트리거 안에서 상품 크기 채널 하나는 빠지고 하나는 늘었으면 취출·반납 두
  이벤트로 나눠 정산한다(`freezer_tray_split`).
- 지문 중복 PARTIAL 제거: 다른 층의 무게 검증된 COMPLETE와 같은 클래스·개수·영상 지문인데
  무게가 어떤 개수와도 맞지 않는 PARTIAL은 손에 든 상품의 재청구로 보고 뺀다
  (`freezer_fingerprint_partial_duplicate`, review).
- 개수 복원: 정체성만 보존한 count=1 PARTIAL이 층의 유일한 청구이고 나머지 변화가 50g 미만이면,
  층 최종 무게로 개수 n(≥2)을 다시 센다. 오차는 n×25g 이내여야 한다
  (`freezer_partial_count_from_weight`, PARTIAL 유지).
- 손 떼기 합산: 반납 바로 다음 같은 층의 청구 없는 작은(상품 크기 미만) 감소는 반납 무게에
  합친다(`freezer_return_contact_release`, review).
- 혼합 분해 보완: 취출 이력은 상품 채널 실측으로 기록하고, 반납 SKU가 취출 이력에 없거나 반납
  방향이 없으면 세션 무게 반납과 같은 조건으로 찾는다. 취출 이력에는 COMPLETE 취출과, 청구 상품
  합이 층 순변화를 근접 밴드(2×gate_n, 트리거 near-gate와 같은 폭) 안에서 설명하는 PARTIAL 취출을
  넣는다 — 작은 채널을 빼고 판정해 PARTIAL이 됐어도 층 무게로 확인된 취출이고(2026-11-26
  ses-1-1795681459), 접촉 하중으로 near-gate 청구된 취출도 반납되면 취소될 수 있어야 한다(같은 날
  ses-1-1795682705, 20g 차). 정산 반납 매칭 `_pass_returns`는 원래 모든 취출을 이력에 넣는다. 반납 실측 − 순변화로 구한 취출 무게는
  취출 방향 1위 SKU로 tolerance×2 안이면 인정한다.
- 들고 온 상품: 혼합 분해에서 다른 층 취출을 돌려놓은 반납 SKU는 공유 카메라에 잡힌 "들고 온
  상품"이므로 이 층 취출 후보에서 빼고 나머지 후보로 취출을 판정한다. 남는 후보가 없으면 반납만
  연결하고, 이 층에서 꺼낸 상품은 영상 근거가 없으므로 청구하지 않는다 — 남은 무게는
  `freezer_unbilled_weight_drop` review로 드러난다(2026-11-26, judgment reason
  `freezer_mixed_take:carried_in_unidentified`).
- 혼합 분해의 반납 구간은 마지막 하강 뒤 상승(취출 → 반납)이다. 없으면 반납 방향 SKU의 앞선 취출
  이력과 무게가 직접 맞을 때만 첫 하강 앞 상승(반납 → 취출)을 쓴다. 반납 방향 후보가 없을 때의
  세션 무게 분해는 순변화 크기와 관계없이 상품 크기 하강·상승이 모두 있으면 시도한다.
- 상쇄 움직임: 순변화가 50g 미만이어도 상품 크기 하강·상승이 모두 있으면 트리거 단계에서 영상
  추론을 돌리고(판정은 무청구), 청구가 끝내 없으면 그 층을 `review`로 둔다
  (`freezer_masked_movement`).
- 손에 든 후보를 뺀 취출 재판정: 트레이 1개 취출 판정이 COMPLETE가 아니고, 영상 후보 중 T2 held
  판정(프리롤부터 관측되고 앞부분에서 움직인 트랙, `held_shadow`) 표가 절반 이상인 손에 든 후보가
  있으면, 그 후보를 빼고 share 하한을 다시 계산해 탈락 후보를 되살린 뒤 같은 무게로 1회 재판정한다.
  COMPLETE일 때만 채택한다(`pipeline.carried_take_retry`, judgment reason `carried_retry[...]`,
  정산 note `freezer_carried_retry` → review). held 판정이 꺼져 있으면 동작하지 않는다(2026-11-26).
- 두 트레이에 걸친 상품: 멀티 트레이에서 판정한 트레이가 모두 같은 한 상품을 PARTIAL로 봤고
  그 트레이들이 같은 순간 함께 빠졌으면, 함께 빠진 하강 합으로 1회 재판정해 같은 상품 1개
  COMPLETE일 때만 채택한다(`pipeline.tray_spanning_judgment`, judgment reason
  `multi_tray_spanning[...]`, 정산 note `freezer_tray_spanning` → review). 시작→끝 순변화는 상품
  일부가 로드셀 밖에 걸쳐 있으면 작게 나오므로 쓰지 않는다. 취출 이력 무게도 이 하강 합을 측정값
  후보로 쓴다(`freezer_returns.spanning_drop`, 2026-11-26).
- 작은 채널 판정 제외: 멀티 트레이에서 50g 미만 채널은 상품으로 판정하지 않는다
  (`freezer_small_channel:chN`, 11-18 `4390e7a` 복원).
- 같은 한 상품만 보인 두 트레이: 멀티 트레이의 상품 트레이가 모두 같은 한 상품 C를 PARTIAL로
  봐서 가드 ②(PARTIAL끼리 같은 정체성이면 전부 제외)가 모두 빼고 걸침 재판정도 안 되면, 트레이
  무게가 뒷받침하는 개수만큼 C를 PARTIAL로 청구한다. **영상이 C 하나만 봤을 때만** 쓴다(다른
  후보는 모두 3표 미만이거나 투표 필터에서 탈락). 트레이마다 무게가 C n개의 근접 밴드
  (2×gate_n, 트리거 near-gate와 같은 폭) 안이고, 무게가 C와 확실히 다른(단위무게 차 > 허용오차)
  다른 상품 1개가 그 트레이 무게를 허용오차 안에서 설명하지 않으면 n개로 센다 — 두 트레이에서
  C를 하나씩 꺼냈는데 각각 15~30g 어긋난 경우는 2개고, 무게가 비슷한 다른 상품을 모델이 못 본
  트레이(너겟 500g 옆 오리로스 523g)는 세지 않는다. 무게가 같은 쌍(5·6, 10·11)은 무게로 가를 수
  없어 거부 근거로 쓰지 않는다. 센 트레이가 없으면, 한 트레이라도 C 1개 무게(허용오차 포함)만큼
  빠졌을 때만 1개다. C가 손에 든 후보(held 다수)이거나 어느 트레이도
  밴드 안이 아니고 C 1개만큼도 빠지지 않았으면 쓰지 않는다 — 가드 ②가 막는 대칭 오염 모양이다
  (`pipeline.tray_shared_identity_judgment`, judgment reason
  `multi_tray_shared_identity[...]:unexplained=Xg`, 정산 note `freezer_tray_shared_identity`,
  존 상태 partial, 2026-11-26). 무게가 맞는 두 트레이는 원래대로 트레이별 COMPLETE 합산이다.
- 다른 층에서 이 트리거가 열린 동안 꺼낸 상품: carried-over 억제(앞서 청구된 상품이 무게가 어떤
  개수로도 맞지 않는 PARTIAL로 다시 청구되면 뺀다)의 "다른 층에서 온 상품" 지문은 head_votes ≥ 5
  외에, 앞서 그 상품을 청구한 다른 층의 무게 하강이 이 트리거가 열린 동안(ts ~ 마지막 변화) 끝난
  경우도 인정한다. 층끼리 같은 로드셀 시계라 영상-무게 시각 맞춤이 필요 없다. 이 층 하강이 C 1개보다
  상품 크기(100g) 이상 가벼울 때만 쓴다 — 두 층에서 C를 하나씩 꺼낸 진짜 취출은 무게가 C에
  가깝거나(덜 읽혀도) C + 다른 상품으로 더 무거우므로 지우지 않는다. 이 층 하강이 상품 크기
  미만이거나, 상품 크기 이상 올라간 구간이 있거나(혼합), 출처 층 청구가 그 층 무게와 맞지 않아도
  쓰지 않는다(`freezer_carried_over_suppressed:...:lifted_during_trigger` → review, 2026-11-26).
- 다음 층으로 들려 나간 상품(carried-out): 냉동 취출 이벤트 E에서 상품 C가 첫 프레임에는 손에
  없었고(head_votes < 5) 취출 방향 후보(3표 이상)이며, E 뒤 C가 처음 보인 다른 층에서 첫 프레임부터
  손에 있었으면(head_votes ≥ 5) C는 E 층에서 꺼낸 것이다(`ledger/freezer_carried_out.py`, 2026-11-26).
  두 곳에 쓴다. ① 유령 예외: C가 E 층 밖에서 보인 곳이 전부 그 뒤의 손에 든 모습이면 E 층 CLOSE
  재solve(콤보·한 종 교체)에서 C를 유령으로 빼지 않는다(`freezer_carried_out_not_ghost:classC`).
  ② 정체성 교체: E가 D 1개로 청구됐고, 들려 나간 상품이 D가 아닌 C 하나뿐이며, D는 다음 층에 들려 간
  흔적이 없고, C가 세션 어디에도 청구되지 않았고, C 표 ≥ D 표이고, 꺼낸 무게가 C의 근접 밴드
  (2×count gate) 안이면 C 1개 PARTIAL로 바꾼다(`freezer_carried_out_identity:billed=classD:adopted=classC`,
  존 상태 partial). 반납 정산 전에 바꾸고, 바꾼 층은 CLOSE 재solve가 무게 스냅으로 되돌리지 않게
  보존한다. 무게는 거부권만 쓴다 — 같은 무게대 쌍(93/94, 95/99)의 정체성은 영상이 정한다.

2026-11-30 영상 근거 없는 다개 청구 차단(ses-33·41): 냉동 취출 이벤트에 취출 방향 후보가
3표 이상 있고, 청구 SKU C가 그 방향 후보에도 없고 최다 득표 후보도 아니면 C×n(n≥2)을
정산 입력에서 뺀다(`freezer_multi_count_unsupported:classCxN:trigger_ts=...`). 방향 기록이
없는 구 이벤트, 취출 방향에 보인 SKU, 최다 득표 SKU(동률 포함), 1개 청구는 유지한다.
반납 매칭 직전에 적용하므로 빠진 청구가 취출 이력에 남지 않는다. 남는 품목은 PARTIAL,
품목이 없으면 NO_DETECTION이며 원본 이벤트·무게·비전 후보는 보존한다. 바뀐 층은 마지막
CLOSE 재solve에서도 보존해, 무게 조합이 제거한 ×n을 다시 만들지 못하게 한다.
앞선 반납 매칭·순변화 차감은 그대로 적용한다.

청구 없이 빠진 무게: 냉동 층에 50g(`min_trigger_delta_grams`) 이상 빠졌는데 청구 상품이
없는 판정(상품 없는 PARTIAL·NO_DETECTION)이 있고, 반납·층간 이동을 반영한 층 순변화가
청구 무게보다 50g 이상 더 빠졌으면 그 층을 `review`로 올린다
(`freezer_unbilled_weight_drop:unexplained=Xg`). 50g 미만이거나 같은 층 반납으로
상쇄되면 무시한다.

앞서 추가한 방향별 행동 판정과 순변화 0 왕복 분리를 제거했다. plateau/BOCPD 모두
기존 분석으로 복원했고, 저무게 스킵도 냉동에 동일하게 적용한다. 순무게가 같은
다른 SKU 교환은 이 변경에서도 별도 분석하지 않는다. 한 번에 여러 종류를 반납한
상황은 개별 SKU 수량을 추측하지 않고 검토로 남길 수 있다.

2026-11-30 비전 우세 상품·개수 보존(`ledger/freezer_vision_identity.py`): 안정된 큰 음수
채널 하나, 안정 끝점 일치, 영상 단독 1위·취출 방향 3표 이상, carried-in 아님, 재고와
기존 `combo_min_conf`를 만족해야 한다. 다른 SKU 하나의 다개 청구보다 개수가 적고,
그 개수 가설이 기본 개수 게이트 밖이지만 **개당 2×count gate**의 누적 폭 안이면
PARTIAL로 보존한다(`freezer_vision_count_preserved`). 기존 COMPLETE 게이트
`gate + slack×(n−1)`와 구 near-gate의 폭을 전역으로 넓히지 않는다. 이 새 PARTIAL
보존의 폭은 n개일 때 `2×gate×n`이므로 복수 포장의 개당 편차를 합산한다.

두 층 영상의 두 SKU `take_order`가 같고, 무게 하강 구간이 앞뒤로 분리되고, 두 SKU
단위무게 차가 기본 gate 이내면 앞의 한 개·뒤의 다개를 관측 순서로 함께 검증한다
(`freezer_shared_take_order`). 두 영상에서 두 SKU 모두 전체 후보 자격과 취출 방향
3표 이상이어야 하고, 각 채널이 해당 상품 개수의 `2×gate×n` 안이어야 한다.
뒤의 개수는 기존 청구 개수와 같아야 하며, 원래 청구 종류도 이 두 종류 안이어야 한다.
특정 복구 전략을 먼저 거쳐야 한다는 종전 조건은 16:56 재시험 후 제거했다.
가능한 대응이 여럿이거나, 같은 층의 다른 유의한 동작이 이 구간 이전/도중에 있거나,
하강 뒤에 상품 크기 상승이 섞이면 적용하지 않는다. 이후 반납은 기존 정산이 처리한다.
프레임 번호를 무게 시각으로 환산하지 않는다.
이 두 보정은 교차존 정산 전에 적용하며, 반납·net 상쇄 뒤 마지막 재solve에서만 층을
보호한다. PARTIAL도 청구에 포함된다.

16:56 재시험의 단일 채널 다종 취출은 `recover_take_supported_combo()`로 보완한다.
한 층만 크게 변했고 안정된 음수 상품 채널 하나에 기존 한 SKU ×N(N≥2)이 있으나
그 청구가 채널·안정 끝점 모두의 기본 개수 게이트를 실패할 때만 확인한다.
자격을 갖춘 두 종류 모두 취출 방향 3표 이상이어야 하며, 전체 득표 1위도 그 안에
있어야 한다. 같은 SKU 여러 개를 포함한 수량 해가 두 측정값 중 어느 쪽에서라도
둘 이상 나오면 거부하고, 유일한 두 종류 조합이 두 측정값 모두를 설명하면 PARTIAL이다.
기존 청구가 안정 채널에서 맞으면 이 규칙은 바꾸지 않는다.

이미 맞힌 near-gate PARTIAL의 마감 교체는 `channel_supported_partial()`로 막는다.
그 층의 유일한 청구가 전체 영상 단독 1위이며 취출 방향 자격 후보도 그 상품 하나이고,
안정 채널이 공통 near-gate 폭 `NEAR_FACTOR×(gate+slack×(n−1))`으로 수량을 설명해야 한다
(`NEAR_FACTOR` 기본값 2).
다른 이벤트는 저무게 스킵뿐이어야 하며, 조건이 맞으면 마지막 재solve에서 유지한다.
별도 취출·반납이나 층간 무게 조정이 있는 층을 이 규칙으로 통째로 보호하지 않는다.

2026-12-01 취출 구간 보존: 냉동은 원래 트랙의 이동 구간과 그 안의 confidence 통과 관측
2회 이상을 `freezer_movement.take_windows`에 저장한다. held/정지 트랙을 제외하며 경계
통과 조건을 유지하는 반납 후보와 구분한다. 이 구간 또는 기존 취출 방향 3표 이상이
지지한 종류는 전체 영상 `share` 탈락만 해제한다. 최소 관측·confidence·변위 조건은 유지한다.

혼합 동작 분해 뒤 `resolve_take_windows()`가 안정 음수 채널 둘 이상을 함께 검증한다.
같은 카메라의 분리된 구간에서 확보한 종류를 우선 설명하고, 수량은 기존 게이트와
층 합계로 확인한다. 동일 수준의 배정이 여러 개면 보류한다. 전부 미청구가 된 충돌은
해당 층 첫 큰 동작의 확실한 영상 1위만 1개 남길 수 있으며, 미설명 무게를 PARTIAL/노트로
남긴다. 다른 종류가 남은 트레이 무게를 한 SKU 수량 증가로 채우지 않는다. 새 배정은
시간순 반납 차감 뒤 최종 종류 재교체에서만 보존한다. 프레임 수는 상품 개수가 아니다.

새 구간이 있는 한 묶음의 전량 반납은 같은 층에서만 보완한다. 앞선 큰 동작이 그 취출
하나뿐이고, 모든 알려진 종류가 반납 영상에 있으며, 남은 수량이 그대로여야 한다.
취출·반납 각각 분석값과 안정 시작/끝 차이가 25g 이내로 일치하고, 두 동작 간에도
분석값끼리와 안정값끼리 총량 복원이 확인돼야 한다. 중간 동작·부분 차감·기준점 누락·다른 층·다중
묶음에는 적용하지 않는다. 자세한 실측·미해결 항목은 `yoona.md#freezer-review-20261201` 참조.

12-01 동시 취출 추가 보완: `TakePair`는 같은 카메라·같은 프레임의 서로 분리된 두 종류
박스가 취출 구간에서 2회 이상 관측된 근거다. 시간상 겹친 구간도 별개 종류로 검증하지만
박스/프레임 수를 수량으로 세지 않는다. `freezer_episode.py`는 첫 취출 전의 작은 양수 하중과
뒤 감소, 같은 층의 연속 미청구 감소를 정산용 복사본에서 합계 보존하며 연결한다.
이미 다른 층에 배정한 동일 관측을 재사용하지 않고 수량 해가 유일할 때 PARTIAL로 복원한다.
첫 양수 이벤트에서 탐색을 끝내지 않는다. 같은 층 증가·다른 층 반납 가능 동작·기존 청구·
분리된 영상 창을 경계로 앞뒤 미청구 감소를 각각 검사한다. 중간 반납을 가로질러 취출을
마지막 시각으로 옮기지 않으므로 이후 같은 층/다른 층 반납 매칭은 원래 순서대로 진행된다.
마지막 재solve는 보호한 보정 이벤트와 세션의 마지막 반납 가능 동작이 끝난 뒤의 독립
취출을 별도 basket/net으로 검토한다. 앞선 보호 수량은 그대로 더하고, 앞선 같은 층 영상
후보·반납 무게는 재사용하지 않는다. 시간/양수 채널이 겹치거나 합산 재고 한도를 넘으면
이 분리를 적용하지 않는다. 반납을 포함한 임의의 과거 구간 전체를 다시 푸는 규칙은 아니다.
분리된 양수 트레이의 하중 해소는 이전 취출·반납 방향·가능한 반납 무게가 없고, 다음 감소의
새 후보가 기본 게이트에 유일하게 맞는 경우로 제한한다. 복구한 동시 묶음의 전량 반납은
해당 묶음의 검증된 등록 합계와 반납 분석값·안정값으로 확인한다. 새 이동 근거가 있는
near-gate 다개 청구의 중복 억제는 개수가 달라도 확인하되, 기본 게이트를 통과한 별도 취출은
유지한다. 근거와 미해결 분류 문제는 `yoona.md#freezer-simultaneous-20261201` 참조.

12-01 반납 안정화 대기 보완: 한 양수 채널이 불안정하다고 다른 채널의 확정된 취출까지
지우지 않는다. ingest의 `delta_weight`·`events`·`segments`에는 확인된 채널만 들어가고,
대기 양수는 `pending_returns`, 대기량을 포함한 관측 합은 `observed_delta_weight`에 남긴다.
따라서 −200g 취출 + 불안정한 +200g 반납 시작은 정산 delta −200g이며 비전은 실행된다.
후속 창이 +200g을 확인하면 그때 반영한다. 반납 대기를 임의로 확정하지 않는다.

`reconcile_pending_weights()`는 다른 CLOSE 보정 전에 실행한다. 같은 세션·층·물리
채널의 원시 샘플 시각과 값이 일치하고, 변화 구간·변화량도 같은 앞부분만 1회 계산한다.
긴 후속 창에 추가 취출이 있으면 뒤 구간은 유지하고 기존 라우터로 다시 판단한다.
후속 창이 이미 반납 후 기준값에서 시작했으면, 앞 창의 단일 증가 관측과 공유 샘플,
실제 후속 안정 지속을 모두 확인한 경우에만 누락 증가분을 복원한다. 증거가 없거나
영점/값 충돌이 있으면 복원하지 않고 `pending_return_unresolved` 및 review를 남긴다.
이 규칙은 새 대기 시간을 만들지 않으며, 트리거 도착 개수를 예상하지 않는다.

`loadcell_evidence`는 확인 채널·대기 채널·원시 샘플·관측 합계·안정화 시간 설정을
저널과 YAML에 보존한다. 기존 기록에 이 필드가 없으면 기존 정산을 유지한다.
보고용 층 `weight_delta`도 대기 제외·중복 관측 제거를 반영한 측정 합계이며, 원본
트리거와 그 관측 값은 수정하지 않는다. 해당 층은 review로 표시한다.

12-01 전량 반납 보완: `fold_same_floor_round_trips()`는 초기 하중·교차층 보정과 트레이
분해 전에 원본 구간을 검사한다. 같은 층의 앞선 미해결 동작이 없는 취출과, 그 뒤 양수
반납들에 한정한다. 취출 구간 3표·3관측 이상인 신규 후보와 반납 방향 3표 이상 후보가
겹치고, 채널 집합·안정값·관측 시간이 이어져야 한다. 단순히 총무게가 0이라는 이유로
취소하지 않는다. 다른 층에서 중간 동작이 있거나, 반환 구간의 큰 음수 채널/새 취출
후보, 다른 상품만 관측된 반납, 불안정·단절된 샘플은 기존 처리를 유지한다.

취출부터 마지막 반납까지 BOCPD 합, 안정 변화량 합, 처음/마지막 채널 중앙값의 층
합계가 각각 기존 반납 허용오차(냉동 25g) 안에서 복원되고, 세 측정도 count gate 안에서
일치해야 한다. 같은 층 안에서 다른 트레이에 놓는 반납은 허용한다. 분리된 두 종류의
취출이 확인됐거나 여러 종류가 청구됐으면 그 종류 모두 반납 영상에 관측돼야 한다.
부분 반납만으로는 적용하지 않으며 연속 반납으로 전량 복원된 때에만 적용한다.

확인된 구간은 정산 복사본에서만 상품을 비우고 마지막 이벤트에 부호 있는 합산 잔차를
남긴다. 원본 로그·판정·보고용 층 무게는 그대로이며 `freezer_same_floor_round_trip`
노트와 review 상태로 보정 근거를 남긴다. 기존 취출 SKU를 다시 맞히는 기능은 아니다.
보호는 해당 구간까지이며 뒤 독립 취출/반납은 기존 원장으로 처리한다. 이 때문에 이미
잘못 붙은 SKU의 단위무게나 트레이 분해 결과가 전량 반납을 막지 않는다. 다른 층 반납과
구 관측 형식은 기존 정책을 따른다. 상세는 `yoona.md#freezer-full-return-20261201` 참조.

12-01 부분 반납 보완(`yoona.md#freezer-partial-return-20261201`): 기존 취출·반납 원장을
유지하며 아래 증거가 있는 경우에만 정산 복사본을 보완한다.

- 병합 트리거의 마지막 하강 뒤 안정된 증가량과 물리 채널별 감소량을 함께 검증한다.
  여러 종류의 취출 배정과 일부 반납 배정이 모두 유일할 때만 취출/반납으로 분리한다.
  순변화에 붙인 COMPLETE만으로 구간 안의 반납을 무시하지 않는다. 분해 전후 무게 합은 같다.
- 취출 방향·구간이 지지하지 않는 다개 청구는 후속 반납 후보가 앞 영상에도 있고,
  남는 신규 취출 후보와의 조합이 분석값·안정값 모두에 유일하게 맞을 때만 복구한다.
  기존 다개 보존의 취출 구간 2표 기준을 존중해 이미 지지된 청구는 재분해하지 않는다.
- `weight_mismatch`도 다른 층 반납 연결에 포함한다. 실패한 방향 SKU는 제외하고, 영상에
  실제 관측된 다른 SKU가 잔여 취출 실측에 유일하게 맞아야 한다. 다른 SKU나 복수 종류
  조합도 설명 가능하면 보류한다. 해당 반납과 출발 층에 review를 남긴다.
- 작은 선행 하중 뒤 하강, 단독 우세 신규 취출 후보, 후속 반납의 같은 후보/실측이
  모두 연결되면 1개 취출의 종류를 교정한다. 이미 들고 있던 후보가 새 취출에 재배정된
  경우도 새 이동 구간과 유일한 근접 무게를 확인하며 수량은 늘리지 않는다.
- 첫 증가·취출·반납 사이 다른 트레이의 검증된 취출이 있어도, 같은 층 원시 관측의
  공유 시각/값이 정확히 연결되고 큰 변화 채널이 분리되면 왕복만 상쇄할 수 있다.
  시작 2샘플·끝 3샘플의 폭을 확인하고, 왕복 분석 합과 독립 취출을 제외한 실제
  처음/끝 합이 모두 반납 허용오차 안이어야 한다. 시작 안정 구간을 임의로 연장하지
  않고 review로 남긴다. 완료된 왕복 뒤 별도 취출·반납은 그대로 처리한다.

증거 부족, 대기 반납, 여러 가능한 조합, 원시 샘플 불연속은 기존 경로를 유지한다.
추가 대기·재추론·상품 번호별 예외는 없다. `loadcell_evidence`가 없는 과거 저장 이벤트는
원시 채널 분석이 필요한 두 분해 규칙을 적용하지 않는다.

12-01 오후 채널 연속성 보완: `freezer_movement.channel_weights`는 물리 채널 번호,
분석 변화량(비활성 채널은 0), 시작/종료 중앙값·흔들림 폭·안정 샘플 시각을 보존한다.
`fold_channel_load()`는 기존 초기 하중·교차층 처리 전에, 첫 작은 양수 하중과 바로 다음
같은 층 감소를 검사한다. 앞 종료 안정 구간과 뒤 시작 안정 구간이 실제 샘플 시각으로
겹치거나, 수집 공백이 기존 `CrossZonePenaltyConfig.replay_s`(기본 4초) 이하여야 한다.
두 경우 모두 같은 물리 채널의 값이 안정성 기준 안에서 이어져야 한다. 이 시간은 보존된
자료의 연결 상한이며 정산 대기 시간이 아니다. 원본 이벤트와 정산 복사본의 층 합계를 보존한다.

앞선 취출(다른 층/미청구 포함), 같은 층의 앞선 증가, 명시적 반납 방향, 이미 검증된 첫
취출은 계속 보호한다. 다른 층의 초기 증가들은 각자 채널 연결·상품·수량 검증을 마친
경우에만 함께 보정한다. 중간 반납 가능 동작이나 연결에 실패한 증가를 가로질러야 하는
제안은 철회하며, 그 제안에 의존하는 다른 층도 철회한다. 한 층만 먼저 바꾸는 순서에
따라 결과가 달라지지 않는다. 층 합계가 음수여도 별도 채널의 의미 있는 양수는 반납
가능 경계다.

보조 채널이 최소 트리거 변화량(냉동 50g) 미만이면 별도 상품 수량으로 세지 않지만,
부호를 포함한 무게는 층 합계에 남긴다. 초기 하중에 의미 있는 음수 채널이 없으면
초기 순증가량으로 반납 무게·반 개 상한을 검사하고, 의미 있는 음수가 있으면 양수 채널을
별도로 검사한다. 등록 상품 반납 허용오차(25g)에 맞는 증가량은 흡수하지 않는다.
보정 후 기존 라우터가 선택한 **한 종류**에 후속 취출 구간 2표·3관측 이상, 전체 후보
3표 이상, carried-in 아님이 확인돼야 한다. 초기 하중은 선택 상품 반 개 미만이어야 한다.
수량으로 설명할 채널들의 개수 합과 층 전체 무게가 공통 near 게이트를 각각 통과해야
하며, 남은 작은 채널들의 절댓값 합도 최소 트리거 변화량 미만이어야 한다.
이는 모든 연속 동작을 합치거나 다품종을 단일 종류로 압축하는 일반 규칙이 아니다.

성공한 구간은 `freezer_channel_load_adjusted` PARTIAL로 남기고 기존 교차층·반납 검증을
진행한다. 마지막 재solve에서는 보정 구간까지만 보호하며 후속 독립 취출은 기존 정책을
따른다. 구 저널에 채널 근거가 없으면 이 새 경로를 적용하지 않는다. 추가 GPU 추론이나
마감 대기는 없다. 검토한 연결을 거절하면 `freezer_channel_load_rejected`에 이유를 남긴다.
실측 ses-8·9는 `yoona.md#freezer-channel-load-20261201`, 후속 ses-4 재실패와 보완 결과는
`yoona.md#freezer-channel-load-repeat-20261201` 참조.

두 트레이의 `vision_first_identity_partial` 정체성 충돌로 비청구가 된 경우에는 혼합
이동 분해 뒤 `recover_unassigned_trays()`로 층 합산을 확인한다. 한 층만 크게 변한
세션에서 안정된 두 음수 채널과 층 합계가 일치하고, 전체 영상 3표 이상 후보가 정확히
두 종류여야 한다. 두 후보 모두 재고·confidence·carried-in 조건을 만족하고 적어도
한 종류에 취출 방향 3표 이상이 있어야 한다. 같은 SKU만 여러 개인 대안을 포함해
재고 범위의 모든 수량 조합을 기존 `gate + slack×(n−1)`로 비교한다. 두 종류를 포함한
해가 유일할 때만 `freezer_multi_tray_zone_resolved` PARTIAL로 복구하고 마지막
재solve에서 보호한다. SKU별 트레이 배정·후보당 한 개 가정은 하지 않는다. 적합 해
없음·복수 해·안정 끝점 누락은 사유를 남기고 비청구를 유지한다. 실제 ses-5는 안정
채널 기록이 없고 기존 등록무게 합계 1470g과 감소량 1787.5g도 맞지 않아 복구되지 않는다.

아카이브는 `trace.active_products`(당시 등록무게·재고), `trace.loadcell_samples`
(원본 시각·채널 값), `trace.channel_weight_events`(채널 번호가 붙은 변화 구간)를
함께 남긴다. 시작 무게 폭이 프로파일 기준을 넘으면
`freezer_weight_baseline_unstable:chN`을, 두 트레이 PARTIAL의 정체성 충돌로 모두
제외되면 `freezer_multi_tray_identity_collision`을 진단에 남긴다.

2026-11-12 무렵 저장된 구 행동별 정산(`freezer_actions`) 저널/아카이브도 계속 읽지만,
그 키는 무시하고 일반 순 무게 경로로 재생한다(전용 SKU별 차감·보호 경로는 2026-11-25
제거 — 재생 결과가 당시 확정과 다를 수 있다). `freezer_return` 없는 구 기록도 기존 무게
매칭을 유지한다. 기존 YAML을 읽는 것만으로 과거 정산을 변경하지 않는다.

문이 닫히면 `CloseSettler.settle()`이 세션 전체 이벤트를 **한 번에** 재해석합니다.
트리거별 판정은 손대지 않고(잠정 결과는 그대로
남습니다) 확정 입력만 보정합니다 — I10 정합.

```mermaid
flowchart TD
    EVS["세션 전체 TriggerEvent 목록"] --> IDEM{"session_id 멱등 캐시<br/>(I11)"}
    IDEM -- hit --> CACHED["같은 FinalizedSettlement 반환"]
    IDEM -- miss --> OKF["ok 이벤트 선별<br/>(status=ok ∧ judgment≠ERROR)"]

    OKF --> VPI["냉동 비전 정체성·개수 PARTIAL 보존<br/>공유 취출 순서의 유일 대응"]
    VPI --> P0A["⓪-a 세션 고스트 원장<br/>ghost_ledger.py · 기본 shadow"]
    P0A --> P0B["⓪-b 교차존 비전 오염 페널티<br/>cross_zone.py · 기본 ON"]

    P0B --> P1["① 동존 즉시<br/>removal → 판정 품목 축적<br/>return(+delta) → 무게 매칭 차감"]
    P1 -- "매칭 실패" --> UNM["unmatched 목록"]
    P1 --> P2["② net-delta 교정<br/>basket 무게 − max(0,−net) = excess<br/>excess > tol이면 최근접 1개씩 감산"]
    UNM --> P2
    P2 --> P3["③ 교차존 반품<br/>미매칭 반품을 타 존 장바구니와 매칭"]
    P3 --> P4["④ freezer net 재solve<br/>부호있는 net으로 개수 재확정<br/>gate_n(I3) 실패 시 증분 유지"]

    P4 --> ZAG["존별 집계<br/>weight_delta · trigger_count · notes"]
    ZAG --> ERR{"에러 존 존재? (I13)"}
    ERR -- "BLOCK_PAYMENT (기본)" --> BLK["blocked=true<br/>error_trigger_present:zones=..."]
    ERR -- "FINALIZE_ERROR_FREE_ZONES<br/>(Node 합의 시)" --> EXC["에러 존 제외 + notes 기록"]
    ERR -- 없음 --> OUT
    BLK --> OUT
    EXC --> OUT
    OUT["FinalizedSettlement<br/>count ≥ 0 (I14) · notes 사유 코드 (I8) · 멱등 캐시 (I11)"]
```

| 층 | 하는 일 | 실패하면 | 실패 방향이 안전한 이유 |
|---|---|---|---|
| ⓪ 2차 패스 | 세션 스코프 증거로 판정 입력을 강등·재판정 (§8) | 재판정이 COMPLETE가 아니면 **원 판정 유지** | "보정하려다 더 나빠지는" 경로를 구조적으로 차단. 페널티 후에도 오염 후보가 이기면 그대로 인정 |
| ① 동존 즉시 | ts 순으로 removal 품목 축적, 반품(+delta)은 단일 무게 → 2개 조합 순으로 매칭 차감 | 차감 없이 `unmatched`로 이월 | 무게가 안 맞는데 아무 상품이나 차감하면 **매출이 사라집니다**. 이월된 반품은 ②·③이 다시 처리 |
| ② net-delta 교정 | 존 청구 합계가 로드셀 순변화보다 무거우면 최근접 상품을 1개씩 감산 (`net_delta_correction`) | 감산 후보 없으면 중단 | 감산 대상을 `unit_weight ≤ excess + tol`로 제한 — 초과분보다 무거운 품목을 지워 과소 청구로 넘어가지 않습니다 |
| ③ 교차존 반품 | 미매칭 반품을 **다른 존** 장바구니와 매칭 (존 착오 반납) | `unmatched_return:zone{N}:{+X.Xg}` note만 남김 | 임의 차감 대신 근거를 남깁니다. **4층 중 유일하게 실패가 과청구 잔여 위험**이므로 이 note는 운영 확인 대상입니다 |
| ④ freezer net 재solve | 냉동 존을 close 시점 순변화로 재해석 — 단일 종 ×N 스냅, 콤보 중재(§7) | `gate_n` 실패 → `freezer_close_gate_failed:keep_incremental`, 2품목 이상 → `freezer_close_multi_kind:keep_incremental` | 증분(트리거별) 판정 결과를 유지합니다. 다품목 조합 재solve를 아예 금지해 "178g 사건"형 무게 기반 오식별을 원천 차단 |

④의 세부 분기:

- `net ≥ −gate` (순변화 사실상 0, 전량 반품 포함) → 청구 클리어
  (`freezer_close_resolve:zone{N}:net~0->clear`).
- 단일 종이면 `count = round(−net / unit_weight)`를 계산하고
  `1 ≤ count ≤ stock_qty` (I12) ∧ 잔차 ≤ `gate_n(count)` (I3)일 때만 스냅 확정
  (`freezer_close_resolve:zone{N}:{상품ID}={n}`). 이것이 **정상 경로**입니다 —
  증분 합보다 net이 정확합니다.
- 스냅과 2종 조합이 모두 실패하면 마지막으로 다른 한 종 교체를 봅니다
  (`_single_species_swap`, `freezer_close_resolve_swap`). 교체 후보의 실존 증거 하한
  (`combo_min_vote_ratio` 득표율 또는 `combo_min_conf`)은 **원래 판정 클래스를 포함한 풀**
  기준으로 잽니다. 원래 클래스를 먼저 빼면, 약한 후보가 남은 풀 1위가 되어 무게만으로
  교체됩니다(2026-11-26 ses-1-1795676588: 용가리 29표·conf 1.0 → 핫도그 8표·conf 0.31).
- 상품 채널로 확인된 COMPLETE 보호(2026-11-30, ses-60): 스냅 게이트가 실패했어도
  그 층의 유일한 청구가 COMPLETE(refit·near_gate 제외)이고, 안정된 채널 증거에서
  50g 이상 채널이 하나뿐이며 그 하강 무게가 청구와 `gate_n` 안에서 맞고,
  나머지 트리거가 전부 `below_min_weight_change`이고 층간 반납 보정이 없으면
  콤보·다른 한 종 교체 전에 증분 판정을 유지한다(`freezer_close_channel_verified:keep=...`).
  기존 `freezer_close_gate_failed:zoneN:keep_incremental`도 남긴다. 모든 delta는 층 순변화에
  그대로 포함하며, 저무게 트리거를 순변화에서 통째로 빼지 않는다.
- 존 2품목 이상은 재solve하지 않습니다.

정산 층의 tolerance·게이트는 전부 존 프로파일에서 옵니다. 존이 `profiles` 맵에
없으면 `default_profile`(기기 단위 `MODEL__MACHINE__CABINET_TYPE`)로 폴백합니다 —
판정과 정산의 단일 소스 원칙을 지키기 위해 `ModelService`가 주입합니다.

두 가지 알려진 근사가 있습니다.

- `_notes_for_zone`은 note 문자열의 `zone{N}:` / `zone{N}->` 패턴으로 존을 귀속시키는
  **근사 매칭**입니다. `cross_zone_return`은 origin 존 표기가 앞에 오므로 origin
  쪽에만 귀속됩니다(도착 존 완전 매칭은 하지 않습니다).
- `interim_summary()`(폴링 응답)는 **① 동존 층만** 반영합니다. 결제로 전달할 수
  없는 타입(I10)인 이유가 여기 있습니다.

note 코드 해석표는 [05. 운영·진단 가이드](05-operations.md)에 있습니다.

## 7. freezer close 콤보 중재와 5중 가드

**왜 콤보 중재가 있는가.** 무게 잔차만으로는 게이트 안에서 동률인 두 가설을 가를
수 없습니다 — "단일 종 ×N" vs "2종 조합". 2026-07-23부터 7회 반복된 실사고가
`3 + 44` 취출을 `44×4` 스냅으로 확정한 앨리어싱이었습니다. 이때의 선택권은
무게가 아니라 vision입니다("무게=거부권, 선택=vision" — §1과 같은 원칙).

`_vision_combo`의 선택 기준 순서가 이 기제의 존재 이유를 그대로 보여줍니다.

```
① 커버한 표 합 최대 → ② 트리거 증분과의 개수 편차 최소 → ③ 잔차 최소 → ④ 총 개수 최소
```

잔차를 1순위로 두지 않습니다. 게이트 안이라면 무게는 이미 거부권을 행사하지 않은
것이고, `3+44`(잔차 8.5) vs `44×4`(잔차 0)의 선택은 c3의 실존 표와 판정 증거가
해야 합니다. 콤보 탐색은 `count ≥ 2` 스냅이거나 게이트 실패(`snap_ok=False`)일 때만
시도합니다 — N=1 정상 스냅은 탐색 대상이 아닙니다.

**그런데 콤보가 정답을 뒤집었습니다.** 2026-07-27 12~14차 배치에서 판정층이 맞춘
존을 콤보 재solve가 반대로 뒤집는 사고가 **연속 6건** 났습니다
(출처: `docs/devdoc/fix_logs.md` "2026-07-27 12~14차 배치").

| 배치 | 세션 | 뒤집힌 결과 |
|---|---|---|
| 12차 | ses-11 | `13x2` → `13x1+24x1` |
| 12차 | ses-3 | `3x4` → `3x3+30x3` |
| 12차 | ses-5 | z1 / z3 |
| 13차 | ses-20 | `23x4` → `13x1+23x3` |
| 14차 | ses-1 | `3x4` → `3x3+30x3` |
| 14차 | ses-2 | `13x4` → `13x3+24x1` |

원인은 콤보 재료가 될 소수 클래스의 자격 요건이 **"표 3개 이상"**(`_COMBO_VOTE_FLOOR`)
하나뿐이었다는 것입니다. 그 문턱은 ① 오분류 플리커(7~9표), ② 멀티존 공유 영상으로
유입된 타존 표, ③ 판정층이 이미 명시적으로 기각한 클래스를 전부 통과시킵니다.
게다가 정산은 판정보다 **적은 정보**(무게 산수)만 보는데도 잔차가 몇 g 작다는
이유로 판정을 덮을 수 있었습니다(13차 ses-20: 잔차 2g vs 스냅 11g).

### 5중 가드

| # | 가드 | 판정 기준 | env |
|---|---|---|---|
| ① | **실존 증거 하한** (12차) | top 대비 득표율 ≥ 0.5 **또는** conf ≥ 0.8 — "많이 보였거나 확실하게 보였거나". 제외 사유 `low_evidence` | `MODEL__CLOSE__COMBO_MIN_VOTE_RATIO` / `..._MIN_CONF` |
| ② | **교차존 설명 제외** (12차) | 다른 존의 **무게 뒷받침 과금**이 이미 설명한 클래스는 재료 금지 (동시 멀티존 취출의 공유 영상 표 유입 차단). 사유 `other_zone_backed` | `MODEL__CLOSE__COMBO_SESSION_GUARD` |
| ③ | **고스트 제외** (12차) | `ghost_ledger`가 유령으로 검출한 클래스 금지. 사유 `ghost` | 같음 |
| ④ | **판정 기각 존중** (13차 → 14차 일반화) | 이 존의 COMPLETE 과금 클래스보다 **표가 많거나 같은 미과금 클래스는 전부 판정의 명시적 기각**으로 간주. 콤보가 추가할 수 있는 건 과금 클래스보다 표가 적은 진짜 소수 클래스뿐. 사유 `rejected_by_judgment` | 같음 |
| ⑤ | **확신 스냅 보호** (14차) | 게이트 **안** 스냅을 콤보가 뒤집으려면 존 판정(COMPLETE) conf < 0.92. 오버라이드 오답 6건은 전부 conf 0.96~1.0, 보호 케이스는 0.90/0.72 | `MODEL__CLOSE__COMBO_OVERRIDE_MAX_CONF` (>1로 비활성) |

콤보 자체를 끄는 스위치는 `MODEL__CLOSE__VISION_COMBO=0`입니다.

세부 규칙 세 가지를 짚어둡니다.

- ④의 판단 기준은 **제외 적용 전** 원본 풀의 득표 1위입니다 — "판정이 무엇을
  보고도 기각했는가"를 판별해야 하기 때문입니다. 과금 클래스가 풀에 없으면
  (`weight_only` 등) 득표 1위만 기각으로 간주하고, 존에 COMPLETE 과금이 없으면
  (partial 등) 이 규칙은 미적용입니다.
- ①의 top 기준은 ②·③·④ 제외를 적용한 **뒤** 남은 풀입니다.
- ⑤는 `snap_ok=True`(게이트 안)일 때만 작동합니다. 게이트 실패 구제
  (`snap_ok=False`)는 이 규칙과 무관하게 기존대로 동작합니다.

**실패 방향은 전부 "콤보 미형성 = 비전 판정 유지"** 라서 fail-safe 쪽으로만 틀어집니다.
알려진 트레이드오프: 같은 클래스를 두 존에서 동시에 집는 세션에서 한쪽 판정이 그
클래스를 놓치면 콤보 구제도 막힙니다.

**관측 장치.** 가드의 정오를 실측할 수 있도록 두 note를 남깁니다.

- `freezer_combo_suppressed:zone{N}:{조합}:excluded=class{cid}({사유})` — 자격 제외가
  없었다면 나왔을 조합이 억제된 경우 (`guarded=False`로 한 번 더 계산해서 비교).
- `freezer_combo_rejected_confident_snap:zone{N}:{조합}:conf={c}` — ⑤로 기각된 경우.

회귀 안전: 보호 케이스(`3+44 → 44x4` 앨리어싱 구제)의 c3은 57% 득표 또는 conf 0.89로
자격을 유지하고, 표 시그니처(8표 < 14/46표)가 규칙 ④의 "소수 클래스" 정의와 정확히
일치합니다.

## 8. CLOSE 2차 패스 2종

두 기제 모두 **판정 결과를 바꾸는 것이 아니라 판정 입력(vision 후보)을 강등한 뒤
재판정**합니다. `TriggerEvent.vision_candidates`가 채택되지 않은 후보까지 보존하므로
**zero-GPU 순수 CPU 재계산**입니다. CLOSE 시점에 두는 이유는 워터마크 덕분에 이
시점에는 늦게 도착한 연장 병합 이벤트까지 전부 `EventLog`에 있다는 것입니다 —
온라인 순차 처리로는 존 간 POST 도착 역전을 다룰 수 없습니다.

실행 순서는 **고스트 → 교차존**입니다. 유령 후보를 먼저 강등해 두면 교차존 재판정의
채택 후보에서도 밀려납니다(진짜 상품을 강등한 뒤 유령을 채택하는 사고 차단).

### 8-1. 교차존 비전 오염 페널티 — 기본 ON

`crk_model/ledger/cross_zone.py` · Phase 3 승격 완료(2026-07-21) ·
`MODEL__CROSS_ZONE__PENALTY_ENABLED=0`으로 비활성.

**문제**: zone1 세션이 유지되는 중 zone2 취출이 일어나면, zone2 판별용 AVI의
프리롤(4s)·라이브 구간에 zone1 취출 장면이 **물리적으로** 섞입니다. zone2의 로드셀은
존별 슬라이스라 오염되지 않으므로 조정 대상은 비전 점수뿐입니다.

**오염 창**: `W(E) = [min(anchors) − replay_s − ε, max(anchors) + trigger_s + ε]`.
앵커는 `change_timestamps` → `segments.start_ts` → `ts` 순으로 폴백하며, 세 경우 모두
IO-BOARD 클럭 축이라 존 간 비교가 가능합니다(프레임 인덱스 환산은 금지). 기본값은
replay 4.0 / trigger 4.0 / ε 1.0으로 카메라 계약과 단일 소스입니다.

**안전장치 3중 방어**

| 장치 | 내용 | 기본값 |
|---|---|---|
| 소스 신뢰도 게이트 (θ) | 무판정이거나 `confidence < θ`인 소스는 페널티 소스로 인정하지 않음 — 오판 전파 차단. 창은 겹쳤는데 θ에서 탈락하면 `cross_zone_source_low_conf`, 소스 자격 이벤트가 있는데 창(앵커 ±5s)이 안 겹치면 `cross_zone_no_overlap:zoneM@dt=…`(이슈 #23 — 순차 취출 간격 >5s에서 기제가 원리적으로 미발동함을 아카이브만으로 판별) note로 침묵 진단 | `SOURCE_CONF_MIN=0.35` |
| 무게 모호성 게이트 | `abs(delta)`를 게이트 내로 설명하는 (상품, 개수) 해가 **2종 이상**일 때만 페널티 발동. 무게가 유일 해를 지지하면 개입하지 않음 (무게 단서 > 비전 페널티). 이 KEEP은 **원 판정이 COMPLETE일 때만** — "무게 매칭이 이미 방어했다"는 전제가 무게 무검증 PARTIAL에는 거짓이므로 PARTIAL 원 판정은 게이트를 건너뛰고 재판정. 재판정도 COMPLETE가 아니고 실제 과금 상품이 오염 클래스이며, 페널티 후 동일 PARTIAL이 생존하지 못했을 때만 해당 상품 제거(이슈 #27 ses-43/44). 동일상품 PARTIAL 재승리·오염과 무관한 PARTIAL·COMPLETE는 보존 | — |
| soft 페널티 (α) | 오염 후보의 `confidence` · `vote_count` · `vote_ratio`를 α배로 강등. **하드 제외 금지** — 인접 존이 실제로 같은 상품을 팔 수 있으므로, 페널티 후에도 오염 후보가 이기면 그대로 인정 | `ALPHA=0.5` |

후속 보강 2종:

- **상호 강등 가드** (8차 ses-3, note `cross_zone_mutual_exempt`) — 두 존이 같은
  정체성 X를 판정하고 오염 창이 **양방향**으로 겹치면 서로를 소스로 X를 강등해 X가
  정산에서 통째로 소멸합니다(실사고: 잔차 1인 맞던 존까지 오답). 오염 가설은 소스 존이
  X를 유지해야 성립하므로 자기모순입니다. 무게 잔차가 더 정확한 쪽을 진짜 소스로 보아
  면제하고, 잔차 동률·비교 불가면 **양쪽 다 면제**합니다. 10차 ses-1에서 "자기 delta가
  다른 후보를 분해능 마진(5g) 이상 잘 설명하는 존은 claimant 자격이 없다"는 self-fit
  검사를 추가했습니다.
- **재판정 COMPLETE 게이트** — 재판정이 COMPLETE가 아니거나 산출물이 없으면 원 판정
  유지(`cross_zone_penalty_gate_failed:keep_original`). 페널티로 후보가 전멸해
  NO_DETECTION으로 전락하는 것을 막습니다.

판정이 실제로 교체되면 `cross_zone_vision_penalty:demoted=...:adopted=...:source=...`
note와 `[CROSS-ZONE]` 로그가 남고, reason에 `+cross_zone_vision_penalty`가 붙습니다.

### 8-2. 세션 고스트 원장 — 기본 shadow

`crk_model/ledger/ghost_ledger.py` · `MODEL__GHOST__MODE` = `off`|`shadow`|`active`.

**문제**: 사람 옷에 프린트된 상품 유사 그래픽(실측 c13·c24)이 세션 내내 사람을
따라다니며 존마다 자격 표를 얻습니다. 사람이 움직이므로 모션 변위 몰수를 통과하고,
표 수·conf도 진짜를 압도할 수 있습니다(10차 ses-3: 유령 c13 24표 conf 0.74 vs 진짜
c23 5표). **트리거 안에서는 진짜 취출과 구분이 불가능**하고, 구분 정보는 트리거
사이에 있습니다.

**정의** (배치 사전정보가 아니라 이 세션에서 관측된 증거만):

> `ghost(c)` ⇔ c가 서로 다른 존 ≥ `min_zones`의 removal 이벤트에서 자격 표
> (`vote_count ≥ vote_floor`)를 얻고, **서로 다른 에피소드 ≥ 2**에서
> 등장했으며, 세션 내 어떤 **무게 뒷받침 판정**에도 c가 없다.
>
> 무게 뒷받침 = `COMPLETE`이고 reason에 `refit`/`near_gate`가 없는 판정의 과금.

에피소드 중복 제거는 11차 실측 정정입니다 — 동시·연쇄 취출의 존 트리거들은 연장
병합된 **같은 영상**을 공유해 후보 집합이 동일하므로, 모든 클래스가 공짜로 "2존
등장"이 되어 정답까지 오플래그됐습니다. 에피소드 판별은 2기준입니다: ①
`video_paths` 동일(11차), ② **오염 창 양방향 겹침**(이슈 #22 ses-6 — 동시 다존
취출의 존별 트리거는 각자 다른 녹화 파일을 가져 파일 동일성만으로는 못 걸렀고,
GT class35가 득표 1위인데 유령 오플래그됐습니다. 같은 순간의 장면은 파일명과
무관하게 breadth 증거가 아닙니다). PARTIAL·`near_gate`·`refit`을 뒷받침으로
치지 않는 이유도 실측입니다(ses-4-1784807732: 유령 c24가 identity partial로 과금됐지만
무게 잔차 93g).

존A에서 꺼내 들고 존B로 이동한 **실물**은 존A에서 무게 뒷받침 과금을 받으므로 유령이
아닙니다 — 그쪽은 교차존 페널티 소관입니다.

| 노브 | 기본값 | 의미 |
|---|---|---|
| `MODEL__GHOST__MODE` | `shadow` | `shadow`는 검출·재판정 시뮬레이션을 note로만 남김 |
| `MODEL__GHOST__MIN_ZONES` | 2 | 1이면 단일 존 등장만으로 유령이 되어 진짜 소수 표 후보까지 쓸림 — ≥2 고정 권장 |
| `MODEL__GHOST__VOTE_FLOOR` | 3 | 저득표 스파이크 차단 |
| `MODEL__GHOST__ALPHA` | 0.5 | soft 페널티 계수 (교차존 α와 같은 의미) |

**모드별 동작**

- `shadow`(현재) — `ghost_classes:class{cid}@z{...}` + 존별
  `ghost_shadow:billed=...:would=...` note만. 판정 교체 없음.
- `active` — 유령 후보를 soft 페널티로 강등한 뒤 재판정. 교차존과 동일하게
  COMPLETE 게이트(`ghost_demotion_gate_failed`)와 승자 유지 원칙을 준용하고,
  채택 시 `ghost_demotion:billed=...:adopted=...` note + reason `+ghost_demotion`.
  과금에 유령이 없는 이벤트도 후보만 교체해 둡니다(후속 교차존 패스가 강등된 후보를
  보도록).

> **주의 — shadow가 완전히 무개입은 아닙니다.** §7 콤보 자격 가드 ③이
> `mode != "off"`일 때 `detect_ghosts()` 결과를 **콤보 재료 자격 판단에** 사용합니다.
> 검출 자체는 순수 관측이고 실패 방향이 "콤보 미형성 = 비전 판정 유지"라 안전하다는
> 판단이지만, `MODEL__GHOST__MODE=off`와 `shadow`의 정산 결과가 다를 수 있다는 점은
> 알고 있어야 합니다.

**승격 게이트와 알려진 위험.** 진짜 상품이 다른 클래스에 과금을 빼앗기면 "무게 뒷받침
없음"이 되어 오플래그될 수 있습니다(9차 ses-8의 c40, 11차 ses-9의 3·27). 또한 side
카메라가 한 채널에서 여러 존 트레이를 동시에 비추는 광학 구조상 존 breadth가 독립
증거가 아닐 수 있습니다(11차 ses-9: z5 반품 영상에 z3 진열 27이 잡힘). 에피소드 중복
제거가 공유 영상 케이스는 걸러내지만 광학 공유는 남는 한계이고, 승격 판단은
`analyze-sessions` 라벨 대조에서 **정답 클래스 오플래그율**을 확인한 뒤입니다.

## 9. 승격 대기 shadow와 폐기된 기제

현재 코드베이스에 살아 있는 승격 대기 shadow는 **2종뿐**입니다.

| shadow | env | 위치 | 승격 조건 |
|---|---|---|---|
| held 트랙 강등 | `MODEL__VISION__HELD_TRACK_DEMOTION=shadow` | 지각층 (`perception/motion_evidence.py` 판정 + `perception/voting.py` 몰수) — 이 문서 범위 밖 | `analyze-sessions`에서 정답 클래스에 held 플래그가 붙지 않음을 확인 |
| 세션 고스트 원장 | `MODEL__GHOST__MODE=shadow` | `ledger/ghost_ledger.py` — §8-2 | 라벨 대조 오플래그율 확인 |

2026-07-30 정리에서 **미채택 shadow 기제는 코드째 삭제**했습니다. 아래 항목은
**살아 있는 기능이 아닙니다** — 옛 문서나 env 템플릿에서 이름을 보더라도 동작하지
않습니다.

| 삭제된 것 | 비고 |
|---|---|
| `vote_recovery` (저신뢰 표 회수) | — |
| `tube_identity` (튜브 다수결 표 몰수) | 튜브 **계측**(`tube_summary` / `tube_diag`)은 진단용으로 유지 |
| `track_min_hits` / `track_max_gap` (probation·트랙 소멸) | — |
| `likelihood` (무게 우도 score shadow) | `judgment/likelihood.py` 파일 삭제 |
| `tray_prior` (세션 트레이 메모리) | `ledger/tray_memory.py` 파일 삭제 |
| `frames/batch.py` (`FixedBatchCollector`) | 배치 추론(D8)은 `service/pipeline.py` + `adapters/yolo_detector.detect_batch`로 구현돼 있고 기본 OFF |

폐기 사유와 재시도 방지 근거는 [07. 배제·폐기 결정 기록](07-rejected-and-retired.md)에
있습니다.

---

## 다음 문서

| # | 문서 | 이 문서와의 관계 |
|---|---|---|
| 04 | [설정 레퍼런스](04-configuration.md) | §4·§7·§8의 노브 전체 카탈로그와 냉장/냉동 프로파일 값 |
| 05 | [운영·진단 가이드](05-operations.md) | §6~§8이 남기는 note·reason 코드 해석표, 오판정 사후 분석 3종 도구 |
| 06 | [검증 보고서](06-verification-report.md) | I1~I17·I-V의 테스트 커버리지, 게이트 G0~G4 현황 (I9 인수 포함) |
| 07 | [배제·폐기 결정 기록](07-rejected-and-retired.md) | §9의 삭제 항목별 폐기 근거 |
| 08 | [인수인계](08-handover.md) | §9 shadow 2종의 승격 절차, 남은 리스크 |
