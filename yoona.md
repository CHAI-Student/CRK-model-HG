# Yoona 변경 사항 정리

추론 지연 분석과 판정 보존 속도 개선은 [2026-12-01 추론 지연 분석](#inference-latency-20261201)에 있다.

12-01 ses-8·11·13·15·16의 부분 반납 검토와 수정, ses-15의 잔여 종류 혼동은
[2026-12-01 부분 반납 5세션](#freezer-partial-return-20261201)에 있다.

12-01 ses-6의 취출 누락·반납 대기 채널 분리와 겹친 관측 보정은
[2026-12-01 반납 대기 중 취출 보존](#pending-return-20261201)에 있다.

냉동의 현재 처리 기준은 [2026-11-25 로드셀 무게 안정화 판단](#freezer-20261125)이다.
로드셀 무게를 신뢰하기로 하면서 [2026-11-18 비전 증거와 세션 전체 반납 연결](#freezer-20261118)(커밋 `4390e7a`·`8433acf`)을
되돌렸다. 코드는 [2026-11-16 기록](#freezer-20261116)(커밋 `7bb4f25`) 상태를 바탕으로 한다.
그 위에 [2026-11-19 CLOSE 정산 보완](#freezer-20261119), [2026-11-25 코드 경량화](#refactor-20261125),
11-25 무게 신뢰 기반 보완(같은 층 반납, 청구 없이 빠진 무게의 review),
[2026-11-26 반납 보완](#freezer-20261126)(반납 허용오차 25g, 세션 무게 반납, 정산 입력 보완)을 더했다.
Edge 쪽 로드셀 영점 확인 규칙은 [2026-11-26 Edge 로드셀 영점 확인](#zeroset-20261126)에 있다.
11-26 실기에서 나온 반납 층 오청구는 [2026-11-26 들고 온 상품 규칙](#freezer-carried-in-20261126),
두 트레이에 걸친 상품의 미청구는 [2026-11-26 두 트레이에 걸친 상품](#freezer-tray-spanning-20261126),
다른 층 상품을 들고 와 반납하며 이 층 상품을 꺼낸 경우는 [2026-11-26 들고 온 상품 후보 제외](#freezer-carried-take-20261126),
손에 든 상품에 가려 이 층 취출이 빠진 경우는 [2026-11-26 손에 든 후보를 뺀 취출 재판정](#freezer-carried-retry-20261126)에 있다.
마감 정산이 맞게 판정된 취출을 약한 후보로 바꾼 경우는 [2026-11-26 마감 정산 다른 한 종 교체 기준](#freezer-close-swap-20261126)에 있다.
다른 층에서 꺼낸 상품의 무게 불일치 재청구와, 두 트레이가 같은 한 상품만 봐서 아무것도 청구되지 않던 경우는 [2026-11-26 수정안 A·B](#freezer-ab-20261126)에 있다.
작은 채널 때문에 PARTIAL이 된 취출이 다른 층 반납과 연결되지 않던 경우는 [2026-11-26 층 무게로 확인된 PARTIAL 취출 이력](#freezer-partial-lot-20261126)에 있다.
접촉 하중으로 20g 어긋나 근접 판정으로 청구된 취출이 다른 층 혼합 트리거의 반납과 연결되지 않던 경우는 [2026-11-26 근접 밴드 취출 이력](#freezer-near-lot-20261126)에 있다.
꺼낸 상품을 손에 든 채 다음 층을 열어 생기는 유령 판정과, 같은 무게대 두 상품 중 실제로 들고 나간 쪽을 놓치던 경우는 [2026-11-26 다음 층으로 들려 나간 상품](#freezer-carried-out-20261126)에 있다.
11-27 냉동 8세션(ses-33~60) 검토와 11-30 정산 보완 세 가지의 코드 반영·재생 결과는 [2026-11-27 냉동 8세션 검토](#freezer-review-20261127)에 있다.
같은 세 상품을 다시 취출한 ses-4-1796000100의 검토는 [2026-11-30 청양 대신 오리로스 중복 청구](#freezer-review-20261130-ses4)에 있다.
대패오리·육즙교자를 꺼냈으나 육즙교자만 남은 ses-2-1796016056의 검토는 [2026-11-30 대패오리 누락](#freezer-review-20261130-ses2)에 있다.
11-30 오후 ses-5·10·13 분석과 비전 정체성·개수 보존의 코드 반영 결과는 [2026-11-30 오후 냉동 수정](#freezer-fixes-20261130-afternoon)에 있다.
16:56 동일 테스트 ses-1·2·3 재발 원인과 원본 로드셀 재생을 포함한 수정 결과는 [2026-11-30 동일 테스트 재시험](#freezer-repeat-20261130)에 있다.
12-01 단순 취출 ses-7·10·11의 검토와 취출 구간 후보·공동 배정 수정 결과는 [2026-12-01 단순 취출 재검토](#freezer-review-20261201)에 있다. 코드 반영·잔여 이슈는 해당 절의 8번에 있다.
12-01 동시 취출·층간 반납 ses-18·19·20·21·22·25·26의 원인과 추가 수정 결과는 [2026-12-01 동시 취출 7세션](#freezer-simultaneous-20261201)에 있다. 3세션은 저장 자료 재생에서 정답과 일치하며, 4세션은 비전 관측 부족·종류 혼동이 남는다.
기존 로직과의 충돌 검증에서 추가로 재현한 3가지 결함과 보완 결과는 [동시 취출 보정 충돌 검증](#freezer-conflict-check-20261201)에 있다.
ses-18 복구를 유지한 공통 판정 설정·반납 뒤 취출 복구·보호 범위 수정은 [공통 정책과 취출 구간 정렬](#freezer-shared-policy-20261201)에 있다.
12-01 오후 ses-8·9의 닭가슴살 2개 + 만두 2개 누락/오배정 보완은 [물리 채널 연속성 보정](#freezer-channel-load-20261201)에 있다.
12-01 14:43 ses-4의 동일 취출 재실패 원인과 추가 수정은 [초기 하중 공동 검증과 보조 채널 처리](#freezer-channel-load-repeat-20261201)에 있다.
12-01 15:12~15:17 ses-4·5·6·7의 전량 반납 검토와 수정은 [같은 층 전량 반납과 영점 시점 분석](#freezer-full-return-20261201)에 있다.
저장 자료에서 상품별 비전 후보가 빠진 순위는 [2026-11-30 상품별 비전 후보 확보 점검](#vision-product-audit-20261130)에 있다.
아래 날짜별 기록은 당시 구현 이력이며, 이후 철회·보완된 설명이 포함되어 있다.
최신 절의 구현 완료, 저장 데이터 검증, 실제 장비에서 확인할 항목을 구분해서 읽는다.

## 작업 목적

냉장 장비 테스트에서 확인된 두 가지 오판정을 보완했다.

1. 토레타(class 59)와 트레비(class 11)를 함께 취출했을 때 토레타 2개로 판정되는 문제
2. 꽃게랑(class 43) 취출 후 소고기죽(class 53)을 취출했을 때 꽃게랑 5개로 판정되는 문제

판정 순서와 기존 냉장·냉동 프로파일은 최대한 유지하고, 후보가 공유되거나 순차 취출 영상이 오염되는 경우에 한정해 재판정하도록 했다.

## 해결한 문제

### 1. 토레타 2개 오판정

#### 원인

동시 multi-tray 취출에서는 두 트레이가 하나의 비전 후보 목록을 공유한다. 두 상품의 무게가 비슷하면 `same_weight_collision_guard`가 비전 confidence가 더 높은 class를 양쪽 트레이에서 반복 선택할 수 있다.

기존 흐름은 다음과 같았다.

```text
트레이 0 -> class 59 COMPLETE
트레이 1 -> class 59 COMPLETE
최종 병합 -> class 59 x 2
```

기존 `_pool_exhaustion_retry()`는 `PARTIAL` 또는 `NO_DETECTION` 이벤트만 재판정했기 때문에, 두 이벤트가 모두 COMPLETE이면 class 11을 다시 검토하지 않았다.

#### 보완 내용

[crk_model/service/pipeline.py](crk_model/service/pipeline.py)에 `_collision_complete_retry()`를 추가했다.

- 동일 class가 `same_weight_collision_guard`로 여러 트레이에서 중복 COMPLETE된 경우만 대상
- 먼저 확정된 class를 후보 풀에서 제외
- 후속 트레이만 남은 후보로 1회 재판정
- 대체 후보가 COMPLETE가 되지 않으면 기존 판정을 유지
- 일반적인 동일 상품 양쪽 트레이 취출은 기존처럼 수량을 병합

검증 결과:

```text
트레이 0: class 59 x 1
트레이 1: class 11 x 1
```

### 2. 꽃게랑 5개 오판정

#### 원인

class 53의 DB 기준 무게는 312g이지만 실측값은 약 315~322g으로 편차가 있다. 냉장 tolerance는 ±5g이다.

꽃게랑은 79g이므로:

```text
꽃게랑 x 4 = 316g
```

따라서 관측 delta가 320~325g일 때 기존 매처는 꽃게랑 x 4를 선택하기 쉽다.

또한 앞선 꽃게랑 취출 영상이 다음 trigger의 프리롤에 포함될 수 있어 class 43의 vote가 누적된다. class 53이 비전 후보에 있어도 aggregate 무게 매칭에서 탈락하면 `relaxed` 경로가 class 43 x 4를 선택한다.

기존 cross-zone 패널티는 후보를 낮춘 뒤 router로 재판정하지만, 다음 이유로 원래 결과를 유지할 수 있었다.

- class 53의 312g이 320~325g과 냉장 tolerance를 초과
- soft penalty 후에도 class 43 x 4가 다시 선택됨
- 무게 잔차가 같은 경우 상호 면제 가드가 원 판정을 보호

#### 보완 내용

[crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py)에 냉장 다량 오판정 전용 `_robust_alternative_partial()`을 추가했다.

다음 조건을 모두 만족할 때만 동작한다.

- 냉장처럼 `weight_is_discriminative=True`인 프로파일
- 기존 판정이 COMPLETE
- 기존 상품 판정이 다량 취출(`count > 1`)
- 앞선 trigger의 class가 cross-zone 오염 후보로 식별됨
- 다른 비전 후보가 active product에 존재
- 다른 후보의 단품 무게가 공통 tolerance의 확장 범위 안에 있음

조건을 만족하면 다른 상품을 COMPLETE로 강제하지 않고, 정체성만 보존하는 `PARTIAL`로 처리한다.

```text
꽃게랑 x 4 -> 소고기죽 x 1 PARTIAL
```

냉동 판정, 단품 판정, 정상적인 다량 취출에는 이 보정이 적용되지 않는다. 따라서 비전에서 특정 상품이 압도적으로 지지되는 정상적인 3개·4개 취출을 일괄 차단하지 않는다.

## 무게 편차 테스트

class 53의 DB 무게 312g과 다음 실측값을 사용해 검증했다.

```text
315g -> 기존 결과 보호
319g -> 소고기죽 x 1 PARTIAL
322g -> 소고기죽 x 1 PARTIAL
```

315g은 꽃게랑 x 4의 계산값 316g과 잔차가 1g으로 동일하게 타당하기 때문에 무게만으로 정체성을 구분할 수 없다. 이 경우 기존 무게 잔차 보호 로직이 유지된다.

앞선 꽃게랑 trigger가 있고 cross-zone 보정이 가능한 조건에서는 315g, 319g, 322g 모두 소고기죽 x 1 PARTIAL 후보로 보정되는 대표 시나리오를 별도로 확인했다.

## YAML 로그 검증

처음 제공된 6개 YAML을 읽어 trigger, 후보, 무게, 기존 판정 결과를 복원해 진단 replay했다.

### 확인 결과

- `ses-1`, `ses-2`: YAML의 최종 `zones[].products`에 class 43만 기록되어 class 53의 active product 정보는 파일만으로 복원할 수 없음. class 53을 `312g`으로 보충해 대표 조건을 재현하면 소고기죽 보정 경로를 확인할 수 있음.
- `ses-3`: class 53 정보를 포함해 재구성했을 때 소고기죽 x 1 PARTIAL로 보정됨.
- `ses-77`: 기록된 두 채널의 동일 무게 충돌 조건을 재구성했을 때 토레타 x 1 + 트레비 x 1로 분리됨.
- `ses-78`: 원래 결과가 토레타 x 1이어서 토레타 x 2 오판정은 재현되지 않음.
- `ses-83`: 두 trigger 간격이 약 6.3초로 cross-zone 오염 시간창 밖이므로 기존 보정 대상이 아님.

주의: YAML에는 당시 `active_products` 전체 스냅샷과 원본 AVI가 포함되어 있지 않으므로, 위 검증은 원본 영상까지 재생한 완전 replay가 아니라 YAML 진단 데이터 기반 검증이다.

## 테스트 결과

추가한 회귀 테스트:

- 동일 무게 충돌 COMPLETE 중복 재판정
- cross-zone 냉장 다량 오판정의 robust 대체 후보 보정

기존 정상 동작 회귀 테스트:

- 서로 다른 상품의 multi-tray 병합
- 동일 상품을 양쪽 트레이에서 취출했을 때 수량 병합
- 냉동 vote-dominated second tray 복구
- 기존 cross-zone 무게 모호성·상호 면제·시간창 테스트
- strict, relaxed, freezer, settlement 관련 판정 테스트

최종 실행 결과:

```text
428 passed, 24 skipped
```

추가 정적 검증:

```text
python3 -m compileall -q crk_model tests
 git diff --check
```

두 검사 모두 통과했다.

## 변경 파일

- [crk_model/service/pipeline.py](crk_model/service/pipeline.py)
  - 동시 multi-tray 중복 COMPLETE 후보 재판정
- [crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py)
  - 냉장 순차 취출 다량 오판정의 제한적 robust 대체 후보 보정
- [tests/test_service.py](tests/test_service.py)
  - 59/11 충돌 회귀 테스트
- [tests/test_cross_zone.py](tests/test_cross_zone.py)
  - 43/53 순차 취출 보정 회귀 테스트
- [tests/test_judgment.py](tests/test_judgment.py)
  - 기존 판정 회귀 보강

## Git 정보

- 브랜치: `cold-yoona`
- 커밋: `093ecd3 Improve sequential product judgment`
- 원격: `https://github.com/CHAI-Student/CRK-model-HG`
- 원격 브랜치: `cold-yoona`

PR 생성 주소:

https://github.com/CHAI-Student/CRK-model-HG/pull/new/cold-yoona

---

# 2026-08-26 냉동 장비 테스트 오판정 4건 보완 (freeze-yoona)

## 뭘 했나

8월 26일 냉동 장비 테스트에서 발견된 오판정 4건을 고쳤다. 다 "무게는 맞는데 어떤 상품인지 잘못 고르는" 문제였다.

1. **인접 칸 3개에서 같은 상품이 중복 청구되는 문제** (session 42)
2. **거의 동점인 두 후보 중 표를 조금 더 받은 쪽만 무조건 이기는 문제** (session 49)
3. **두 상품을 섞어서 꺼냈는데 무게가 우연히 딱 맞아서 한 상품으로만 확정되는 문제** (session 40)
4. **두 번째 상품도 표를 많이 받았는데, 첫 번째 상품의 확신도가 높다는 이유만으로 무시되는 문제** (session ses-36)

## 왜 이런 문제가 생겼나

### 1. 인접 칸 3개 중복 청구

카메라 화각이 옆 칸까지 겹쳐서, 실제로는 1번 칸에서만 상품을 꺼냈는데 2번·3번 칸 영상에도 같은 상품이 찍혀버렸다. 원래 로직은 "옆 칸 하나가 대안 없이 같은 후보만 들고 있으면, 그 옆 칸도 진짜로 같은 상품을 팔았을 수 있다"고 봐주게 되어 있었다. 근데 이번엔 옆 칸이 1개가 아니라 2개(2번, 3번)나 그랬다 — 두 칸이 동시에 우연히 같은 상품을 판 것보다 카메라가 겹쳐서 잘못 찍힌 것일 확률이 훨씬 높다.

**고친 내용**: 대안 없이 같은 후보만 들고 있는 "피해 칸"이 2개 이상이면, 페널티를 줘도 안 바뀌더라도 그냥 청구를 없앤다. 피해 칸이 1개뿐인 경우(원래 봐주던 경우)는 그대로 둔다.

### 2. 근소한 표 차이

득표 10표 vs 9표, 확신도 0.99 vs 0.97 — 사실상 오차 범위인데 로직은 "표가 조금이라도 많으면 무조건 승리"였다. 실제로는 표가 적은 쪽(하겐다즈)이 무게로 봤을 때 훨씬 잘 맞았다.

**고친 내용**: 표 차이가 1표 이하 + 확신도 차이가 작을 때만, 무게가 더 잘 맞는 쪽으로 넘어가게 했다. 표 차이가 크면 원래처럼 표 많은 쪽이 이긴다.

### 3. 무게가 우연히 딱 맞아서 생기는 착각

데리야끼는 영상에서 거의 안 잡혔고(2표), 쿠키앤크림 혼자 5개(350g)로 계산해도 실제 무게(354g)와 거의 딱 맞아떨어졌다. 그래서 실제로는 데리야끼+쿠키앤크림을 섞어 꺼냈는데 쿠키앤크림 5개로 확정돼버렸다.

이건 무게만으로는 답을 알 수 없는 케이스다(두 상품 무게가 비슷해서). 그래서 정답을 억지로 맞히기보다는, "여러 번 나눠서 꺼낸 흔적(무게 변화가 여러 번 나뉨)이 있고 + 다른 상품도 표를 받긴 받았다"면, 상품 개수는 그대로 두되 확정(COMPLETE) 대신 "확인 필요" 상태(PARTIAL)로 낮추게 했다. 이건 옵션으로 껐다 켰다 할 수 있게 만들어서(`mixed_kind_demotion`) 기본은 꺼져 있다.

### 4. 확신도만 보고 두 번째 후보를 무시

가장 최근 사례(ses-36)가 이 케이스다. 쿠키앤크림이 129표로 확정됐는데, 사실 한맥불벅도 63표(확신도 1.0)로 꽤 많이 잡혔다. 그런데 기존 로직은 "쿠키앤크림 판정이 확신도 1.0으로 이미 확정됐으니, 다른 조합 후보는 무조건 무시"하게 되어 있었다. 확신도만 보고 상대 후보가 얼마나 강한지는 전혀 안 본 게 문제였다.

**고친 내용**: 확정된 상품(쿠키앤크림)의 확신도가 높아도, 대안으로 나온 상품(한맥불벅)도 똑같이 확신도가 높으면 더 이상 무조건 무시하지 않고 조합(둘 다 인정)을 채택하게 했다. 대안 쪽 확신도가 낮으면 기존처럼 그대로 무시한다 — 새 숫자를 추가하지 않고 원래 쓰던 "확신 기준값"을 양쪽에 똑같이 적용한 것뿐이다.

## 어떻게 확인했나

- 관련 코드를 실제로 실행해서 재현 → 고치기 전/후 결과 비교
- 전체 테스트 442개 통과 (기존 테스트 회귀 없음), 정적 검사(compileall, git diff --check) 통과
- 새로 추가한 테스트로 "이번엔 고쳐진 케이스"와 "예전처럼 유지돼야 하는 케이스"를 둘 다 확인

## 미해결로 남긴 것

일부 케이스(41·52·57)는 애초에 카메라/모델이 상품을 아예 못 봤거나 다른 상품으로 착각한 경우라, 판정 로직을 고쳐서 해결할 수 있는 문제가 아니다. 이건 영상 인식 쪽(모델) 점검이 별도로 필요하다.

## 바뀐 파일

- `crk_model/ledger/cross_zone.py` — 3칸 이상 중복 청구 억제
- `crk_model/judgment/strategies.py` — 근소한 표 차이 무게 재판단, 혼합 상품 의심 시 확정 강등
- `crk_model/ledger/settler.py` — 확신도 대칭 검사(양쪽 다 확신도 높으면 조합 인정)
- `crk_model/core/config.py`, `crk_model/service/model_service.py` — 위 기능 설정 연결
- `tests/test_cross_zone.py`, `tests/test_judgment.py`, `tests/test_ledger.py` — 회귀 테스트 추가

## Git 정보

- 브랜치: `freeze-yoona`
- 원격: `old-repo` (`https://github.com/CHAI-Student/CRK-model-HG.git`)

PR 생성 주소:

https://github.com/CHAI-Student/CRK-model-HG/pull/new/freeze-yoona

---

# 2026-08-26 (2차) 재테스트 결과 검토 — 새로 드러난 4가지 문제

## 뭘 확인했나

freeze-yoona 브랜치 수정 후 재테스트한 결과, 65↔69 케이스(session 40 계열)는 해결됐다. 그런데 처음에 고쳐야 했던 것과 같은 계열의 문제 4건이 다시 발견됐다. 코드/로그를 다시 뜯어봤고, 아직 코드는 고치지 않고 원인만 정리한다(사용자가 "검토해봐"라고 요청).

## 1) 71 → 69: 69×3 + 71×1로 잘못 쪼개짐

`crk_model/ledger/settler.py`의 콤보(2종류 조합) 계산 로직이, 개수 배분을 고를 때 "원래(잘못된) 단일 종 판정 개수"에 가까운 쪽을 우선시하도록 되어있다. 71이 무시되던 예전 문제(session49/session ses-36 대응 수정)는 고쳐졌지만, 정작 몇 개씩 나눌지 정하는 기준이 여전히 틀린 원판정을 참고하는 구조라 잘못된 분배가 나온다.

- 관련 코드: `crk_model/ledger/settler.py` `_vision_combo()` 의 `deviation` 계산(트리거 판정 개수와의 차이를 우선시하는 tie-break)

## 2) 68 → 70 → 75: 68이 사라지고 70×2 + 75×1로 나옴

zone2가 원래 68×1+70×1로 정확히 나눠 잡았는데, CLOSE 시점 크로스존 재판정(`crk_model/ledger/cross_zone.py`의 `_repass_event`)이 이 zone을 다시 판정할 때 "68/70을 각각 다른 상품으로 나눠 인식했다"는 정보를 버리고, zone 전체 무게를 하나의 덩어리로 처음부터 다시 계산해버린다. 그 결과 무게가 안 맞는 68은 탈락하고 표가 제일 많은 70만 2개로 확정된다.

- 관련 코드: `crk_model/ledger/cross_zone.py` `_repass_event()`의 재판정 호출부(`router.judge(ctx)` — 원래의 다중 채널/세그먼트 분리 결과를 사용하지 않고 단일 컨텍스트로 재계산)

## 3) 68 → 69 → 69 반납: 68이 나와야 하는데 69×2로 나옴

비전은 68을 표 28개·확신도 1.0으로 강하게 잡았다(로그에 `runner_up=class68(conf=1.00,votes=28)`로 남음). 하지만 정산 로직(`_freezer_resolve`)은 "원래 상품 개수 다시 세기" 또는 "원래 상품 + 다른 상품 하나씩 섞기(2종류 조합)" 두 가지만 시도하고, "사실 처음부터 다른 한 가지 상품이었다"처럼 통째로 바꿔치기하는 경로가 없다. 68 하나만으로는 무게가 거의 정확히 맞는데도(95g vs 실측 92.5g), 조합 로직은 반드시 2종류를 요구해서 이 답을 찾지 못한다.

- 관련 코드: `crk_model/ledger/settler.py` `_freezer_resolve()`의 `len(kinds) == 1` 분기 (단일 종 스냅/2종 조합만 존재, 단일 종 교체 경로 없음)

## 4) 70 → 74: 70×2로 나옴

이번 4건 중 유일하게 인식(perception) 쪽 문제. 74가 표 4개만 받고 상대적으로 너무 적어 걸러졌다(사실상 미탐지). 두 상품을 꺼내는 동작도 모션이 분리 인식되지 않아 하나로 뭉뚱그려졌고, 인접 zone에서도 우연히 같은 70이 잡히면서 "인접 zone도 진짜 같은 상품 팔았을 수 있다"는 기존 규칙으로 70이 두 번 청구됐다. 74가 원천적으로 거의 안 보인 게 핵심이라 판정 로직보다 인식 쪽(모션 분리, 클래스 74 검출률) 점검이 필요하다.

## 다음에 할 일 (아직 미착수)

- 1), 2), 3)은 판정/정산 로직에서 고칠 수 있는 문제 — 다음 단계에서 구현 예정
- 4)는 인식 모델/모션 분리 쪽 점검이 필요 (판정 로직으로 해결 불가)

---

# 2026-08-26 (3차) 1·2·3번 문제 로직 개선

## 뭘 했나

앞서 검토한 4가지 문제 중 로직으로 고칠 수 있는 1·2·3번을 고쳤다. 기존 코드/테스트는 최대한 안 건드리는 방향으로, 딱 문제가 되는 지점만 좁게 수정했다.

### 1) 71 → 69: 개수 분배가 틀린 원판정 쪽으로 편향되던 문제

`crk_model/ledger/settler.py`의 2종류 조합 계산(`_vision_combo`)이 몇 개씩 나눌지 고를 때 "원래(신뢰가 깨진) 단일 종 판정 개수"에 가까운 쪽을 우선시하던 걸, **원래 단일 종 판정이 이미 무게 게이트를 통과했었던 경우에만** 잔차(무게가 실제로 얼마나 잘 맞는지)를 먼저 보도록 순서를 바꿨다. 무게 게이트 자체가 실패해서 조합으로 구제하는 기존 케이스(`27×3+30×1` 같은)는 그대로 증분 우선을 유지해서 회귀가 없다.

- 확인: 71→69 재구성 시 69×3+71×1(잔차 26.67g) → 69×2+71×2(잔차 18.33g)로 개선

### 2) 68 → 70 → 75: 크로스존 재판정이 다중 상품 인식을 뭉개던 문제

`crk_model/ledger/cross_zone.py`의 재판정 로직에, **오염된 후보 클래스가 실제로 청구된 상품과 아예 무관하면 재판정 자체를 건너뛰는** 검사를 추가했다. zone2가 68+70을 정확히 나눠 잡았는데 오염 후보가 75(그 둘과 무관한 클래스)였던 경우, 예전엔 무조건 zone 전체를 다시 계산해서 68이 사라졌는데 이제는 손대지 않는다. COMPLETE 판정에만 적용했다(PARTIAL은 기존 경로가 이미 안전하게 처리하고 있어서 그대로 뒀다).

### 3) 68 → 69 → 반납: "상품을 통째로 바꿔치기"하는 경로 추가

`crk_model/ledger/settler.py`에 마지막 구제 단계를 하나 추가했다. 단일 종 스냅도 실패하고 2종류 조합도 실패했을 때, "사실 처음부터 완전히 다른 한 종류였다"는 가능성을 마지막으로 검토한다. 이때도 아무 표나 인정하는 게 아니라 2종 조합과 똑같은 증거 기준(표 개수·확신도)을 통과해야만 바꿔친다 — 노이즈로 잘못 바뀌는 일은 없도록 했다.

- 확인: 68→69→반납 재구성 시 69×2(잘못됨) → 68×1(정답)로 개선

## 새 파라미터는?

없다. 기존에 있던 `combo_min_vote_ratio`, `combo_min_conf`, `count_unit_slack` 같은 값들만 재사용했다.

## 테스트 결과

```text
448 passed, 24 skipped
```

기존 테스트 전부 통과(회귀 없음) + 신규 6건 추가. 정적 검사(compileall, git diff --check)도 통과.

## 4)는 여전히 미해결

70 → 74 케이스는 74가 거의 인식이 안 된 문제라 판정 로직으로는 손댈 수 없다. perception(모션 분리·클래스 74 검출) 쪽 점검이 필요하다.

## 바뀐 파일

- `crk_model/ledger/settler.py` — 콤보 tie-break 순서 조건부 변경(`prefer_residual`), 단일 종 교체 구제(`_single_species_swap`)
- `crk_model/ledger/cross_zone.py` — 오염 클래스가 과금 상품과 무관하면 COMPLETE 재판정 스킵
- `tests/test_ledger.py`, `tests/test_cross_zone.py` — 회귀 테스트 6건 추가

---

# 2026-08-28 냉동 재테스트 3건 추가 진단 및 수정

## 뭘 확인했나

8월 27일 냉동 장비 재테스트에서 같은 시나리오를 두 번씩 반복했는데, 매번 세 번째 상품이 통째로 빠지고 다른 상품이 2개로 겹쳐 청구되는 문제 3건(ses-34/35, ses-36/37, ses-38/39)이 나왔다.

- **34-35 (71→75 취출, 결과 71×2)**: zone3·zone4가 각각 71을 표 36개·확신도 1.0으로 완전히 똑같이 청구. 75(진짜 두 번째 상품)도 표는 받았지만(11표), 75의 단위무게가 두 zone의 실측 무게 어디에도 깔끔히 안 맞아 애초에 후보 경쟁에도 못 들어갔다.
- **36-37 (68→70→75 취출, 결과 68×1+70×2)**: zone2·zone4가 70을 확신도 0.9902377456426621(소수점 13자리까지 완전히 동일)로 청구. 75는 두 zone 모두에서 표는 받았지만(16표, 두 zone 표까지 동일) 마찬가지로 무게가 안 맞아 후보에도 못 들어갔다.
- **38-39 (67→68→71 취출)**: 68이 이 세션 전체 vision 후보에 단 한 번도 안 잡힘 — 판정 로직이 아니라 순수 인식(perception) 미탐지라 로직으로 손댈 수 없다.

공통 원인: 카메라 화각이 겹쳐서 같은 클래스가 서로 다른 zone에 완전히 똑같은 득표·확신도로 찍힌다(유출). 이 로직은 "무게는 게이트만 정하고 실제 정체성은 표가 정한다"는 원칙이라, 유출로 부풀려진 표를 이기지 못하는 진짜 상품(75)은 있어도 무시된다.

## 왜 대체 상품을 추정해 끼워넣지 않았나

처음엔 "안 잡힌 상품을 게이트 완화해서 끼워 넣는" 방식을 검토했지만, 실제로 안 팔렸는데 우연히 표만 받은 오탐 상품까지 잘못 끼워 넣을 위험이 있어 기각했다. 대신 **새 상품을 추정하지 않고, 이미 청구된 것 중 중복만 제거**하는 훨씬 안전한 방식으로 정했다 — 미청구가 과청구보다 낫다는 이 시스템의 기존 원칙과 일치한다.

## 고친 내용

`crk_model/ledger/cross_zone.py`에 `_fingerprint_duplicate_suppression()`을 추가했다.

- 서로 다른 zone에서 **같은 클래스가, 같은 개수로, 표·확신도까지 거의 완전히 일치**하게 청구된 경우만 대상 (같은 zone 반복 취출·트레이 분리는 무관 — cross-zone 전용)
- 확신도는 거의 완전히 일치(`1e-6` 이내)해야 한다 — 여러 소수 자리까지 우연히 같을 수 없는 강한 유출 증거
- 표는 카메라별 프레임 수 차이로 자연스럽게 벌어질 수 있어 상대오차 10%까지 허용
- 개수까지 같아야 한다 — 두 zone이 개수가 다르면(예: 1개 vs 2개) 진짜 각자 다른 판매였을 수 있어 손대지 않는다(회귀 테스트 ses-8 상호 강등 fixture에서 확인)
- 무게 잔차가 더 정확한 zone만 남기고, 나머지 zone의 그 클래스 청구만 제거한다 — 대체 상품을 추정하지 않는다
- 기존 재판정(`_repass_event`) 로직은 전혀 안 건드리고, 그 결과에 마지막 한 번만 추가로 적용

```text
34-35: zone3(71×1, 무게 오차 0g) 유지 / zone4(71×1) 제거 → 71×1
36-37: zone4(70×1, 무게 오차 5g) 유지 / zone2의 70×1 제거 → 68×1 + 70×1
```

## 남은 한계

75(진짜 두 번째/세 번째 상품)는 두 시나리오 모두 여전히 청구되지 않는다. 무게가 안 맞아 애초에 후보 경쟁에 못 들어간 상품을 되살리는 건, 오탐 위험 없이 하려면 훨씬 신중한 설계가 더 필요해서 이번엔 "중복 제거"까지만 했다. 38-39의 68 미탐지는 인식 모델 쪽 문제라 이번 로직 수정 범위 밖이다.

## 테스트 결과

```text
451 passed, 24 skipped
```

기존 테스트 전부 통과(회귀 없음) + 신규 1건 추가. 정적 검사(compileall, git diff --check)도 통과.

## 바뀐 파일

- `crk_model/ledger/cross_zone.py` — `_fingerprint_duplicate_suppression()` 추가, `apply_cross_zone_penalty()` 마지막 단계에 연결

---

# 2026-08-28 (2차) 냉장 59/60 혼동 조사 — 로직 결함 아님, 코드 변경 되돌림

## 뭘 조사했나

냉장 장비에서 토레타(59, 525g)와 코카콜라(60, 543g)를 함께 취출했는데 한쪽이 사라지고 60만 청구되는 문제(ses-4/ses-28 계열)를 조사했다. 실제 세션 값(두 트레이 delta -550g/-540g)으로 전체 판정 파이프라인(`_judge_tray_events`)을 직접 재생하며 원인을 끝까지 추적했다.

## 처음 시도: `_partial_class_collision_retry` 추가 (되돌림)

PARTIAL끼리 같은 상품으로 충돌하면(가드②) 그 클래스를 제외하고 재판정해 COMPLETE가 되면 채택하는 함수를 추가했었다. 그런데 실제 ses-4 수치로 검증한 결과:

1. 이 사고의 실제 패턴은 가드②(PARTIAL끼리 충돌)가 아니라 **가드①(한쪽 트레이가 COMPLETE로 확정한 상품과 같은 클래스로 겹친 PARTIAL을 형제 오염으로 보고 버림)** 이었다 — 그래서 새로 만든 함수는 애초에 이 케이스에서 한 번도 발동하지 않았다.
2. 가드①에 대응하는 "클래스 제외 후 재판정, COMPLETE될 때만 채택" 로직은 **이미 `_pool_exhaustion_retry`로 존재**했고, 실제로 이 케이스에서 이미 시도됐지만 실패했다(제외 후 남은 후보의 무게 잔차가 25g로 relaxed 허용치 10g을 훨씬 초과).
3. 토레타 실측 무게(525g→534~535g)를 반영해도 결과는 동일했다 — 이 특정 델타 값들에서는 60이 구조적으로 더 무게가 잘 맞아서, 무게 보정만으로는 해결되지 않는다.

즉 새로 추가한 함수는 **안전하지만(회귀 없음) 이 문제에 대해 아무 효과가 없는 죽은 코드**였다. 그래서 `crk_model/service/pipeline.py`의 `_partial_class_collision_retry()`와 그 호출부, 그리고 `tests/test_service.py`의 관련 테스트 2건(`test_partial_class_collision_retry_is_inert_for_close_weight_pair`, `test_partial_class_collision_retry_keeps_legitimate_double_complete`)을 전부 제거했다. 한 트레이에 서로 다른 두 상품이 있어도 다종 조합 매칭이 유지되는지 확인하는 회귀 테스트(`test_one_tray_with_two_different_products_still_combos`)는 이 문제와 무관하게 유효한 안전망이라 남겨뒀다.

## 진짜 원인: 로직이 아니라 vision 확신도

`StrictWeightMatcher`의 채점식(`weight_score*0.6 + vision_score*0.3 + simplicity*0.1`)을 근거로, 문제 트레이(ch1, delta=-540g)에서 60의 vision 확신도를 낮춰가며 실제로 재생해봤다.

```text
conf(60)=0.76(현재 실측치) → PARTIAL, [(60, 1)]           — 59가 사라짐
conf(60)=0.20                → PARTIAL, [(60, 1)]           — 그대로
conf(60)=0.15                → PARTIAL, [(59, 1), (60, 1)]  — 둘 다 정상 청구
```

`conf(60)`이 약 0.2 밑으로 떨어지는 순간 strict가 60 대신 59로 정확히 재확정되고, 그 결과 다른 트레이의 PARTIAL(60)도 더 이상 형제와 충돌하지 않아 정상 청구된다. 코드를 전혀 바꾸지 않아도 비전이 "이 트레이엔 60이 없다"는 걸 정확히 잡아내는 순간 문제가 해결된다는 뜻이다.

**결론**: 이전 장비에서는 잘 되던 게 지금 장비 환경에서만 어긋난다는 정황과 일치 — 이건 판정 로직의 결함이 아니라 새 장비 환경에서 60의 vision 확신도가 실제보다 높게 나오는 인식(perception) 쪽 문제다. 판정 로직으로는 고칠 수 없고, 카메라 각도·조명 등 인식 쪽 점검이 필요하다.

## 검증

- 전체 테스트: `452 passed, 24 skipped` (코드 제거 후 회귀 없음)
- 정적 검사(compileall, git diff --check) 통과
- `825 error logs`의 34건 YAML 재생: 기존에 이미 검증된 5건(43→53 개선)만 변경, 그 외 회귀 없음 — 코드 추가 전/후 완전히 동일한 결과

## 바뀐 파일

- `crk_model/service/pipeline.py` — `_partial_class_collision_retry()` 및 호출부 제거(원복)
- `tests/test_service.py` — 위 함수 전용 테스트 2건 제거(원복), 다종 조합 회귀 테스트는 유지

## 미해결로 남긴 것

냉장 59/60 혼동은 판정 로직으로는 해결되지 않는다. 새 장비 환경에서 vision이 60을 과도한 확신도로 오탐하지 않도록 인식(perception) 쪽(카메라 각도/조명/모델) 점검이 필요하다.

---

# 2026-09-02 냉동 교차 존 보정 및 로드셀 종료 안정화

## 1. 교차 존 중복 억제 뒤의 대체 상품 복구

### 문제

동일한 상품이 인접 zone에서 같은 표 수와 confidence로 청구되면,
`_fingerprint_duplicate_suppression()`은 카메라 화각 유출로 판단해 무게 잔차가
더 큰 zone의 중복 청구를 제거한다. 기존 동작은 제거 뒤 결과를 무조건
`NO_DETECTION`으로 만들었다.

`ses-44-1788333361`에서는 zone3/zone4가 모두 class 75로 잠정 청구됐고,
zone3의 중복 class 75가 제거됐다. 하지만 zone3에는 class 72(단위중량 115g)가
후보로 있었으며, zone3 delta `-110g`에 대한 잔차는 5g이었다. 즉 중복 class 75를
제거한 뒤에도 확정 가능한 대체 상품이 있었는데 기존 로직은 이를 사용하지 못했다.

### 수정

[crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py)의 fingerprint
중복 억제 단계에서 다음을 수행하도록 변경했다.

1. 제거할 중복 class를 후보 목록에서 제외한다.
2. 남은 후보와 원래 zone delta로 기존 `JudgmentRouter`를 다시 실행한다.
3. 재판정 결과가 `COMPLETE`이고 상품이 있을 때만 대체 결과를 채택한다.
4. 대체가 불가능하거나 `PARTIAL`이면 기존 정책대로 중복 상품만 제거한다.

따라서 임의 상품을 새로 추정해 넣지 않는다. 원래 영상에서 이미 관측된 후보만
사용하고, 기존 router의 재고·단위중량·냉동 count gate 검증을 모두 통과한 경우만
복구한다.

관측 note:

```text
zoneN:cross_zone_fingerprint_duplicate_replaced:
removed=class75:adopted=P...x1
```

`ses-36-1788332797`의 class 69 반납 후 class 76만 남는 흐름과,
`ses-44-1788333361`의 class 75 중복 제거 뒤 class 72 복구를 회귀 테스트로
고정했다.

## 2. 냉동 로드셀 최종 delta 안정화

### 관측된 문제

냉동 장비에서는 문이 열린 동안 손으로 상품을 집고 옮기는 과정에서 중간 하중이
여러 번 바뀐다. 중간 변화는 비전 분석 구간을 찾는 데 유용하지만, 결제용 최종
상품 변화량으로 신뢰하면 안 된다.

대표 사례:

```text
시작 안정값:       0g
중간 변화:   +110g, +210g, -315g
종료 안정값:    -105g
```

결제 delta는 `-105g`여야 한다. 중간 변화의 합 또는 중간 상태만으로 결과를
확정하면 `+5g`처럼 반품으로 보이는 값이 나와 `unmatched_return`으로 처리될 수
있다.

### 기존 BOCPD 경로

기본 분석기는 `BocpdLoadcellAnalyzer`다. 기존에도 채널별로 첫 BOCPD level과
마지막 BOCPD level의 차이를 `delta_weight`로 사용했으며, `WeightSegment`는
이 level들 사이의 단계 변화를 기록했다. 즉 코드가 단순히 `segments`의 수치를
더해 delta를 만들던 구조는 아니었다.

다만 BOCPD가 짧거나 흔들리는 마지막 level을 종료값으로 선택할 수 있었고,
removal(delta 음수)은 return과 달리 마지막 안정 지속시간을 별도로 보호하지
않았다. 따라서 종료부가 안정됐는지 명시적으로 확인하고, 결제 delta의 근거를
아카이브에 남길 필요가 있었다.

### 수정 내용

냉동 프로파일에 다음 최종 안정성 기준을 추가했다.

```text
종료/시작 window: 채널별 3개 샘플
대표값:           median
허용 흔들림:       max(samples) - min(samples) <= 10g
```

IO Board polling이 약 `0.8s`이므로 3개 샘플은 약 2.4초다. median을 사용해
한 프레임의 튐이나 손 접촉값이 종료값을 바꾸지 않도록 했다.

구체적인 흐름은 다음과 같다.

1. BOCPD가 기존과 동일하게 채널별 변화 segment와 시작 plateau를 만든다.
2. 냉동 removal 채널에서 trigger 종료 3개 sample의 median/span을 계산한다.
3. 종료 span이 10g 이하면 `종료 median - BOCPD 시작 plateau`를 해당 채널의
  최종 delta로 사용한다. trigger가 이미 변화 중에 시작될 수 있어 시작 3개 sample의
  span은 안정성 차단 조건으로 쓰지 않는다.
4. 중간 `WeightSegment`는 제거하거나 합산하지 않고, 비전 분석 시간창과 진단용으로
   그대로 유지한다.
5. 움직인 removal 채널의 종료 span이 10g을 넘으면 `final_delta_unstable`로
   판단한다. 이때 delta를 0으로 보내므로 불안정한 부호가 `unmatched_return` 또는
   반품 차감으로 확정되는 것을 막는다.
6. 반품(delta 양수)은 기존 `needs_return_stabilization` 계약을 그대로 우선한다.
   이번 보정으로 반품 재수집 흐름을 바꾸지 않았다.

### 저장되는 진단값

`TriggerTrace.loadcell_terminal_levels`와 세션 archive의
`triggers[].trace.loadcell_terminal_levels`에 채널별 다음 정보가 남는다.

```text
channel
start_median
end_median
start_span
end_span
```

종료 안정화에 실패하면 trace의 `reason_codes`에는 아래 값도 남는다.

```text
loadcell_final_delta_unstable
```

따라서 이후 `unmatched_return` 또는 `below_min_weight_change`가 나와도,
중간 segment뿐 아니라 실제 최종 delta가 어떤 시작/종료 프레임에서 계산됐는지
세션 YAML만으로 확인할 수 있다.

### 범위와 제약

- 적용 범위는 기본 `BOCPD` 냉동 경로다. 냉장 프로파일과 `plateau` 롤백 분석기는
  기존 동작을 유지한다.
- 추가 샘플 수집이나 동기 대기는 추가하지 않는다. 이미 trigger payload에 포함된
  샘플만 사용하므로 결제 지연은 늘지 않는다.
- 3개 시작/종료 샘플이 모두 있어야 median 안정성 판단을 한다. 빠른 취출처럼
  종료 샘플이 충분하지 않은 기존 BOCPD 경로는 기존 결과를 유지한다.
- `final_delta_unstable`은 잘못된 반품 확정을 막는 보호 장치다. 자동 재수집은
  현재 IO Board/상위 서비스 계약에 없으므로 이번 변경 범위에는 포함하지 않았다.

### 검증

로드셀 회귀 테스트를 추가했다.

- `0 -> +110 -> +320 -> -105`처럼 중간 변화가 있어도 BOCPD 시작 plateau와 종료
  median으로 `delta=-105g`가 되는지
- 종료 3개 샘플의 span이 10g을 넘으면 `final_delta_unstable`과 `delta=0`이 되는지
- 기존 빠른 취출 BOCPD 처리와 반품 stabilization 계약이 유지되는지

실행 결과:

```text
tests/test_ingest.py: 20 passed
tests/test_service.py tests/test_session_archive.py: 66 passed
```

## 변경 파일 및 Git 정보

- [crk_model/core/profiles.py](crk_model/core/profiles.py) — 냉동 종료 안정 span(10g) 설정
- [crk_model/ingest/loadcell.py](crk_model/ingest/loadcell.py) — 채널별 terminal median/span 자료형과 계산
- [crk_model/ingest/bocpd.py](crk_model/ingest/bocpd.py) — 냉동 removal final delta 보정 및 불안정 차단
- [crk_model/service/pipeline.py](crk_model/service/pipeline.py) — loadcell terminal 진단 trace 기록
- [crk_model/ledger/archive.py](crk_model/ledger/archive.py) — terminal 진단 YAML 저장
- [crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py) — fingerprint 중복 삭제 후 COMPLETE 대체 재판정
- [tests/test_ingest.py](tests/test_ingest.py), [tests/test_cross_zone.py](tests/test_cross_zone.py) — 현장 세션 및 로드셀 회귀 테스트

브랜치: `freeze-yoona`

최근 커밋:

```text
bd8f9ce cross_zone: restore replacement after duplicate suppression
da1ca5a test: preserve freezer field session regressions
57fd957 ingest: stabilize freezer final loadcell delta
```

---

# 2026-09-03 BOCPD 종료 안정성 오탐 수정 및 콤보 판정 미세 조정

## 1. BOCPD 종료 안정성 판단이 정상 취출을 오탐하던 문제

### 문제

앞선(2026-09-02) 종료 안정성 수정의 초기 구현은 시작 3개 샘플의 span도 `<= 10g`을
요구하고, 종료값을 `end_median - start_median`으로 계산했다. 그런데 trigger는
이미 무게가 변하는 도중에 시작될 수 있어서, 시작 3개 샘플 자체가 `0, -100, -110`처럼
아직 흔들리는 경우가 정상적으로 발생한다.

실제 로그(ses-13/ses-16/ses-17)에서 class 72 단독 취출(-110g)이 이 조건에 걸려
`final_delta_unstable`로 처리됐고, `delta=0`이 되어 비전 호출 자체가 스킵됐다.

### 수정

[crk_model/ingest/bocpd.py](crk_model/ingest/bocpd.py)에서 시작 span 조건을
제거했다. 이제 안정성 판단은 **종료 3개 샘플의 span만** 본다. 시작 기준값은
terminal 시작 median이 아니라 BOCPD가 찾은 채널의 첫 segment level
(`c.segments[0].level`)을 그대로 사용한다.

```text
0, -100, -110, ... (안정), 종료 median -110
-> start_span은 보지 않음, end_span만 <=10g면 delta=-110 확정
```

시작 구간의 흔들림은 원래부터 BOCPD segment 경계가 흡수하는 값이라, 별도
안정성 요건으로 다시 검사할 필요가 없었다.

### 검증

`tests/test_ingest.py`에 trigger가 무게 변화 도중 시작해도 오탐하지 않는지 확인하는
회귀 테스트(`test_freezer_accepts_a_trigger_that_starts_during_the_weight_change`)를
추가했다. 종료부만 불안정한 기존 회귀 테스트는 그대로 유지된다.

## 2. 확신 스냅 가드 문턱 조정 및 낮은 확신 챌린저 구제

### 문턱 하향: 0.95 -> 0.92

콤보가 확신 스냅(존 판정 COMPLETE + 고confidence)을 뒤집지 못하게 막는
`combo_override_max_conf` 기본값을 `0.95`에서 `0.92`로 낮췄다. 실측 판정
confidence 분포를 볼 때 0.92~0.95 구간의 스냅도 이미 충분히 확신 구간이라
판단해, 이 구간에서 콤보가 함부로 뒤집지 못하도록 보호 범위를 넓혔다.

### 낮은confidence 챌린저를 위한 좁은 구제 (`_strong_combo_override`)

문턱을 낮추면서 발생할 수 있는 부작용 — 실제로는 맞는 조합인데 챌린저
confidence가 문턱 바로 아래(예: 0.877)라 막히는 경우 — 를 위해
[crk_model/ledger/settler.py](crk_model/ledger/settler.py)에 좁은 예외를 추가했다.

다음을 모두 만족해야만 확신 스냅 가드를 우회한다.

- 콤보 총 개수가 스냅 개수와 같다
- 콤보 잔차가 스냅 잔차보다 최소 5g 더 낫다
- 콤보 안의 non-snap 챌린저 confidence가 `>= 0.85`
- 챌린저 득표가 스냅 클래스 득표의 `35%` 이상

네 조건을 모두 만족하면 `freezer_combo_override_strong_evidence` note를 남기고
콤보를 허용한다. 새 전역 문턱을 추가하지 않고 기존 파라미터만으로 판단한다.

- 검증: 76×2(스냅, 확신도 1.0) 취출이 실제로는 76+75였던 사례(잔차 5g -> 0g,
  75 confidence 0.877, 득표 7 vs top 19)를 재구성한 회귀 테스트로 확인했다.

## 3. 판정 기각 조합 제외 조건의 동률 표 예외

### 문제

`_vision_combo()`의 `rejected_by_judgment` 제외는 "이 존의 COMPLETE 판정이
이미 과금한 클래스보다 표가 많거나 같은 클래스"를 전부 걷어냈다
(`votes[cid] >= billed_votes`). 그런데 실제로는 판정이 그 클래스를 이겼다는
근거 없이, 우연히 과금 클래스와 **표가 같을 뿐**인 정당한 대체 후보까지
같이 제거되는 사례가 나왔다.

실사고(`ses-1-1788399283`): zone3가 cross-zone 재판정으로 class 71(표 8)을
COMPLETE 과금한 뒤, 실제 두 번째 상품인 class 72도 표가 똑같이 8이라는
이유만으로 `rejected_by_judgment`에 걸려 조합 후보에서 빠졌다. 그 결과
class 72가 누락되고 71×2로 확정됐다(정답은 71×1+72×1).

### 수정

`votes[cid] >= billed_votes` 조건을 `votes[cid] > billed_votes`로 좁혔다.
이제 과금 클래스보다 **더 많은** 표를 받은 클래스만 판정 기각으로 간주해
제외하고, 동률인 클래스는 나머지 자격 검사(ghost 제외, 다른 존 무게 뒷받침
제외, 최소 증거 하한, 무게 게이트)를 그대로 통과해야 콤보 후보로 남는다.
기존에 진짜로 판정이 이긴 클래스를 걸러내던 보호(`더 많은 표` 케이스)는
그대로 유지된다.

- 검증: 동률 표 후보가 다른 존 뒷받침 제외 이후에도 살아남아 정답 조합을
  구성하는 회귀 테스트를 추가했다(`test_combo_keeps_equal_vote_candidate_after_other_zone_exclusion`).
  `ses-1-1788399283`의 71/72 동률 표 실사고도 이 수정으로 해결된다.

## 검증

```text
tests/test_ledger.py: 36 passed
전체: 460 passed, 24 skipped
```

정적 검사(`get_errors`, `git diff --check`) 통과.

## 변경 파일

- [crk_model/ingest/bocpd.py](crk_model/ingest/bocpd.py) — 종료 안정성 판단에서 시작 span 조건 제거
- [crk_model/ledger/settler.py](crk_model/ledger/settler.py) — `_strong_combo_override()` 추가, `rejected_by_judgment` 동률 표 예외
- [crk_model/core/config.py](crk_model/core/config.py) — `combo_override_max_conf` 기본값 0.95 -> 0.92
- `freezer.env.example`, `refrg.env.example` — `MODEL__CLOSE__COMBO_OVERRIDE_MAX_CONF` 0.92로 변경
- [tests/test_ingest.py](tests/test_ingest.py), [tests/test_ledger.py](tests/test_ledger.py) — 회귀 테스트 추가
- [docs/04-configuration.md](docs/04-configuration.md), [crk_model/ledger/README.md](crk_model/ledger/README.md) — 새 문턱·예외 문서화

브랜치: `freeze-yoona` (커밋 전 로컬 변경 포함)

---

# 2026-09-03 (2차) 미해결 — 같은 zone 멀티트레이 공유 표 풀의 구조적 배제

## 문제 (ses-5)

zone2가 실제로는 70(70g)·69(95g) 두 상품을 각 트레이에서 하나씩 꺼냈는데,
`70×2`로 확정되고 69가 완전히 누락됐다. 무게는 게이트 안(69 DB 95g, 실측
~90g)이라 원인이 아니다.

## 원인

`_judge_tray_events()`는 트레이(채널)별로 자기 무게만 다르게 넣고, **비전
후보 풀(vote_summary)은 zone 전체가 공유**한다(영상 1개, YOLO 재실행 없음
— 기존 설계). `FreezerVisionFirstStrategy.solve()`의 자격 검사는

```python
eligible(cand): cand.vote_count >= single_share(0.5) * top_c.vote_count
                or (cand.confidence >= conf_override(0.9)
                    and cand.vote_count >= refit_share(0.1) * top_c.vote_count)
```

이 zone 공유 풀의 **전체 top 표수**를 기준선으로 삼는다. ses-5 zone2 공유
풀은 `74(71표, zone5 유출)·70(49표)·69(8표,conf0.84)`였는데, 74를 유출로
쳐서 페널티(α0.5)를 줘도 남는 기준선은 70의 49표다. `69`는 8표로
`0.5×49=24.5`에도, override 조건(`conf0.84 < 0.9`)에도 못 미쳐 **두 트레이
어디서도 애초에 후보 자격을 얻지 못한다** — 트레이가 물리적으로 분리돼
있어도 자격 판정 기준선은 zone 전체 공유라 한쪽 트레이의 강한 신호(70)가
다른 트레이의 약한 진짜 신호(69)를 무게와 무관하게 배제한다.

## 왜 안 고쳤나

- cross-zone 스킵 조건("오염 클래스가 과금 상품과 무관하면 재판정 생략")을
  완화해도 무의미하다 — 74를 제거해도 69는 70의 표에 눌려 여전히 자격
  미달이라, 이 zone2 사고의 진짜 원인은 74 유출이 아니라 **동일 zone 내
  표 풀 공유 구조 자체**였다.
- `eligible()`의 기준선(top_c)을 바꾸는 건 냉동 단일-종 판정 전체(멀티트레이
  아닌 일반 트리거 포함)가 공유하는 핵심 게이트라, 지금까지 고친
  session49·ses-1~ses-36 등 수십 건의 회귀 테스트가 이 경로를 통과한다 —
  건드리면 회귀 위험이 크다.
- 진짜 구조적 해법(트레이별 후보 풀을 시간/위치로 분리)은 신규 아키텍처가
  필요해 이번 범위를 벗어난다.

## 결론

코드 수정 없이 미해결로 남긴다. 두 상품이 한 zone의 서로 다른 트레이에서
동시에 나올 때, 표 수 차이가 크면(이번 8 vs 49) 약한 쪽이 무게와 무관하게
누락될 수 있다는 아키텍처 한계로 기록한다. 트레이별 후보 분리 기능을
설계할 여유가 생기면 다시 다룬다.

---

# 2026-09-11 결제 완전/불완전 판정을 confidence threshold 대신 judgment 상태로 전환

## 뭘 했나

edge-environment로 보내는 결제 페이로드가 지금까지는 zone별 `confidence`
평균값에 별도의 threshold를 걸어 완전/불완전 결제를 판단해야 했다. 이 값은
전략마다 스케일이 달라(`vision_only`는 confidence×0.7 상한, `freezer_vision_first`는
conf_override/margin 등 별도 로직) 임계값을 하나로 정하기 어려웠다.

이미 판정 단계에서 나오는 `JudgmentStatus`(`COMPLETE`/`PARTIAL`)가 각 전략이
튜닝한 기준(conf_override=0.9, partial_min_confidence=0.18 등)을 통과해 나온
결론이므로, confidence 재임계값 대신 이 상태를 그대로 zone 단위로 집계해
전달하도록 바꿨다.

## 판정 기준

zone 안에 결제 확정(COMPLETE/PARTIAL) 상태로 남은 이벤트 중 **하나라도
PARTIAL이면 그 zone 전체를 불완전결제(`partial`)로, 전부 COMPLETE(또는
무판정)면 완전결제(`complete`)로 처리한다.** 기존 confidence 평균 계산과
동일한 이벤트 집합(같은 zone·상품 있음·COMPLETE/PARTIAL)을 그대로 재사용해서
집계 기준이 흩어지지 않게 했다.

## 바뀐 내용

- [crk_model/core/types.py](crk_model/core/types.py) — `ZoneBasket`에
  `status: str`(기본값 `"complete"`) 필드 추가.
- [crk_model/ledger/settler.py](crk_model/ledger/settler.py) — zone별
  confidence 평균을 내던 이벤트 목록에서 상태도 함께 뽑아, PARTIAL이 하나라도
  있으면 `"partial"`을 zone status로 정한다. `_Basket.to_zone()`에 `status`
  파라미터 추가.
- [crk_model/gateway/state_machine.py](crk_model/gateway/state_machine.py) —
  `build_payment_payload()`의 zone별 딕셔너리에 `"status"` 필드 추가
  (기존 top-level `"status"`(`success`/`complete_no_products`)와는 별개 키라
  충돌 없음). 기존 `confidence` 필드는 그대로 유지 — edge가 점진적으로
  전환할 수 있게 했다.

## 냉장/냉동 공통 반영

`CloseSettler.solve()`와 `build_payment_payload()`는 냉동/냉장 전용 분기가
없고 `profiles`(FREEZER/REFRIGERATOR)만 주입받는 단일 경로라, 코드 한 곳만
고쳐도 두 프로파일 모두에 자동 적용된다.

## 검증

```text
461 passed, 24 skipped
```

기존 테스트 전부 통과(회귀 없음). zone 딕셔너리에 새 키를 추가하는 방식이라
기존 필드를 읽는 테스트/consumer는 영향받지 않는다.

---

# 2026-09-11 (2차) 냉장 CLOSE 조기 확정 — 워터마크가 유예를 생략해 매출 누락 (ses-63)

## 증상

냉장(cold) 실기 테스트 중, 추론은 전부 정상이었는데 **final close 시점에
product 정보가 비어 확정되고, 그 직후에야 추론 결과가 도착**하는 상황이
있었다. 사용자가 제공한 실제 서버 로그(2026-09-03)로 원인을 특정했다.

## 로그로 확인한 타임라인 (session ses-63-1788419901, zone 1)

```text
16:18:36.529  trg-92 수신 (트리거 1) — 무게 변화 미미
16:18:36.555  trg-92 처리 완료: judgment=no_detection (low_weight_skip), products=[]
16:18:38.710  CLOSE 도착 → queue_pending=0
16:18:38.712  FINALIZED: totalPrice=0 products=0   ← CLOSE로부터 단 2ms 만에 확정
16:18:41.785  trg-93 수신 (트리거 2, 진짜 상품)
16:18:46.698  trg-93 처리 완료: judgment=partial, products=[('BOX_LOTTE_PEPERO_ORIGINAL_46G', 3)]
16:18:46.698  "event rejected (session ses-63-1788419901 already finalized)"
```

CLOSE와 실제 확정 사이에 유예(grace) 없이 2ms 만에 끝났다는 것이 첫 단서였다.
설정상 `close_grace_s` 기본값은 3.0초인데 전혀 적용되지 않았다.

## 원인

[crk_model/gateway/state_machine.py](crk_model/gateway/state_machine.py)의
`MultiZoneGateway`는 CLOSE에 `expected_triggers`(엣지 워터마크 — Node가 존별
녹화 파일 수를 세어 보내는 값)가 오면, 그 값이 있다는 사실만으로 **CLOSE
유예 창(`close_grace_s`) 전체를 세션 단위로 생략**하도록 되어 있었다
(`if not self._watermark_set and self._close_grace > 0: ...`).

이 세션에서는 zone 1에 트리거가 1건(`trg-92`, no_detection)만 도착한
상태에서 Node가 CLOSE에 `expected_triggers={1: 1}`을 실어 보낸 것으로 보인다.
당시 트리거 2(`trg-93`, 진짜 상품)는 아직 인코딩 중이라 Node의 녹화 디렉터리
카운트에 잡히지 않았다. 배리어 입장에서는 "기대한 1건이 이미 다 도착했다"로
보여 그 즉시 워터마크가 유예를 생략시켰고, 인코딩이 끝나 3.075초 뒤 도착한
진짜 트리거는 "이미 확정된 세션"으로 rejected됐다 — products가 있는 상품이
결제에서 통째로 빠졌다(이슈 #8의 재발, 원인은 카메라 업로드 지연이 아니라
**Node의 워터마크 자체가 인코딩 중인 트리거를 셀 수 없다는 점**).

## 고친 내용

**워터마크는 이제 "도착 대기"만 좁히고, CLOSE 유예는 워터마크 유무와 무관하게
항상 별도로 적용한다.** 워터마크는 Node가 아는 만큼만 정확하고, 아직 도착하지
않은 트리거의 존재는 시간만이 알 수 있다는 원칙으로 되돌렸다.

- [crk_model/gateway/state_machine.py](crk_model/gateway/state_machine.py)
  - `poll()`의 유예 판단에서 `not self._watermark_set` 조건을 제거 —
    `close_grace_s > 0`이면 워터마크 유무와 무관하게 항상 유예를 거친다.
  - 더 이상 쓰이지 않는 `_watermark_set` 필드와 그 대입 코드를 제거.
  - `handle_close()`/`poll()` 주석을 이 사고(2026-09-03 ses-63) 기준으로 갱신.
- [crk_model/core/config.py](crk_model/core/config.py) — `close_grace_s`
  기본값을 `3.0` → **`5.0`**으로 상향. 실측 갭이 3.075초였는데 기존 3.0초
  기본값으로는(설령 유예가 정상 작동했더라도) 약 75ms 차이로 아슬아슬하게
  놓쳤을 상황이라 여유를 더 뒀다.
- `.env.example`, `refrg.env.example`, `freezer.env.example` —
  `MODEL__CLOSE__GRACE_S`를 동일하게 `5.0`으로 반영.
- [crk_model/gateway/README.md](crk_model/gateway/README.md),
  [docs/04-configuration.md](docs/04-configuration.md),
  [docs/05-operations.md](docs/05-operations.md) — "워터마크가 오면 유예
  생략" 서술을 "유예는 워터마크와 무관하게 항상 적용" 으로 갱신.

## 냉장/냉동 공통 반영

`MultiZoneGateway`는 냉동/냉장 전용 분기가 없는 단일 게이트웨이 코드 경로라
이번 수정도 코드 변경 없이 두 프로파일 모두에 자동 적용된다.

## 테스트

[tests/test_gateway.py](tests/test_gateway.py)에서:

- `test_seq_watermark_skips_grace` → 워터마크가 있어도 `close_grace_pending`을
  거친 뒤에야 확정되도록 수정.
- `test_expected_triggers_holds_until_arrival_then_finalizes` → 기대 트리거
  도착 후에도 유예가 남아 있음을 확인하도록 수정.
- 신규: `test_expected_triggers_undercount_second_trigger_still_finalizes_with_it`
  — ses-63 로그를 그대로 재현(1번째 no_detection만으로 워터마크 충족 →
  2번째 진짜 트리거가 유예 안에 도착 → 매출 누락 없이 포함).

```text
tests/test_gateway.py: 18 passed
전체: 462 passed, 24 skipped
```

정적 검사(`compileall`, `git diff --check`) 통과.

## 변경 파일

- [crk_model/gateway/state_machine.py](crk_model/gateway/state_machine.py) — 워터마크의 유예 생략 제거
- [crk_model/core/config.py](crk_model/core/config.py) — `close_grace_s` 기본값 3.0 → 5.0
- `.env.example`, `refrg.env.example`, `freezer.env.example` — `MODEL__CLOSE__GRACE_S=5.0`
- [tests/test_gateway.py](tests/test_gateway.py) — 워터마크/유예 관련 테스트 2건 수정 + 회귀 테스트 1건 추가
- [crk_model/gateway/README.md](crk_model/gateway/README.md), [docs/04-configuration.md](docs/04-configuration.md), [docs/05-operations.md](docs/05-operations.md) — 문서 갱신

## 참고: 근본 해결은 Node 쪽에도 남아 있음

`docs/08-handover.md`의 P2 항목("엣지 워터마크 Node 측 구현")이 이 사고와
직결된다 — Node가 CLOSE 시점에 "아직 인코딩 중인 파일"까지 포함해서 셀 수
있어야 `expected_triggers`가 진짜로 신뢰 가능한 신호가 된다. 이번 수정은
모델 쪽에서 워터마크를 과신하지 않도록 만든 방어이고, Node 쪽 카운팅 정확도
개선은 별도 협의가 필요하다.

---

# 2026-10-02 냉동 교차존 — 잔차 동률/열세 시 오염 후보가 조용히 살아남던 문제

## 뭘 확인했나

`ses-2`, `ses-4` 재테스트 로그를 다시 분석한 결과, 두 세션 모두 같은 계열의
문제였다 — 인접 zone의 실제 취출 장면이 카메라에 섞여 한 zone의 비전 후보
득표를 오염시켰고, 공교롭게 무게까지 맞아떨어져 기존 교차존 안전장치
(`_mutual_exemptions`, ④ 무게 모호성 게이트)가 둘 다 개입하지 않았다.

- **ses-2 zone2**: zone1·zone2가 같은 클래스(주먹밥)를 각각 -115g/-230g로
  청구했는데 둘 다 잔차가 정확히 0g(동률)이었다. `_mutual_exemptions`의
  동률 분기는 "무게로 못 가르면 둘 다 면제"라 zone2도 그대로 보호됐다.
  실제로는 zone2의 진짜 상품(청양만두, class74)이 20표로 자체 후보 풀에
  남아 있었는데도 손대지 않았다.
- **ses-4 zone5**: zone4(잔차 5g)·zone5(잔차 20g)가 같은 클래스(하겐다즈)를
  청구했다. zone5는 잔차 비교에서 이미 "면제 안 됨"으로 정확히 판별됐지만,
  진짜 상품(치즈버거, class74)이 모션 증거 부족으로 투표 자체에서 탈락해
  zone5의 vision_candidates에 아예 없었다. 그래서 ④ 무게 모호성 게이트가
  "경쟁 후보 없음 → 무게가 유일 해"로 보고 조용히 KEEP했다(관측 note도 없음).

## 이전 수정이 원인이었는지

`yoona.md` 전체 이력을 검토했다. 2026-08-28/2026-09-02에 추가된
`_fingerprint_duplicate_suppression()`(동일 지문·동일 개수 전용)과
2026-09-02 "대체 재판정" 기능은 이번 두 사례의 원인이 아니다 — 둘 다 개수가
다르거나(zone5 count2 vs zone4 count1) 지문이 정확히 일치하지 않아 애초에
그 경로가 작동 범위 밖이었다. 두 사례는 `_mutual_exemptions`/④ 게이트의
원래 설계("무게로 못 가르면 개입하지 않는다")가 의도한 보수적 동작의
연장선에서 드러난, 기존부터 있던 사각지대였다 — 2026-09-03(2차)에 기록한
"공유 표 풀 구조적 배제"와 같은 계열의 한계다.

## 고친 내용

[crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py)에 두 가지를
좁게 추가했다. 기존 `_mutual_exemptions`·`_repass_event`·
`_fingerprint_duplicate_suppression` 경로는 전혀 건드리지 않았다.

### 1. 잔차 동률 판별에 "자기 후보로 대체 가능한가" 추가

`_mutual_exemptions()`의 동률(`r1 == r2`, 또는 비교 불가) 분기에
`_tie_break_by_replaceability()`를 추가했다. cid를 뺀 자기 후보만으로 신뢰
가능한(confidence ≥ `source_conf_min`) COMPLETE 대체가 나오는 쪽은 "그
클래스가 자기 것이 아닐 수 있다"는 독립 증거를 가진 쪽이다. 정확히 한쪽만
대체되면 반대쪽(대체 불가)을 진짜 소스로 면제하고, 대체되는 쪽은 면제하지
않는다 — 둘 다 대체되거나 둘 다 안 되면 기존처럼 양쪽 다 면제(동작 무변경).

### 2. 마지막 안전망 `_residual_loser_resolution()`

`apply_cross_zone_penalty()`의 마지막 단계(기존 fingerprint 중복 제거 뒤)에
추가했다. 상호 강등 가드에서 면제받지 못한 zone이 모든 기존 패스를 거친
뒤에도 여전히 공유 클래스를 청구 중이면:

- cid를 뺀 자기 후보로 직접 재판정 — 신뢰 가능한 COMPLETE 대체가 있으면
  채택(ses-2 zone2 패턴: 대체 후보가 자기 풀에 살아있는 경우).
- 대체가 없으면, 자기 잔차가 base `count_gate`(n-scale 슬랙 미적용)를
  초과할 때만 그 청구를 제거한다 — 슬랙 없이는 원래 통과 못했을 약한
  적합만 제거 대상으로 삼는다(ses-4 zone5 패턴: 대체 후보 자체가 투표에서
  탈락해 없는 경우 — 새 상품을 추정하지 않고 오청구만 제거).

두 경로 모두 "대체 후보"를 `_credible_trial_replacement()`로 검증한다 —
라우터 COMPLETE 통과 + `source_conf_min` 이상 confidence + base count_gate
이내 잔차를 모두 요구해, 저confidence 노이즈 후보 하나가 합법적인 양쪽
판매(인접 zone이 실제로 같은 상품을 파는 경우)를 갈라놓지 않게 했다.

## 왜 안전한가

- 새 함수는 기존 `_trial_replacement_valid`/`windows_mutually_overlap`/
  `_judgment_residual`을 재사용한다 — 새 임계값은 `source_conf_min`(기존
  파라미터) 재사용뿐, 신규 파라미터는 추가하지 않았다.
- 1차 구현에서 `test_penalized_winner_still_wins`(합법적 양쪽 판매 보호)와
  `test_ses8_mutual_topology_field_fixture`(대체 불가 사례 무변경)가 모두
  실패했다 — 저confidence 단일 후보가 "대체 가능"으로 오판되던 게 원인이라,
  `_credible_trial_replacement()`에 `source_conf_min` 이상 요구 조건을
  추가해 두 테스트 모두 원래 동작대로 복구했다(ses8 사례는 흥미롭게도 원래
  GT가 class40이었는데도, conf 0.31이 기준 미달이라 여전히 "구제 경로
  없음"으로 보수적으로 남는다 — 과도한 교정보다 안전을 우선).
- 제거만 하고 새 상품을 추정하지 않는 기존 철학(R1 "하드 제외 금지",
  "미청구가 과청구보다 낫다")을 그대로 따른다.

## 검증

```text
tests/test_cross_zone.py: 40 passed
전체: 464 passed, 24 skipped (기존 462 passed 대비 신규 2건만 추가, 회귀 없음)
```

신규 회귀 테스트:

- `test_tie_break_exposes_zone_with_credible_own_alternative` — ses-2 zone2
  패턴 재구성, 청양만두로 올바르게 보정되는지 확인
- `test_residual_loser_without_credible_alternative_is_suppressed` — ses-4
  zone5 패턴 재구성, 대체 불가 시 오청구만 제거되는지 확인

정적 검사(`compileall`, `git diff --check`) 통과.

## 남은 한계

ses-4 zone5의 진짜 정답(치즈버거)은 이번 수정으로도 복구되지 않는다 — 모션
증거 부족으로 투표 자체에서 탈락한 상품은 판정/정산 계층에서 안전하게
추정해 끼워 넣을 근거가 없다(기존 "안 잡힌 상품을 억지로 끼워넣지 않는다"
원칙 유지). 이번 수정은 **잘못된 상품(하겐다즈)이 과청구되는 것만** 막는다
— 진짜 원인 해결은 perception 계층(모션 변위 증거/투표 집계)의 별도 점검이
필요하다.

## 바뀐 파일

- [crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py) —
  `_tie_break_by_replaceability()`, `_credible_trial_replacement()`,
  `_residual_loser_resolution()` 추가, `_mutual_exemptions()`/
  `apply_cross_zone_penalty()` 시그니처에 이들을 배선
- [tests/test_cross_zone.py](tests/test_cross_zone.py) — 회귀 테스트 2건 추가

---

# 2026-10-02 (2차) Node 결제 status — "애매한 COMPLETE"도 불완전결제로 보고

## 요청 배경

2026-09-11에 zone 결제 status를 confidence threshold 대신 judgment 상태
(COMPLETE/PARTIAL)로 집계하도록 바꿨는데, COMPLETE 전략이 채택했더라도 근거가
애매했던 경우(예: ses-24 zone1 `freezer_vision_first_single(conf=0.72)
runner_up=class66(conf=0.72,votes=2)` — 채택 후보와 경쟁 후보의 confidence가
사실상 동률)까지 그대로 `"complete"`로 Node에 보고되고 있었다. "비전·무게가
1단계부터 모두 명확히 일치한 경우에만 complete, 조금이라도 애매하면 다른
값으로" 요청에 따라 보완했다.

## 고친 내용

[crk_model/ledger/settler.py](crk_model/ledger/settler.py)에 `_is_ambiguous_complete()`를
추가하고, `CloseSettler.settle()`의 zone status 집계에 연결했다.

- COMPLETE로 채택된 상품의 vision_candidates confidence와, 채택되지 않은
  최상위 경쟁 후보(runner-up)의 confidence 차이가 `ambiguous_runner_up_margin`
  (기본 0.03) 미만이면 "애매한 COMPLETE"로 본다.
- 판정 자체(상품/개수, `judgment.status`)는 전혀 바꾸지 않는다 — Node로 나가는
  `zones[].status`만 내려보낸다(결제 보고 전용 신호. 이후 2차 수정으로
  `"partial"`이 아니라 `"review"`라는 별도 중간 등급으로 분리됐다 — 아래
  2026-10-02(3차) 참조).
- 경쟁 후보가 아예 없으면(vision_candidates에 대안 자체가 없음) 동률을 판단할
  근거가 없으므로 애매함으로 보지 않는다 — 기존 "complete" 유지.
- 발동 시 `zoneN:ambiguous_runner_up_complete:trigger_ts=...` note를 남겨
  아카이브에서 왜 불완전결제로 내려갔는지 추적 가능하게 했다.
- 새 파라미터 `ambiguous_runner_up_margin`(`CloseSettler` 생성자) +
  `MODEL__CLOSE__AMBIGUOUS_RUNNER_UP_MARGIN`(기본 0.03) — 기존
  `combo_override_max_conf` 등과 같은 배선 방식.

## 검증

```text
tests/test_ledger.py: 신규 2건(확신 COMPLETE는 complete 유지 / 동률 COMPLETE는
partial로 보고 + 상품·개수 불변) 추가
전체: 466 passed, 24 skipped (기존 464 대비 신규 2건만 추가, 회귀 없음)
```

정적 검사(`compileall`, `git diff --check`) 통과.

## 바뀐 파일

- [crk_model/ledger/settler.py](crk_model/ledger/settler.py) — `_is_ambiguous_complete()`
  추가, `CloseSettler` 생성자에 `ambiguous_runner_up_margin` 파라미터 추가,
  zone status 집계에 연결
- [crk_model/core/config.py](crk_model/core/config.py) — `close_ambiguous_runner_up_margin`
  설정 + `MODEL__CLOSE__AMBIGUOUS_RUNNER_UP_MARGIN` env 배선
- [crk_model/service/model_service.py](crk_model/service/model_service.py) —
  `CloseSettler` 생성 시 새 설정 전달
- [tests/test_ledger.py](tests/test_ledger.py) — 회귀 테스트 2건 추가

---

# 2026-10-02 (3차) 결제 status 3단계 세분화 — complete/review/partial

## 요청 배경

"애매하면 partial이나 다른 값으로" 요청에 이어, "status를 더 다양하게 해도
좋을 거 같다 — 정도에 따라 구분"이라는 후속 요청이 왔다. 2차 수정에서는
애매한 COMPLETE를 그냥 `"partial"`로 합쳐 보냈는데, 이러면 "개수/무게 자체가
미검증인 진짜 PARTIAL"과 "판정은 COMPLETE인데 비전만 근소하게 애매했던
경우"가 Node 입장에서 구분이 안 됐다. 둘은 운영상 심각도가 다르므로 등급을
나눴다.

## 고친 내용

[crk_model/ledger/settler.py](crk_model/ledger/settler.py)에 결제 보고 전용
상수 `PAYMENT_STATUS_REVIEW = "review"`를 추가하고, zone status를 3단계
우선순위로 재집계했다(심각한 쪽이 우선):

1. **`"partial"`** — zone 내 결론난 판정 중 하나라도 실제 `JudgmentStatus.PARTIAL`
   (개수/무게 자체가 미검증)
2. **`"review"`**(신규) — 전부 COMPLETE지만, 그중 하나 이상이 애매한 COMPLETE
   (`_is_ambiguous_complete`로 판별 — 채택 후보와 runner-up의 confidence 차이가
   `ambiguous_runner_up_margin` 미만)
3. **`"complete"`** — 그 외(비전·무게가 1단계부터 명확히 일치)

같은 zone에 1)과 2)가 동시에 있으면 더 근본적인 문제인 `"partial"`이 우선한다.
`PAYMENT_STATUS_REVIEW`는 `JudgmentStatus` enum 멤버가 아니라 결제 보고
전용 문자열 상수로 분리했다 — 내부 판정 로직 어디에서도 이 값으로 분기하지
않는다(순수 Node 보고용).

## 검증

```text
tests/test_ledger.py: 기존 "동률 COMPLETE → partial" 테스트를 "→ review"로
갱신 + 우선순위 테스트(PARTIAL과 review가 같은 zone에 있으면 partial 승리) 신규 추가
전체: 467 passed, 24 skipped (기존 466 대비 신규 1건, 회귀 없음)
```

정적 검사(`compileall`, `git diff --check`) 통과.

## 바뀐 파일

- [crk_model/ledger/settler.py](crk_model/ledger/settler.py) — `PAYMENT_STATUS_REVIEW`
  상수 추가, zone status 3단계 우선순위 재집계
- [crk_model/core/types.py](crk_model/core/types.py) — `ZoneBasket.status` 문서화 갱신
- [crk_model/gateway/state_machine.py](crk_model/gateway/state_machine.py) —
  결제 payload 주석 갱신
- [tests/test_ledger.py](tests/test_ledger.py) — 기존 테스트 1건 갱신(review
  기대값) + 우선순위 회귀 테스트 1건 추가

---

# 2026-10-19 냉동 교차존 — 멀티아이템 오염 재판정이 비오염 상품까지 소거하던 문제

## 뭘 확인했나

실기 세션 `ses-7-1791346368` 분석 요청(오라클: 1층 주먹밥(72)+한맥불벅(66),
2층 하겐다즈(69), 3층 제로아이스(70), 4층 청양만두(74))에서, 1층(zone1)만
최종 0건(`products: []`, `confidence: 0.0`)으로 내려갔다. vision은 72를
conf 0.91·21표로 정상 탐지했는데도 결과가 비었다 — 교차존 보정 단계의
연쇄 작용이 원인이었다.

1. zone1 1차 판정(multi_tray, PARTIAL)은 66×1 + 70×2로 확정됐다. 70은 사실
   zone3가 거의 동시에 취출한 제로아이스의 카메라 유출표(99표, conf 1.0)였고,
   `FreezerVisionFirstStrategy`는 설계상 "무게로 정체성을 선택하지 않고
   득표 서열을 신뢰"하므로 72(21표)가 70(99표)에 밀려 처음부터 후보에서
   빠졌다.
2. `_repass_event()`의 soft 페널티(α=0.5)가 70의 득표를 99→49.5로 깎았지만
   여전히 72(21)·66(32)보다 높아 서열이 안 바뀌었다. 재판정은 "같은 70
   클래스, 수량만 2→4"로 재확정했는데, 이 결과를 그대로 채택하면서 원
   판정에 같이 있던 66까지 통째로 덮어써 사라졌다.
3. 마지막 안전망 `_residual_loser_resolution()`이 "zone1의 70 청구는
   zone3가 진짜 출처"라고 정확히 판별해 제거했지만, 이 시점엔 70 하나만
   남아 있어 제거 후 아무것도 남지 않았다 — 최종 0건.

## 고친 내용

[crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py)의
`_repass_event()` 한 곳에만 분기를 추가했다. `FreezerVisionFirstStrategy`
(투표·조합 선정 로직), 실시간 멀티트레이 파이프라인, 다른 교차존 안전장치
(`_mutual_exemptions`, `_fingerprint_duplicate_suppression`,
`_residual_loser_resolution`)는 전혀 건드리지 않았다.

soft 페널티 재판정(`rejudged`)이 COMPLETE로 성공해도, 결과가 **여전히
페널티 대상 클래스(`penalized`)를 포함**하면("오염 클래스가 득표 우위를
유지한 채 수량만 바뀐 것") 그 결과를 통째로 채택하지 않는다. 대신 기존에
있던 "재판정 실패 시" 경로와 동일한 방식으로, 원 판정(`e.judgment`)에서
`penalized`에 속한 멤버만 제거하고 나머지(66)는 보존한다
(`+cross_zone_contamination_pruned`, 남는 게 없으면
`cross_zone_contaminated_partial_suppressed`로 기존처럼 NO_DETECTION).

## 왜 안전한가

- 신원을 "다시 선택"하는 로직이 아니라 "이미 다른 zone의 확정 판정과 겹친
  것으로 검증된 특정 class_id만 소거"하는, 기존에 이미 쓰이던 패턴을 한
  분기 더 적용한 것뿐이다. top 투표자가 아닌 후보를 conf만으로 조합에
  새로 들이는 로직은 추가하지 않았다 — 그런 방식은 오염 후보도 흔히
  conf 1.0으로 나오기 때문에(카메라 유출이어도 YOLO 인식 자체는 정확하다)
  오히려 이번 사고와 같은 유형의 오탐을 재도입할 위험이 있어 의도적으로
  배제했다.
- `demoted=X:adopted=Y` 패턴을 쓰는 기존 테스트 3건(`test_doc_scenario_
  rejudges_zone2`, `test_ses_36_...`, `test_partial_original_is_rejudged_
  to_weight_fit`)은 모두 Y가 X와 다른 클래스라 새 분기(`still_contaminated`)
  조건에 걸리지 않아 영향이 없다 — 개별 확인함.
- 새 분기는 실기 수치(zone1 PARTIAL 66×1+70×2, zone3/4/2 COMPLETE)로
  재구성한 회귀 테스트로 먼저 "수정 전 → 동일하게 0건 재현"을 확인한 뒤,
  수정을 적용해 "66 보존"으로 바뀌는 것까지 검증했다.

## 검증

```text
tests/test_cross_zone.py: 신규 1건(TestSes7Zone1MultiItemPreservedAfterPenalty) 추가,
수정 되돌리면 동일 테스트가 실기와 같은 0건(NO_DETECTION)으로 재현되는 것 확인
전체: 468 passed, 24 skipped (기존 467 대비 신규 1건만 추가, 회귀 없음)
```

정적 검사(ruff) 통과 — 신규 코드에서 추가된 lint 오류 없음(기존부터 있던
무관 항목 2건 제외).

## 남은 한계

이번 수정은 "0건 → 66만 과금"까지만 복구한다. 72(주먹밥)까지 완전히
되살리려면 CLOSE 시점 교차존 보정이 실시간 트리거의 멀티트레이 세그먼트
분할(`crk_model/service/pipeline.py`의 `TriggerPipeline`, 채널별 재시도·풀
상태와 강하게 결합)을 재구성해야 하는데, 범위가 크고 리스크가 높아 이번
"기존 동작 최대한 유지" 요청 범위에서는 보류했다. 사용자 확인 후 이번
안전한 수정 선에서 마무리하기로 함.

## 바뀐 파일

- [crk_model/ledger/cross_zone.py](crk_model/ledger/cross_zone.py) —
  `_repass_event()`에 `still_contaminated` 분기 추가(오염 멤버만 소거,
  비오염 상품 보존)
- [tests/test_cross_zone.py](tests/test_cross_zone.py) —
  `TestSes7Zone1MultiItemPreservedAfterPenalty` 회귀 테스트 1건 추가

---

# 2026-11-10 냉동 다른 층 반납 정산과 Y축 방향 진단 1차 구현

작업 브랜치는 `freeze-yoona`다. 이번 단계는 기존 무게 기반 반납 정산을
보완하고, 제안한 Y축 방향을 실제 영상과 대조할 수 있도록 기록하는 범위다.
Y축 방향만으로 반납을 확정하거나 결제 수량을 변경하지 않는다.

## 다른 층 반납 정산

기존에는 다른 층 반납을 차감한 뒤 냉동 CLOSE 재solve가 출발 층의 관측
net만 보고 수량을 복구했다. 2개 취출 후 다른 층에 1개를 반납해도 2개가
청구되는 합성 입력으로 재현했다. 또한 반납층에서 다시 취출하면 그 층의
관측 net이 0이 되어 해당 취출이 소거될 수 있었다.

이제 냉동끼리는 시간순으로 동존 반납을 먼저 처리하고, 실패하면 이미
취출된 다른 층의 장바구니에서 무게가 맞는 단품 또는 2품 합을 차감한다.
이동이 성립하면 다음 보정을 2층 net 보정과 4층 냉동 재solve에 함께 전달한다.

```text
정산용 net = 관측 net + 다른 층에 반납한 무게 - 다른 층에서 반납받은 무게

1층: 200g 취출, 2층으로 100g 반납 -> 관측 -200g, 정산용 -100g
2층: 100g 반납받음                -> 관측 +100g, 정산용    0g
2층: 반납받은 상품을 다시 취출    -> 관측    0g, 정산용 -100g
```

보고용 `weight_delta`와 원본 이벤트는 관측값을 유지한다. 냉동끼리의 미매칭
반납을 마지막 교차존 패스에서 미래 취출과 다시 연결하지 않는다. 냉장만의
정산 순서와 잠정 집계의 동존 매칭은 기존 동작을 유지한다.

## Y축 방향 진단

`motion_direction.py`를 추가해 냉동 상품 트랙의 bbox 중심 Y좌표를 구간별로
분석한다. 기본값은 영상 보정 전의 진단용 값이다.

- 관측 3회 이상, 구간 변위 20px 이상
- Y 감소는 `take_candidate`, Y 증가는 `return_candidate`
- 양방향 구간이 있으면 `mixed`, 충분한 증거가 없으면 `unknown`
- 3px 흔들림 허용, 극점에서 10px 역행하면 반대 방향 구간 시작
- 게이트 스킵 포함 디코드 위치에서 12프레임 넘게 끊기면 구간 분리
- 카메라와 상품 트랙별로 독립 기록, 손 자체에는 상품 방향을 부여하지 않음

아카이브의 기록 위치:

```text
trace.vote_summary.motion_evidence.<camera>.<class_id>.track_detail[].y_direction
```

방향별 `first/last/obs/start_y/end_y/delta_y`를 남긴다. 왕복은 처음과 마지막
좌표가 같아도 2구간으로 기록한다. 트랙 상세는 기존처럼 관측 상위 8개이고,
트랙당 구간은 8개까지 기록하며 전체 개수는 `segment_count`에 남긴다.
모션 증거가 꺼져 있거나 저무게 스킵으로 영상 추론이 생략되면 방향 진단도 없다.

## 검증

전체 회귀 테스트: `500 passed, 24 skipped`.

추가 검증은 다른 층 전량/일부/2개 반납, 반납층 재취출, 연속 이동, 미래
취출과의 오매칭 방지, 동존 우선, 무게 노이즈, 취출/반납/왕복 방향,
흔들림·짧은 관측·가림 공백, 빈손, 카메라별 독립성, 방향 진단의 투표·판정
무영향을 포함한다. 검증 입력은 합성 데이터이며 실제 장치 영상 재생은 아니다.

## 다음 영상 검증

취출만, 같은 층 반납, 다른 층 반납, 2개 중 1개 반납, 빈손 진입, 꺼냈다가
다시 넣기, 들고 지나가기, 가림 후 재등장을 카메라별로 확인한다.
실제 출입구/선반 위치에 맞춰 0/250px 경계와 이동 임계값을 보정해야 한다.

현재 다른 층 반납은 기존 무게 매칭을 사용하므로 무게가 유사한 다품종의
정체성을 보장하지 않는다. 여러 출발 층에 같은 SKU가 있으면 물리 인스턴스의
원래 층도 무게만으로 구분할 수 없다. 손과 상품의 동행, 놓임·안정 무게 증가,
방향 구간과 세션 취출 상품 이력을 연결하는 판정은 후속 단계다.
한 트리거의 취출·반납 합이 저무게 스킵 범위인 경우도 현재 방향 진단 대상이
아니므로, 영상 기반 동작 판정을 활성화할 때 함께 다뤄야 한다.

## 실영상 검증을 위한 분석 도구 연결

`analyze-sessions --session` 기본 출력에서도 Y축 후보와 방향별 프레임 구간,
시작/종료 Y좌표, 변위, 관측 수를 확인할 수 있게 했다. 전체 리포트에는 카메라별
후보 상태를 집계하고, JSON의 `y_direction.records`에는 세션·존·트리거 인덱스와
영상 경로를 함께 기록한다. 입력 아카이브와 결제 결과는 변경하지 않는다.

공유 영상을 받은 여러 트리거와 양 카메라의 관측은 중복을 포함한다.
이 관측 수를 상품 개수로 사용하지 않는다. 최종 청구 0개인 세션에도 취출 후
반납 동작이 있을 수 있으므로 기존 과금 정답 라벨로 방향 정확도를 계산하지 않는다.
`unknown`은 방향 진단을 했으나 증거가 부족한 상태이며, 진단 필드가 없는
미기록 트리거(구버전/기능 꺼짐/추론 생략 등)와 구분한다.

### 장치에서 확인할 준비

이번 변경 코드가 적용된 장치에서 아래 설정을 확인하고 테스트를 기록한다.
이 작업에서는 장치 배포나 원격 실행을 하지 않았다.

```text
MODEL__MACHINE__CABINET_TYPE=freezer
MODEL__VISION__MOTION_EVIDENCE=1
MODEL__SESSION__SAVE_DETECTIONS=1
```

`SAVE_DETECTIONS`는 bbox 오버레이 검증용이다. 기존 `freezer.env.example`에는
이미 활성화되어 있다. 영상과 YAML/JSON 아카이브를 함께 보관한다.

### 동작별 대조 순서

| 동작 | 확인할 Y축 구간 | 기대 최종 청구 |
|---|---|---|
| A 1개 취출 후 종료 | `take` | A 1개 |
| A 1개 취출 후 같은 층 반납 | 취출·반납 구간, 관측되면 `mixed` | A 0개 |
| A 1개 취출 후 다른 층 반납 | 출발 영상 `take`, 반납 영상 `return` | A 0개 |
| A 2개 취출 후 다른 층에 1개 반납 | 취출·반납 방향과 이력 상쇄 | A 1개 |
| 빈손을 넣었다 뺌 | 상품의 취출/반납 후보가 생기는지 확인 | 0개 |
| 꺼내려다가 다시 넣음 | 왕복 구간 또는 저무게 스킵 여부 | 0개 |

표의 구간은 영상 대조 대상이며, 저무게 스킵·가림·미검출이면 기록되지 않을 수 있다.
카메라별로 확인하고, 잘못된 방향/왕복 누락/빈손 오탐을 구분해 메모한다.

### 확인 명령

아래 `SESSION_ID`를 실제 세션 ID로 바꾼다. `--dir`에는 날짜 폴더들의 상위인
아카이브 루트를 지정한다. 영상 경로가 장치 경로라면 `render-session --map`으로
로컬 경로에 연결한다.

```bash
.venv/bin/analyze-sessions --dir data/sessions --session SESSION_ID
.venv/bin/analyze-sessions --dir data/sessions --json
.venv/bin/render-session SESSION_ID --dir data/sessions
```

이 단계의 추가 분석 도구 테스트는 6개이며, 분석 도구 테스트 28개가 통과했다.
전체 회귀는 `506 passed, 24 skipped`, 변경 코드 정적 검사와 `git diff --check`도 통과했다.
현재 저장소에는 실영상/세션 아카이브가 없어 실제 동작 검증과 임계 보정은 아직
수행하지 않았다. 새 코드의 진단이 없는 과거 로그는 원본 영상·프레임 검출 등
보유 자료를 먼저 확인한 후 별도 재생 범위를 정한다.

---

# 2026-11-12 냉동 상단 top + 45도 경사 side의 시점별 설정

아래는 최초 분리 구현 기록이다. env 항목의 최종 목록은 뒤의 "설정 간소화"를 따른다.

냉동 side는 맨 상단 top 카메라의 바로 옆에서 약 45도 각도로 같은 동작을
촬영한다는 장착 정보를 반영했다. 기존에도 side 상품은 추론했지만 두 영상에
동일한 Y 이동 방향·20px 임계·공통 ROI를 적용했다. 이제 카메라별로 설정한다.
장착 각도 45도로부터 영상 좌표의 45도 회전을 추정하거나 강제 보정하지 않는다.

## 동작 방향과 반납 경계

`MODEL__VISION__FREEZER_TOP_*`와 `MODEL__VISION__FREEZER_SIDE_*`에 다음 항목을 추가했다.

| 항목 | 기본값 | 의미 |
|---|---|---|
| `DIRECTION_AXIS` | `y` | bbox 중심에서 분석할 축 `x` 또는 `y` |
| `RETURN_DIRECTION` | `increasing` | 선택 좌표가 증가하면 반납 후보. `decreasing`이면 반대로 해석 |
| `DIRECTION_MIN_DISPLACEMENT_PX` | `20.0` | 해당 시점의 최소 이동량 |
| `RETURN_BOUNDARY_PX` | 미설정 | 해당 시점의 선택 축에서 동작 경계 통과 진단 |

공통 `MODEL__VISION__FREEZER_DIRECTION_MIN_OBSERVATIONS=3`과
`MODEL__VISION__FREEZER_DIRECTION_BOUNDARY_MARGIN_PX=10.0`도 추가했다.
예를 들어 경계240/여유10/반납 increasing이면 중심 좌표가 230 이하에서
250 이상으로 이동한 구간에 `boundary_crossed=true`가 기록된다.
반대로 이동하면 취출 통과다. 경계 미설정은 통과 여부 `null`이며 방향 관측은 계속한다.
방향 후보는 충분히 움직였으면 경계 미통과(`false`)여도 기록될 수 있다.

새 냉동 예시는 top 경계를 `240.0`으로 두고 side 경계는 빈 값으로 남겼다.
240은 초기 검증 후보이며 실측으로 확정한 값이 아니다. side 영상에서 동일한
반납이 Y 감소로 보이면 `SIDE_RETURN_DIRECTION=decreasing`으로 조정하고,
주 이동이 X축일 때만 `SIDE_DIRECTION_AXIS=x`를 쓴다. 장착 각도만 보고 선택하지 않는다.

방향/경계 진단은 투표·상품 판정·반납 정산·결제 수량에 사용하지 않는다.
기존 무게 기반 반납 상쇄는 계속 사용한다. 다품종의 유사 무게 문제와 손·상품
동행/놓임을 이용한 반납 확정은 이 변경으로 해결됐다고 간주하지 않는다.

## 시점별 ROI

`FREEZER_TOP_ROI_VERTICAL_REGION`, `FREEZER_SIDE_ROI_VERTICAL_REGION`과
각각의 `ROI_Y_SPLIT`을 추가했다. 모두 `MODEL__VISION__` 접두사를 붙인다.
기본 `inherit`/빈 값이면 기존 공통 `FREEZER_ROI_VERTICAL_REGION=upper`,
`FREEZER_ROI_Y_SPLIT=350.0`을 상속한다. 따라서 새 override를 설정하지 않으면
상품 검출을 남기는 영역은 기존과 같다.

카메라별 region은 `upper/lower/off`로 바꿀 수 있다. side 수직 ROI가 켜져
있으면 기존처럼 side X ROI는 생략한다. side 수직 ROI를 off로 바꾸면
`SIDE_ROI_MAX_CENTER_X`가 다시 적용된다(냉동 예시값 480).
이 기능은 냉동 `dual_top_proxy`에서만 적용하며 냉장 ROI 경로는 유지한다.

**ROI 경계는 검출을 제거하고, RETURN_BOUNDARY는 이동 구간을 진단한다.**
ROI를 좁히면 방향 분석 전에 필요한 궤적이 사라질 수 있으므로 각각 조정해야 한다.

## side 손 추론과 기록

냉동 예시의 `MODEL__VISION__SIDE_HAND_ENABLED=1`로 side에서도 손을 추론한다.
이 옵션은 기존 손 래치와 손 근접 `hand_path` 필터도 활성화하므로, 방향 진단과
달리 검출 후보/판정에 영향을 줄 수 있다. 손 가림·오검출 시 상품 누락 여부를
영상으로 확인하고 필요하면 `0`으로 되돌린다. 코드의 기본값은 기존 `False`다.

Y축 기록은 기존 `track_detail[].y_direction`을 유지하고, X축은
`track_detail[].motion_direction`에 기록한다. `analyze-sessions` 기본 출력은
선택 축·반납 방향·경계·구간 변위·경계 통과를 표시한다. JSON 리포트의
`y_direction.records` 키는 기존 소비자 호환을 위해 유지하며 내부 `axis`로 X/Y를 구분한다.
양쪽 시점의 관측은 물리 상품 개수로 사용하지 않는다.

## 검증

합성 장면에서 top의 Y 증가와 side의 X 감소를 같은 반납 후보로 인식하고,
각 경계를 통과하는지 확인했다. env → Settings → ModelService → 필터/트랙
전체 배선, 양 카메라 추론과 side 손 기록, 시점별 ROI/임계/방향, 경계 여유,
냉장 경로 보존, 잘못된 설정 기동 실패, 방향 설정 변경의 판정 무영향을 검증했다.

```text
534 passed, 24 skipped
변경 코드 ruff 검사 통과
git diff --check 통과
```

실제 장치 영상으로 side 축·반납 방향·경계·ROI를 보정한 결과는 아니다.
장치 배포와 원격 실행은 수행하지 않았다.

## 설정 간소화 — 기존 ROI와 반납 경계 구분

카메라 보정용 신규 env를 14개에서 6개로 줄였다. 각 항목 바로 위에 적용 시점,
축·단위, 빈 값 의미와 예시를 주석으로 적었다. 기존 설정과의 차이는 다음과 같다.

| 변수 | 하는 일 | 현재 냉동 예시에서 적용 |
|---|---|---|
| `FREEZER_ROI_Y_SPLIT` | 냉동 상품 검출의 공통 Y 영역 제한 | upper/350으로 top·side의 중심 Y ≤ 350 유지 |
| `TOP_ROI_Y_SPLIT` | TOP_ROI_ENABLED이고 무게 변화가 0이 아닐 때 top 중심 Y ≥ 경계만 유지 | TOP ROI가 꺼져 있고 냉동 ROI가 우선하므로 미사용 |
| `SIDE_ROI_MAX_CENTER_X` | side 중심 X ≥ 경계인 상품 검출 제외 | 냉동 side 수직 ROI가 켜져 있어 미사용. 수직 ROI off 시 대체값480 유지 |
| 새 `FREEZER_SIDE_ROI_Y_SPLIT` | side 검출 Y 경계만 따로 보정 | 빈 값이면 공통350 사용 |
| 새 `FREEZER_*_RETURN_BOUNDARY_PX` | 추적 구간의 반납/취출 경계 통과 진단 | 검출을 제거하지 않으며 결제에도 미사용 |

모든 변수에는 `MODEL__VISION__` 접두사가 붙는다.

남긴 신규 설정:

```text
FREEZER_SIDE_ROI_Y_SPLIT
FREEZER_SIDE_DIRECTION_AXIS
FREEZER_SIDE_RETURN_DIRECTION
FREEZER_SIDE_DIRECTION_MIN_DISPLACEMENT_PX
FREEZER_TOP_RETURN_BOUNDARY_PX
FREEZER_SIDE_RETURN_BOUNDARY_PX
```

제거한 신규 env 8개는 top/side 각각의 `ROI_VERTICAL_REGION`, top의 `ROI_Y_SPLIT`,
top의 `DIRECTION_AXIS`·`RETURN_DIRECTION`·`DIRECTION_MIN_DISPLACEMENT_PX`, 공통
`FREEZER_DIRECTION_MIN_OBSERVATIONS`·`FREEZER_DIRECTION_BOUNDARY_MARGIN_PX`다.
env 로더·Settings·서비스 배선에서도 제거했다. top은 기존 공통 ROI와 Y축 증가=반납,
최소 이동20px를 사용한다. 3회 관측과 경계 여유10px는 `MotionDirectionConfig`의
코드 기본값으로 관리한다. side ROI 유지 방향은 기존 공통 upper/lower/off를 사용한다.

냉동 예시에서 꺼져 있어 사용하지 않는 `TOP_ROI_Y_SPLIT` 할당도 제거했다.
기존 TOP ROI 기능과 냉장 `.env.example`의 해당 변수는 유지했다. side X ROI는
냉동 수직 ROI off 시의 기존 대체 동작을 보존하기 위해 예시값480을 유지했다.
예시만 바꿔도 기기 설정이 바뀌지는 않으므로, 기존 기기 `.env`에 제거한 신규
변수가 있다면 함께 정리해야 한다.

간소화 후 전체 검증은 `532 passed, 24 skipped`다. 제거한 env 항목의 검증 사례를
정리했고, 코드의 방향/경계 검증은 유지했다. 냉장·냉동 env 예시를 각각 읽어
서비스가 초기화되는지 확인했으며, side ROI만 200으로 바꾸면 top은 유지하고
side만 해당 영역 검출을 제외하는 것도 확인했다. 변경 코드 ruff와
`git diff --check`가 통과했다.

# 2026-11-12 냉동 반납 상품 추론과 행동별 정산 연결

이 절은 당시의 행동별 정산 구현 기록이다. 뒤의 기존 무게 처리 복원으로 일부 철회됐으며,
현재 처리 기준은 [2026-11-18 기록](#freezer-20261118)을 따른다.

## 변경한 처리

- 반납 방향으로 이동한 상품 영상에서 종류를 판정하고, 안정된 무게 증가로 수량을 검증한다.
- 같은 물체에서 클래스가 깜빡이는 것을 별도 상품으로 세지 않도록 클래스 무관 튜브의
  구간별 종류 우세를 확인한다. 기본 관측 3회와 2:1 우세를 코드에서 관리한다.
- 카메라 경계가 지정돼 있으면 실제 경계 통과를 요구한다. top/side는 정체성 증거를
  함께 제공하며 두 카메라/트랙 수를 상품 수량으로 세지 않는다.
- 여러 종류 취출이 경계 통과로 확인되면 각 종류를 포함해 수량을 검증한다.
  A100g+B105g를 A×2로 축약하지 않는다. 가능한 수량 배분이 여럿이면 보류한다.
- `FreezerAction`에 부호별 무게와 판정을 보존한다. CLOSE는 시간순 취출 이력에서
  같은 SKU만 차감한다. 같은 층의 다른 SKU를 무게로 대신 차감하지 않는다.
- 다품목/3개 이상 반납과 여러 출발 층에 나뉜 같은 SKU의 반납을 처리한다.
  반납한 SKU가 취출 이력에 없으면 다른 상품을 지우지 않는다.
- 상품별로 정산한 층은 뒤의 net-delta/냉동 재solve가 종류·수량을 뒤집지 못하게 한다.
  미확정 반납은 영향을 받을 수 있는 기존 냉동 층도 보호한다.
- 냉동은 순무게 0도 영상 분석한다. plateau/운영 기본 BOCPD 모두 왕복 구간을 보존하고,
  순변화 0/음수인 혼합 에피소드에도 반납 안정화를 확인한다. 냉장 경로는 기존대로다.
- 저널과 세션 YAML에 행동별 판정과 방향별 후보를 저장해 재생/사후 검증을 지원한다.

## 보류하는 경우와 한계

한 영상의 취출→반납/반납→취출은 양쪽 경계 증거와 안정된 부호별 무게 구간이 모두
필요하다. 무게 구간 누락, 반대 부호 구간 겹침, 여러 번 교대하는 복잡한 왕복,
카메라 종류 충돌, 같은 영상 쌍의 여러 층 공유는 행동을 임의 확정하지 않는다.
이 경우 notes와 `review` 또는 `partial`로 표시한다. 이 상태는 자동 결제 차단을
의미하지 않는다. 실제 손 놓임이나 미등록 외부 상품 종류를 직접 인식하는 기능도 아니다.

같은 SKU가 여러 층에서 취출되면 물리 인스턴스의 원래 층은 확정할 수 없다.
같은 SKU 안에서 동일 층 이력을 먼저 소비하고 세션 전체 잔여 수량을 보존한다.
행동 필드가 없는 구 저널은 기존 정산을 유지하며, 기록되지 않은 반납 종류를 새로
복원하지 않는다. 단방향 일반 취출은 기존 라우터/정산 경로를 유지한다.

## env와 검증

기존에 간소화한 카메라 보정용 신규 env 6개를 유지하고 이번 기능용 env는 추가하지 않았다.
관측 수, 경계 여유, 정체성 우세, 매칭 규칙은 코드 기본값이다. `freezer.env.example`의
주석을 실제 반납 판정에 사용한다는 설명으로 갱신했다. 예시 경계240px는 현장 영상에서
보정해야 하며 실제 기기 `.env`는 수정하지 않았다.

새 회귀 사례 38개를 포함한 전체 결과: `570 passed, 24 skipped`.
유사 무게/다품목/층간/초과·선행 반납, 재취출, 왕복·동일 무게 교환, 두 카메라 합치기와
충돌, 경사 side의 X축 반납, 클래스 플리커, 경계 미통과, 공유 영상, 안정화,
두 로드셀 분석기, 저널 재생과 YAML 직렬화를 검증했다. 변경 코드 ruff와
`git diff --check`가 통과했다. 합성 입력 검증이며 실제 장치 영상 재생은 아직 하지 않았다.

# 2026-11-12 render-session의 python/tuple YAML 읽기 오류 수정

반납 정보의 `judgment.products` 튜플이 `action_to_dict()`에 남아 일반 YAML 더머가
`!!python/tuple`을 기록했다. 안전 로더를 사용하는 `render-session --latest`에서
`ConstructorError`가 발생하는 것을 실제 `SessionArchive.save()` 경로로 재현했다.
앞선 검증은 `safe_dump()`를 직접 사용해 실제 writer의 타입 태그를 놓쳤다.

행동 직렬화에서 상품 튜플을 목록으로 변환하고, 아카이브 신규 저장/라벨 재저장 모두
`CSafeDumper`/`SafeDumper`로 통일했다. 기존 파일의 튜플 태그는 아카이브 전용 안전
로더에서 목록으로만 읽는다. 임의 Python 객체 태그는 계속 거부하며, 읽기만으로
기존 파일을 변경하지 않는다. 기존 세션은 새 파일로 다시 생성할 필요 없이 읽을 수 있다.

회귀 사례 12개를 추가했다. 실제 반납 이벤트 저장→표준 안전 로더 읽기, 중첩 튜플
태그의 기존 파일 읽기, 라벨 수정 후 표준 YAML 저장, 임의 Python 태그 거부,
`render-session --latest`의 파일 로드→렌더 호출 경로를 C/순수 Python 백엔드에서
검증했다. CLI 검증에서 영상 인코딩은 스텁을 사용했고 실제 장치 영상은 재생하지 않았다.
전체 결과는 `582 passed, 24 skipped`이며 변경 코드 ruff와 `git diff --check`가 통과했다.

# 2026-11-12 카메라 방향 변경: 위쪽 반납 / 아래쪽 취출

사용자가 변경된 카메라 방향을 확인했다. 영상 좌표의 Y=0은 화면 위쪽 그대로이며,
현재 행동 의미는 Y 감소(위쪽 이동)=반납, Y 증가(아래쪽 이동)=취출이다.
앞선 단계에 기록된 증가=반납 설명은 이전 카메라 방향 기준이다.

`MotionDirectionConfig`와 side Settings/env 로더 기본값을 `decreasing`으로 변경했다.
top 기본 방향과 side 기본 방향 모두 Y 감소=반납으로 맞추고 env 예시·주석·문서를
수정했다. 경계240/여유10이면 Y 250 이상→230 이하가 반납 통과이며 역방향은 취출이다.
추가 env는 만들지 않았다. side의 설치별 X/Y·방향 보정 기능은 유지한다.

기기의 `.env`에 `MODEL__VISION__FREEZER_SIDE_RETURN_DIRECTION=increasing`이 명시돼
있으면 코드 기본값보다 우선하므로, 현재 Y축 방향에 맞춰 `decreasing`으로 바꾸고
서비스를 재시작해야 한다. 과거 아카이브에 기록된 방향 판정은 다시 해석하지 않는다.

왕복/다품목/층간 반납 입력을 새 방향에 맞춰 검증했다. 기본 Settings·env 로더에서
서비스까지 같은 방향이 전달되는 것과, 아래쪽 이동을 반납으로 잘못 확정하지 않는
회귀 사례를 추가했다. 전체 `585 passed, 24 skipped`, 변경 코드 ruff와
`git diff --check`가 통과했다.

# 2026-11-12 냉동 좌표 원점을 아래로 통일: Y=0~350 검출

사용자가 `(0,0)`을 영상 왼쪽 아래로 지정하고, 아래 원점 Y=350까지를 검출
구간으로 확인했다. 이 절이 현재 냉동 좌표 기준이며, 위 원점·감소=반납으로 적힌
직전 기록은 변경 전 기준이다.

- 480×480 크롭의 냉동 판단 좌표는 `Y=480-영상 bbox 중심 Y`다.
- `FREEZER_ROI_VERTICAL_REGION=lower`, `FREEZER_ROI_Y_SPLIT=350.0`이면 상품
  중심 Y=0~350을 포함한다. 영상 아래쪽 350px를 유지하고 위쪽 130px를 제외한다.
- top과 경사 side에 모두 적용한다. side 별도 ROI 경계는 아래 원점 기준이며,
  빈 값이면 공통350을 사용한다. 수직 ROI가 켜져 있으면 기존 side X ROI는 생략한다.
- 위로 이동하면 판단 Y가 증가하므로 반납, 아래로 이동하면 감소하므로 취출이다.
  side Y축 기본 반납 방향도 `increasing`으로 맞췄다. 실제 동작 방향은 직전 단계와 같다.
- 반납 경계도 같은 아래 원점이다. 경계240/여유10의 반납은 Y≤230→Y≥250이며,
  취출은 반대다. 경계와 검출 ROI는 서로 다른 역할이다. 신규 env는 추가하지 않았다.

상품/손 bbox 자체는 영상 위 원점 좌표로 보존한다. 손 교차·추적·원본 영상 위 박스
위치를 유지하면서 ROI·방향·경계 판단에서만 변환한다. 새 냉동 아카이브에는
`decision_coordinate_origin=bottom_left`를 남긴다. 렌더 라벨은 아래 원점 중심 XY와
`(0,0) Y+ UP`을 표시하고, 분석 CLI는 원점과 변환된 방향 구간 좌표를 출력한다.
원점 스탬프가 없는 과거 세션은 기존 표시를 유지한다. 냉장 ROI는 기존 위 원점 기준이다.

`freezer.env.example`와 코드 기본값을 맞췄다. 실제 기기 `.env`에 예전 값이 명시돼
있으면 다음 값으로 맞춘 뒤 서비스를 재시작해야 한다. 실제 기기 설정은 수정하지 않았다.

```dotenv
MODEL__VISION__FREEZER_ROI_VERTICAL_REGION=lower
MODEL__VISION__FREEZER_ROI_Y_SPLIT=350.0
MODEL__VISION__FREEZER_SIDE_RETURN_DIRECTION=increasing
```

아래350 경계의 포함/제외(top·side), 비대칭 Y 경계 통과와 역방향, X축 유지,
손/bbox 보존, ROI→반납 판정→아카이브 연결과 렌더 좌표 표시를 검증했다.
전체 `602 passed, 25 skipped`, 변경 코드 ruff와 `git diff --check`가 통과했다.
numpy/ffmpeg 등 환경 의존 사례는 건너뛰었으며 렌더 픽셀 검증 1건도 numpy 부재로
건너뛰었다. 실제 장치 영상 재생은 아직 하지 않았다.

# 2026-11-12 기존 무게 처리 복원: 방향 진단으로 취출·반납을 막지 않음

사용자가 무게 처리와 반납 판단은 기존대로 유지해야 한다고 명시해 당시 처리 기준을
복원했다. 이후 비전 SKU 연결과 제한적인 혼합 해석을 보완했으므로, 현재 처리 기준은
[2026-11-18 기록](#freezer-20261118)을 따른다.

`ses-1-1794471430`에서 검출 후보가 남았는데도 2층 +80→−450g, 3층 +235→−705g을
혼합 행동으로 분류했다. 양쪽 방향의 경계 통과를 요구하면서 `crossed_directions=[]`가
되자 `freezer_mixed_actions_unresolved`로 상품을 비우고 최종 0원으로 종료했다.
중간 무게 증가를 새 반납 행동으로 해석해 기존 취출 경로를 막은 변경이었다.

이번 수정은 다음을 복원했다.

- 최종 무게 감소는 취출, 증가는 반납으로 기존 라우터·정산기에 전달한다.
  +80→−450g은 최종 −370g 취출, +235→−705g은 −470g 취출로 일반 판정한다.
- 중간 양수/음수 구간을 별도 행동으로 쪼개는 `_judge_freezer_actions`와 전용 수량
  추론을 제거했다. 원래의 채널별 무게 판정, 세그먼트 재시도와 수량 라우터를 사용한다.
- plateau/BOCPD를 행동별 추론 추가 전의 무게 분석으로 복원했다. 반납 안정화는
  기존처럼 최종 무게 증가에 적용하며, 중간 양수 구간만으로 취출에 반납 대기를 추가하지 않는다.
- 냉동도 기존 저무게 스킵을 적용한다. 순무게 0인 왕복 구간을 별도 행동으로 보존하거나
  영상으로 교환 판정을 강제하지 않는다. 로드셀 신뢰 불가 시 기존 vision_only 경로는 유지한다.
- 신규 이벤트는 `freezer_actions=None`으로 기존 ghost/cross-zone/무게 정산에 들어간다.
  같은 층에서 무게 매칭을 먼저 하고, 실패하면 앞서 취출한 다른 냉동 층에서 찾는다.
- 아래 원점 Y=0~350 ROI, 원본 bbox 보존, top·side 이동 방향과 경계 진단은 유지했다.
  방향 충돌·미검출·경계 미통과로 기존 무게 판정을 취소하지 않는다. env 값은 추가하지 않았다.

이전 행동별 저널/아카이브 형식은 읽기·당시 의미의 재생 호환을 위해 남겼다.
이미 저장된 0원 세션을 자동으로 재판정하지 않는다. 현재 반납은 기존 무게 매칭이므로
같은 무게의 다른 SKU 교환과 유사 무게의 복수 후보를 영상으로 확정하는 기능은 적용하지 않는다.

실측 무게 패턴에 합성 상품 정보를 넣은 취출 회귀, 영상 방향 반대/미검출/경계 미통과
반납, 카메라 종류 충돌, 같은 층·다른 층 반납, 두 분석기의 기존 안정화/저무게 게이트,
ROI·진단 아카이브와 과거 행동별 재생을 검증했다. 전체 `611 passed, 25 skipped`이며
변경 코드 ruff와 `git diff --check`가 통과했다. 실제 영상과 당시 상품 스냅샷을
사용한 원 세션 전체 재추론은 하지 않았다.

# 2026-11-13 다른 층 반납: 비전 SKU와 실측 취출 delta 연결

사용자가 제공한 11월12일 실기4세션의 실제 동작은 다음과 같다.

| 세션 | 실제 동작 | 기대 청구 |
|---|---|---|
| ses-1-1794472933 | 3층 핫도그, 5층 용가리 치킨 취출 | 핫도그1 + 용가리1 |
| ses-2-1794472980 | 3층 핫도그, 4층 오리고기 취출 후 핫도그를 2층 반납 | 오리고기1 |
| ses-3-1794473065 | 2층 핫도그 취출 후 5층 반납 | 없음 |
| ses-4-1794473128 | 5층 핫도그 취출 후 같은 층 반납 | 없음 |

실패 원인은 반납을 등록 무게와 비교하던 경로였다. 핫도그 등록 무게는490g인데
ses-2 취출−465g/반납+466.7g, ses-3 취출−462.5g/반납+465g이라 등록값과는
±15g 밖이었다. 취출은 near-gate PARTIAL로 핫도그1개를 유지했지만 반납은
`unmatched_return`이 되어 기존 청구가 남았다.

BOCPD/plateau의 계산과 일반 취출 라우터는 변경하지 않았다. `0→+100→−370`은
최종 delta−370g이며, 중간−470g을 취출량으로 쓰지 않는다. 동일 층 왕복이
한 트리거의 delta0이면 기존 저무게 스킵도 유지한다.

새 냉동 양수 트리거에 `freezer_return`을 저장한다. 반납 방향 영상 후보를 먼저
사용하고 없으면 전체 영상 후보를 사용하며, 무게 안정 여부도 함께 기록한다.
정산은 기존 ghost/cross-zone 보정 뒤 시간순으로 진행한다. 비전 우세 후보의 SKU를
먼저 결정하고 해당 SKU의 잔여 취출 이력만 대상으로 측정 delta를 검증한다.
한 종류 취출의 단위 실측값은 `abs(delta)/수량`이다. 여러 종류를 함께 취출한 경우는
개별 측정량을 분리할 수 없어 등록 단위 무게를 사용한다.

후보는3표 이상·차순위1.5배 이상 우세를 요구한다. 다른 잔여 SKU도 선두의 절반 이상
관측되면 복수 종류 반납일 수 있어 보류한다. 같은 SKU의 여러 출발 층/취출 시점에서
최대12개까지 매칭하되, ±15g 안의 수량이 유일해야 한다. 같은 SKU 안에서 동일 층을
우선한다. 다른 무게의 같은 SKU 이력도 적합한 조합을 찾는다. 이미 반납한 수량은
재사용하지 않고 미래 취출과 과거 반납도 연결하지 않는다.

비전 미검출/모호성, 무게 불일치, 선행 취출 없음, 반납 안정화 미완료는 차감하지
않고 notes와 `review`/`partial`로 남긴다. 뒤의 net 보정이나 재solve가 다른 SKU를
대신 지우거나 반납한 상품을 다시 추가하지 않도록 관련 원장을 보호한다.
이 상태가 자동 결제 차단을 뜻하지는 않는다. 같은 무게의 다른 SKU 교환이 한 트리거의
delta0으로 끝나는 경우와 여러 종류의 동시 반납은 여전히 별도 검토가 필요하다.

저널/아카이브에 새 증거를 표준 JSON/YAML로 보존한다. 새 필드가 없는 구 기록은
기존 무게 경로를 유지하며 과거 `freezer_actions` 재생도 보존한다. 신규 env는 없다.

네 세션의 저장된 잠정 판정·영상 후보를 재정산해 위 기대 결과를 모두 확인했다.
회귀 fixture는 아카이브에 있는3개 상품 메타데이터를 사용한다. OPEN 당시 전체12개
스냅샷과 재고는 없어 fixture 재고 상한을1로 제한했으며, 반납 증거는 당시 방향 후보와
안정화 대기 없는 무게 구간에서 복원했다. 실제 AVI의 YOLO 재추론은 하지 않았다.

새 매칭 회귀37개와 기존 무게 회귀의 최종 delta 사례2개를 포함해 전체
`650 passed, 25 skipped`, 변경 코드 ruff와 `git diff --check`가 통과했다.
실기에서 서버 코드를 반영하고 서비스를 재시작해야 적용된다. 실제 기기 `.env`,
원본 세션 YAML과 결제 이력은 변경하지 않았다.

---

<a id="freezer-20261116"></a>

# 2026-11-16 누락 기록 보충: 혼합 취출·반납, 채널 잔차, 같은 기준의 무게 비교

이 절은 기존 문서에서 빠져 있던 11월 16일 작업을 보충한다.
이미 반영된 커밋 `1c69444`, `fed0e38`, `7bb4f25`와 저장 세션 회귀 테스트를 기준으로 한다.
11월 18일에 추가한 손 추적·취출 이력 보존과는 작업 시점을 구분한다.

## 1. 작은 무게 변화에도 영상 후보로 상품이 추가되던 문제

냉동 상품은 200g 이상인데, 약 5~20g의 변화에도 영상 추론과 상품 판정이 실행됐다.
실제 상품 취출이 다른 층 영상에 함께 찍히면 이 작은 변화에도 상품 하나가 붙을 수 있었다.

파일럿 설정으로 `FREEZER.min_trigger_delta_grams=50.0`을 추가했다.
전체 트리거의 `abs(delta) < 50g`이면 안정 여부와 관계없이 영상 추론을 생략한다.
이 값은 코드의 냉동 프로파일에 있으며 신규 env는 없다.

**50g은 추론을 시작할 최소 변화량이고, 상품 무게의 매칭 허용오차는 기존 15g이다.**
센서의 기본 변화 기준 5g과 세그먼트 구분 기준 20g도 별도로 남아 있다.
이 변경만으로는 큰 상품 채널에 섞인 작은 부채널까지 막지 못했으며, 그 부분은 11월 18일에 보완했다.

## 2. 11월 16일 오전 ses-2: 청양(101) 대신 너겟(99)을 판정한 문제

대상은 `ses-2-1794789461.yaml`이다.
실제 동작은 1층 너겟(99), 3층 오리지널(102), 5층 청양(101) 취출이다.
사용자가 확인한 청양 등록 무게는 530g이며 재고도 있었다.

저장 데이터의 5층 기록은 다음과 같다.

| 항목 | 저장 내용 |
|---|---|
| 최종 delta | −502.5g |
| 영상 전체 주요 후보 | 102:34표, 103:21표, 101:8표, 99:7표 |
| 취출 방향 후보 | 102:16표, 101은 방향 후보에서 빠짐 |
| 당시 판정 | 너겟(99) 1개 COMPLETE |

너겟 등록 500g은 관측값과 2.5g 차이지만, 청양 등록 530g은 27.5g 차이다.
따라서 실제로 보인 상품보다 무게가 맞는 다른 후보가 선택되는 문제와,
비전의 취출 방향 후보 자체가 101 대신 102를 지지한 문제가 함께 있다.
재판정이 있다고 해서 방향 후보에 빠진 정답을 자동 복원할 수 있는 상황은 아니다.

이 건은 101의 등록 무게 누락이나 품절로 설명하지 않는다.
11월 18일 변경은 무게 때문에 배경 SKU로 바뀌는 경로를 줄이지만,
이 세션의 정답 101까지 복구했다고 검증한 것은 아니다. 실제 영상의 101/102 혼동은 남은 확인 항목이다.

## 3. 양수 반납인데 no_detection으로 끝난 ses-4·5·6

양수 트리거의 `judgment=no_detection`만 보고 반납 실패로 단정할 수 없다.
신규 취출 상품을 추가하지 않는 양수 트리거도 CLOSE에서 앞선 취출을 차감할 수 있다.
실제 실패 여부는 최종 상품 목록과 `freezer_vision_return` 또는 `freezer_return_unresolved`로 확인한다.

| 세션 | 실제 동작 | 저장 증거를 재정산한 결과 |
|---|---|---|
| ses-4-1794795619 | 1층 99, 2층 103·98 취출 후 103을 1층 반납 | 99 1개 + 98 1개 |
| ses-5-1794795995 | 1층 103, 3층 102 취출 후 103을 3층 반납 | 102 1개 |
| ses-6-1794796052 | 4층 95, 2층 98 취출 후 98을 5층 반납 | 95 1개 |

ses-5의 출발 층은 사용자가 **1층 취출**로 정정했다. 2층이라는 최초 설명은 오기다.

해결을 위해 다음 경로를 보완했다.

- 전체 영상 선두가 실제 반납품과 다를 때, 영상에 실제 관측된 다른 후보의 실측 무게를 검증한다.
  적합한 대안이 하나일 때만 사용하고, 보이지 않은 상품이나 여러 적합 후보 중 하나를 임의로 고르지 않는다.
- 같은 실측 무게로 다른 층의 상품이 같은 SKU로 중복 판정될 때, 양 시점의 취출 관측 순서가 일치하고
  서로 다른 행동 시각이 확인되면 교차존 판정을 보완한다. 순서 누락·충돌·동시 관측은 모호하게 남긴다.
- 취출과 반납이 한 트리거로 병합되면 최종 순변화만으로 두 행동을 잃지 않도록 CLOSE에서 제한적으로 해석한다.
- 단일 상품 채널과 작은 부채널을 분리해 반납 연결을 시도하되, 전체 delta와 잔차는 보존한다.

## 4. 한 트리거 안에 다른 상품의 취출과 반납이 섞이는 경우

ses-5의 3층은 오리지널을 꺼내고 닭발을 반납해 최종 delta가 −320g이었다.
이 음수 값을 닭발 또는 오리지널 하나의 무게로만 보면 실제 행동을 놓친다.

현재 혼합 해석은 마지막 음수 변화 **뒤에 남는 안정된 증가 구간**을 사용한다.
앞선 닭발 취출 이력, 닭발 반납 방향 후보, 오리지널 취출 방향 후보가 함께 있어야 한다.

```text
앞선 1층 닭발 취출: −205g
3층의 반납 증가:   +205g
3층 원본 최종 delta: −320g

3층 취출량 검증: 205 − (−320) = 525g
정산 내부 해석: 오리지널 −525g + 닭발 반납 +205g = 원본 −320g
최종 상품: 오리지널 1개
```

취출 SKU와 반납 SKU가 확인되고, 앞선 이력이 아직 남아 있고, 반납이 안정되고,
분해한 취출량이 기존 라우터에서 COMPLETE가 될 때만 적용한다.
원본 트리거의 delta와 보고용 층별 합은 바꾸지 않는다.
손으로 누른 중간 양수 봉우리를 모두 상품 반납으로 만드는 방식은 아니다.

## 5. ses-6의 +489.2g과 +465g, +24.2g은 서로 다른 용도

```text
반납층 원본 전체 delta: 약 +489.2g
상품 채널의 증가:       +465.0g
나머지 부채널 변화:     약 +24.2g
```

채널 합이 원본 전체 delta와 일치하고, 상품 크기 채널이 하나이며,
다른 채널 변화의 절댓값 합이 기존 50g 기준 미만일 때만 +465g으로 반납 연결을 시도한다.
나머지 +24.2g을 충격이라고 확정하거나 전체 delta에서 지우지 않는다.

정산 사유는 `freezer_return_channel_residual:+24.2g:total=+489.2g`에 남고,
연결 사유에는 `take=465.0g:return=465.0g`이 기록된다.
최종 OPS 로그는 기존처럼 전체 `weight_delta`를 표시하고 관련 notes를 함께 출력한다.
이름이 별도의 센서 측정값이라는 뜻은 아니며, 같은 기록에서 전체량·연결량·잔차를 구분한 것이다.

당시 ses-6 회귀 자료에는 개별 BOCPD 채널 delta가 모두 저장되지 않아,
기록된 주 채널 값과 전체 합으로 부채널 잔차를 복원했다. 원시 센서를 다시 측정한 값은 아니다.

## 6. 오후 ses-3: 삼계탕은 돌아왔는데 무게 비교에서 탈락한 문제

대상은 `ses-3-1794808045`다.
실제 동작은 3층 삼계탕(100)을 5층으로, 1층 오리로스(92)를 4층으로 옮기고
1층 너겟(99)만 꺼낸 것이므로 기대 최종 상품은 너겟 1개다.

취출은 마지막 3샘플 중앙값을 사용하는 경우가 있고, 양수 반납은 마지막 BOCPD 구간 평균을 사용한다.
계산 기준이 다른 값을 비교하면 같은 상품도 15g 밖으로 벗어날 수 있었다.

시작과 종료가 모두 안정되고, 취출·반납 각각에서 기여한 채널의 시작·종료 기록이 완비돼 있으면,
반납 매칭은 양쪽 모두 `종료 3샘플 중앙값 − 시작 3샘플 중앙값`으로 비교하도록 보완했다.
이 비교용 값은 `stable_channel_deltas`에 저장한다.
한쪽 기록이 없으면 양쪽 모두 기존 delta로 비교하며, 잘 맞는 계산식만 골라 쓰지 않는다.

삼계탕은 취출 890g과 반납 비교값 905g으로 기존 ±15g 안에 들어가 연결됐다.
반납층 원본 전체 delta +912.5g은 그대로 보존했다.

오리로스는 취출 약 520g에 비해 반납층 전체 증가가 약 400g 수준이고,
실제 기록의 비교량도 부족했다. 사용자는 벽이나 다른 상품에 걸쳤을 수 있다고 확인했다.
따라서 이 저장 자료는 **삼계탕 연결만 해결됐고, 오리로스는 review로 남는다.**
과거 기록에 없는 손 이탈·상품 잔류 증거를 11월 18일 기능으로 소급 생성하지 않는다.

## 7. 무게와 비전은 고정 5:5 점수가 아니다

냉동은 `weight_is_discriminative=False`로, 비전 후보에서 종류를 고르고 무게로 수량과 적합성을 검증한다.
분기별 가드와 재판정이 있으므로 전체 동작을 비전:무게 5:5 같은 비율로 표현하지 않는다.

BOCPD 내부에는 정규분포를 사용하는 변화점 추정이 있다.
`sigma=2.5`는 센서 관측의 흔들림 가정이며, 매 delta에서 2.5g을 빼는 보정치가 아니다.
상품 등록 무게마다 하나의 정규분포를 두고 최종 결제 SKU를 고르는 단일 공식도 아니다.

벽에 기대어 실제 하중이 적게 실리는 양은 상품과 상황마다 달라,
고정 100~150g 가산, 일괄 비율 보정, 무게 그룹만으로의 SKU 확정은 적용하지 않았다.

---

<a id="freezer-20261118"></a>

# 2026-11-18 비전 증거와 세션 전체 취출·반납 연결 (2026-11-25 되돌림)

> **2026-11-25 되돌림**: 로드셀 무게를 안정화된 것으로 판단해 이 절의 구현(커밋 `4390e7a`·`8433acf`)을
> 코드에서 되돌렸다. 손 ID 추적, 방향 영상 후보 우선, 무게 불일치 반납의 비전 연결, 채널 검증 취출,
> 작은 부채널 제외, 세션 전체 반납 공동 배정은 현재 코드에 없다. 아래는 당시 기록이다.
> 현재 기준은 [2026-11-25 절](#freezer-20261125).

## 작업 목적과 현재 상태

냉동 상품이 벽이나 다른 상품에 기대면 취출 때 로드셀에서 빠지는 하중과
반납 때 실리는 하중이 다를 수 있다. 단순 무게 매칭을 넓히면 비슷한 무게의 다른 상품까지
차감할 위험이 있어, 실제 상품의 움직임과 손 추적 증거를 더 적극적으로 사용하도록 보완했다.

| 현재 문제 | 반영한 변경 | 남은 조건·한계 |
|---|---|---|
| 큰 상품 채널 옆 6g 변화에 상품 1개가 붙음 | 작은 부채널을 독립 상품 판정에서 제외 | 원본 전체 delta에는 포함 |
| 상품 채널에서 확인한 취출이 전체 PARTIAL 때문에 반납 분석에서 빠짐 | 채널별 검증 취출 이력을 별도 보존 | 원래 판정에 없는 상품·수량을 추가하지 않음 |
| 실제 오리로스를 무게가 비슷한 배경 상품으로 바꿈 | 취출 방향 후보와 해당 후보의 정체성을 우선 보존 | 비전 자체가 다른 SKU를 잘못 지지하면 정답 보장 불가 |
| 손이 매 프레임 별개 검출이라 잡음·놓임 연결이 약함 | `model.track()`으로 손 ID를 연결 | 실제 Jetson 엔진 실행 검증 필요 |
| 전체 영상의 다른 행동 표가 섞임 | 영상 내 이동 방향과 손 연결 궤적을 우선 사용 | 무게 시각에 따른 후보 제한은 시계열 연동 정보가 없어 제외 |
| 먼저 들어온 반납만 따로 처리해 전체 연결이 모호함 | CLOSE에서 복수 반납을 함께 검토 | 동점 해는 미확정 유지 |
| 벽에 기댄 상품의 취출·반납 실측이 크게 다름 | 엄격한 놓임 증거와 잔여 1개 조건에서 시각적 반납 연결 | 여러 개 수량·동시 같은 SKU 취출 문제는 미해결 |

## 1. 작은 부채널을 별도 상품으로 만들지 않는다

기존의 전체 트리거 50g 게이트에 더해, 냉동의 채널별 상품 판정에서도
기존 기준인 50g 미만 변화를 제외한다. 예를 들면 다음과 같다.

```text
채널 A: −523.33g → 상품 판정 대상
채널 B:   +6.25g → 별도 상품 판정 제외
전체 delta: 약 −517.08g → 기존 값 보존
```

두 채널이 각각 상품 크기의 변화를 보이면 둘 다 기존 개별 판정 대상이다.
50g 미만이라는 이유만으로 그 변화의 원인을 충격·몸 접촉·영점 이동 중 하나로 확정하지 않는다.
trace에 `freezer_small_channel:chN:+6.25g` 같은 제외 사유를 남긴다.

## 2. 확인된 취출을 반납 연결 이력에서 보존한다

이전 혼합 해석은 전체 판정이 COMPLETE인 취출만 이력으로 받아들였다.
상품 채널은 맞게 판정했어도 다른 채널 때문에 전체 PARTIAL이 되면,
앞서 꺼낸 오리로스가 반납 매칭에는 없는 상품이 되어 `no_prior_take`가 발생할 수 있었다.

이제 상품 채널이 COMPLETE로 검증한 SKU·수량·실측 delta를
`freezer_movement.verified_takes`에 따로 저장한다.
전체 상태가 PARTIAL이어도 해당 상품이 원래 판정 목록에 포함되어 있으면 반납 연결에 사용할 수 있다.
구 기록은 단일 SKU의 실제 전체 무게가 등록 총량과 허용오차 안에서 맞는 PARTIAL도 제한적으로 보존한다.

**취출 이력을 보존한다는 말은 상품을 추가 결제하라는 뜻이 아니다.**
기존 상품 목록에 이미 있는 수량 안에서만 이력을 만들고, 반납되면 그 잔여 수량을 차감한다.
모든 PARTIAL을 검증된 취출로 바꾸거나 COMPLETE로 승격하는 변경은 아니다.

## 3. 무게가 가깝다는 이유로 행동에서 본 상품을 배경 SKU로 바꾸는 일을 줄인다

취출 방향 후보가 있으면 냉동 음수 트리거의 판정 후보를 그 목록으로 제한한다.
예를 들어 전체 영상에는 오리로스(92)와 만두(96)가 있어도 취출 구간에 96이 없으면,
관측 −370g이 만두 등록 373g과 가깝다는 이유만으로 96을 끼워 넣지 않는다.

판정이 불완전하고 행동 선두 SKU가 결과에서 빠졌다면,
그 선두 후보만으로 재판정해 정체성을 보존하는 경로도 추가했다.
행동 증거를 보존한 취출이 무관한 교차존 후보의 재판정 때문에 다시 바뀌는 것도 제한했다.

모든 COMPLETE 판정을 비전 1위로 일괄 교체하지는 않는다.
기존 수량 라우터와 적합성 검증이 남아 있고, 여러 행동 후보 간 충돌·수량 불확실성도 남을 수 있다.
이번 수정은 고정 점수 비율 변경이 아니라 **후보 선택과 보존 권한을 행동 증거에 더 부여한 변경**이다.

행동 후보를 우선하는 신규 경로에서는 중간 세그먼트 합을 다른 무게 타깃으로 삼는 재시도를 하지 않는다.
현재 논의에서 몸 접촉·상품 이동의 중간 봉우리를 보정 무게로 쓰지 않겠다는 기준을 반영했다.
행동 증거가 없는 구 경로와 냉장 경로는 기존 동작을 유지한다.

## 4. `model.track()`은 손 검출에 ID를 붙인다

새 설정은 하나다.

```dotenv
MODEL__VISION__TRACKER=bytetrack
```

`off / bytetrack / botsort`를 지원한다.
코드 및 일반 `.env.example`의 기본값은 `off`, `freezer.env.example`은 `bytetrack`이다.
실제 서비스의 환경 설정에 이 값이 없으면 추적이 자동 활성화되는 것은 아니다.
기존 `SIDE_HAND_ENABLED=1`은 경사 side에서도 손을 추론하도록 유지한다.

활성화되면 `model.track(persist=True, tracker="bytetrack.yaml")`을 사용한다.
손 검출에만 추적 ID를 붙이고, 상품 bbox·저신뢰 검출·기존 상품 투표와 튜브는 보존한다.
정적 batch 엔진의 패딩 프레임은 손 추적 시간에 포함하지 않는다.
이는 손 검출 모델을 새로 학습하거나 손 검출 정확도가 검증됐다는 뜻이 아니다.

냉동은 고정 top과 약 45도 경사 side가 같은 동작을 촬영한다.
현재 엔진은 저장된 top 전체를 처리한 뒤 side 전체를 처리하므로,
각 촬영 영상 시작에서만 `begin_clip(camera)`로 추적 구간을 새로 연다.
같은 영상의 프레임·배치 사이에서는 손 ID를 유지한다.
top의 손 ID 7과 side의 손 ID 7, 다른 층·다른 영상의 손 ID 7은 같은 손이라는 의미가 아니다.
카메라가 물리적으로 전환된다는 가정이나 장치 전환 이벤트는 없다.

## 5. 손과 함께 움직인 상품, 손을 뗀 뒤 남은 상품을 구분한다

상품의 행동 구간에서는 최소 3회 관측과 튜브 내 종류 2:1 우세를 확인한다.
같은 손 ID가 상품 bbox 주변에 3회 이상 함께 관측되면 손과 상품을 연결한다.
같은 행동에 이런 연결이 있으면 손과 연결된 궤적을 우선 사용하고,
추적 ID를 얻지 못하면 기존 이동 방향 증거를 유지한다.

반납 완료 증거는 다음을 함께 관측했을 때만 만든다.

1. 반납 방향으로 이동한 상품과 연결된 손 ID가 있다.
2. 그 손이 상품에서 떨어진 위치에서 실제로 다시 관측된다.
3. 다른 손도 상품 근처에 남아 있지 않다. ID 없는 손 검출도 확인한다.
4. 손 이탈 후 상품이 3회 이상 남아 있고, 해당 관측들의 중심 이동이 기존 정지 허용 범위 안이다.

손이 가림이나 프레임 밖 이동으로 검출되지 않았다는 이유만으로 반납 완료를 만들지 않는다.
이 조건은 화면에서의 손 이탈·상품 정지 증거이며, 실제 하중이 전부 트레이에 실렸다는 보장은 아니다.

## 6. 무게가 다른 반납도 연결하는 범위

기본은 같은 SKU의 앞선 실측 취출량과 반납량을 기존 ±15g으로 검증하는 경로다.
안정된 같은 기준의 시작·종료 기록이 양쪽에 있으면 앞서 설명한 끝점 비교를 사용한다.

그 검증이 `weight_mismatch`로 실패해도 다음 조건을 모두 만족하면 1개 반납을 연결할 수 있다.

- 반납 방향에서 확인된 SKU가 하나이고 3표 이상이다. 전체 영상 후보만 있는 경우는 제외한다.
- 반납과 움직임의 안정화가 확인돼 있다.
- 위의 손 이탈·상품 잔류 증거가 실제로 확보됐다.
- 앞선 취출 이력에 같은 SKU의 잔여 이력이 하나이며, 그 이력의 남은 수량이 정확히 1개다.
- 반납 비교량이 유한한 양수이고 등록 단위 무게 +15g을 넘지 않는다.

예를 들어 같은 상품이 벽에 기대어 취출은 370g, 반납은 523g으로 측정됐다면,
이 조건을 갖춘 신규 영상에서는 잔여 1개를 반납으로 연결할 수 있다.
`freezer_return_vision_presence:take=370.0g:return=523.0g`를 남기고 검토 사유를 유지한다.
이 예시의 세션 원본 합은 −370+523=+153g 그대로다. 누락된 하중을 보정해 0으로 만들지 않는다.

같은 SKU가 여러 이력에 남아 있거나, 여러 개 중 몇 개를 놓았는지 모호하거나,
상품이 계속 움직이거나 손 증거가 없으면 이 예외를 사용하지 않는다.

## 7. 무게 시각에 맞춘 영상 후보 제한은 제외

처음에는 무게 변화 구간 앞뒤 1초 안의 영상 관측만 사용하는 기능을 추가했으나,
사용자가 시계열 연동 정보가 없다고 확인해 11월 18일에 제외했다.
촬영 시작 시각·FPS의 추가 입력, 시간창 생성과 프레임 선별,
관련 아카이브 필드와 시각 미정렬 사유 로그도 함께 제거했다.

현재 행동 후보는 영상 안에서 관측한 상품의 이동 방향과 손·상품 연결을 기준으로 만든다.
무게 변화 시각을 영상 프레임에 대입하지 않으며, 요청 시각·파일명으로 촬영 시각을 추정하지 않는다.
기존 로드셀 분석과 최종 delta, 무게 세그먼트를 사용하는 혼합 취출·반납 해석은 유지한다.

## 8. 문을 닫을 때 여러 반납을 함께 연결한다

기존 혼합 해석 다음에 `freezer_session.resolve_session_returns()`를 추가했다.
복수의 안정된 반납과 신규 행동 증거가 있으면, 앞선 상품별 잔여 취출과의 가능한 연결을 함께 검토한다.

```text
취출 이력: A 1개, B 1개
첫 반납 영상: A/B가 비슷하게 관측됨
둘째 반납 영상: B만 확인됨

전체 증거가 일관되게 설명되면: 첫 반납 A, 둘째 반납 B
두 배정이 똑같이 가능하면: 모호한 상태 유지
```

연결은 실제 관측 후보와 앞선 취출에 한정한다. 미래 취출이나 이미 소비한 수량은 사용하지 않는다.
전체 해 가운데 같은 SKU로 일관되게 결정되는 반납만 후보를 좁힌다.
이미 명확하게 연결된 비전 결과를 더 많은 반납을 성립시키려고 약한 다른 후보로 바꾸지 않는다.
원본 delta와 등록 무게를 바꿔 답을 맞추지도 않는다.

구 행동별 정산을 안전하게 재구성할 수 없거나 무게 비교 기준이 섞이면 기존 정산으로 돌아간다.
반납 12건 초과 또는 탐색 4096회 초과도 기존 경로로 돌아가며,
`freezer_session_assignment_search_limit`를 기록한다.
이 공동 배정이 가능한 모든 복잡한 혼합 트리거를 한꺼번에 풀어주는 것은 아니다.

## 9. 현재 판단 흐름과 로그의 의미

```text
로드셀 분석 → 원본 최종 delta 유지 → 전체 50g 게이트
  → top·side 추론 / 선택적으로 손 ID 추적
  → 영상 내 방향 구간 + 손 연결
  → 상품 채널 판정 / 작은 부채널 제외 / 검증 취출 이력 보존
  → CLOSE의 기존 ghost·교차존 보정
  → 조건을 갖춘 혼합 취출·반납 해석
  → 복수 반납 공동 배정
  → 같은 SKU의 잔여 취출 차감 / 미확정 사유 보존
```

로그의 `weight_delta`는 기존 분석기가 만든 전체 순변화이며, 연결용 상품 채널량으로 대체하지 않는다.
`0 → +100 → −370`이면 최종 순변화는 −370g이고, 중간 +100에서 −370으로 내려간 470g과 구분한다.
원시 시계열 전체의 이동 절댓값을 상품 무게로 합산하지 않는다.

| 기록 | 의미 |
|---|---|
| `freezer_small_channel` | 작은 채널을 독립 상품 판정에서 제외 |
| `freezer_return_channel_residual` | 상품 채널과 원본 전체 delta 사이에 남은 채널 잔차 |
| `freezer_return_measurement:method=stable_endpoints` | 양쪽이 같은 안정 끝점 측정 기준으로 비교됨 |
| `freezer_return_vision_presence` | 무게 불일치 상태에서 실제 손 이탈·상품 잔류와 잔여 1개 조건으로 연결 |
| `freezer_vision_return` | 어느 출발 층의 어떤 SKU를 몇 개 차감했는지 |
| `freezer_mixed_resolved` | 원본 순변화 안의 서로 다른 취출·반납을 조건부 분해 |
| `freezer_session_return_assignment` | 세션 전체 증거로 모호한 반납 SKU를 좁힘 |
| `freezer_return_unresolved` | 무게·종류·이력·안정화 등의 이유로 반납을 차감하지 못함 |

notes는 기존 OPS CLOSE 출력에 포함된다. 모든 항목이 트리거 처리 직후 별도 INFO 한 줄로
출력된다는 뜻은 아니며, 문을 닫아 정산한 결과를 확인해야 하는 항목도 있다.
YAML/JSON에는 `action_details`, `verified_takes`, `vision_priority`,
`return_completed`와 선택적 손 `track_id`를 남긴다.
프레임별 bbox/손 ID의 저장은 기존 `MODEL__SESSION__SAVE_DETECTIONS=1`을 사용한다.

## 10. 11월 16일 저녁 ses-1·2 재검증 결과

| 세션 | 실제 동작과 기대 | 현재 저장 데이터 기반 결과 |
|---|---|---|
| ses-1-1794812134 | 2층 102·103, 4층 92 취출 후 92를 1층 반납. 기대 102+103 | 102+103+92. 96으로 바뀌던 문제는 제거했지만 92 반납은 미확정 |
| ses-2-1794812242 | 1층 92, 3층 94 취출 후 92를 3층 반납. 기대 94 | 94 1개 |

ses-1의 4층 원본 delta는 −368.75g이며 채널별로 −362.5g, −6.25g이다.
과거에는 무게가 비슷한 96 또는 작은 채널의 별도 상품 판정으로 결과가 오염됐다.
새 경로는 행동 후보를 보존하고 작은 채널을 제외해 정체성을 개선한다.
다만 약 370g 취출과 520g 반납의 차이를 기존 무게 기준만으로 연결할 수 없고,
옛 기록에는 실제 손 ID와 놓임 완료 증거가 없으므로 92까지 차감했다고 주장하지 않는다.

ses-2는 1층 −523.33g 상품 채널과 +6.25g 부채널이 합쳐져 약 −517.08g이었다.
상품 채널 이력을 보존하고, 3층의 취출 94와 반납 92를 함께 해석해
기대 최종 상품 94 한 개가 남는 것을 확인했다.

검증은 저장된 후보·방향 증거·delta·끝점 정보로 파이프라인 판단과 정산을 재실행한 것이다.
원본 AVI의 YOLO 재추론이나 실제 손 추적을 실행한 결과가 아니다.
당시 전체 OPEN 재고가 없어 fixture에는 재고 상한 12를 사용했고,
등록 무게는 사용자가 정정한 값을 적용했다. 없는 손 증거와 촬영 시각은 만들지 않았다.

## 11. 현재 등록 무게 기준

아래는 사용자가 마지막으로 제공한 등록 무게다. 실측 취출량과 같은 값이라는 뜻은 아니다.
실제 운영 판정은 전달된 상품 목록의 `unit_weight`를 사용하며, 이 표를 제품 코드에 하드코딩하지 않았다.
기존 회귀 자료에는 당시의 490g 핫도그, 525g 오리로스, 200g 닭발 등이 남아 있을 수 있다.

| class | 등록 무게(g) | class | 등록 무게(g) |
|---|---:|---|---:|
| 92 | 523 | 98 | 460 |
| 93 | 750 | 99 | 500 |
| 94 | 720 | 100 | 915 |
| 95 | 475 | 101 | 530 |
| 96 | 373 | 102 | 530 |
| 97 | 370 | 103 | 201 |

## 12. 남은 한계와 실제 장비에서 확인할 항목

- 같은 SKU 두 개를 동시에 꺼냈는데 영상에서 하나의 묶음으로만 검출되고 실측 하중도 불완전하면,
  현재 정보만으로 1개/2개를 확정할 수 없다. 손 ID·검출 박스·카메라 수를 수량으로 세지 않는다.
- 같은 층 왕복이나 다른 SKU 교환의 최종 delta가 0 또는 50g 미만이면 기존 전체 저무게 스킵이 남아 있다.
  그 영상이 추론되지 않는 경우를 이번 변경이 새로 해결한 것은 아니다.
- 101/102처럼 비전의 종류·방향 후보가 잘못된 경우는 별도 영상 검증이 필요하다.
- 과거 세션의 누락된 손 추적·완료 증거는 자동 복구하지 않는다. 저장 ses-1과 오후 오리로스는 미해결이다.
- Jetson의 설치된 Ultralytics 버전과 TensorRT 엔진으로 손 추적, 배치·패딩,
  side 손 가림, 추적 ID 유지, 놓임 후 관측 확보를 확인해야 한다.
  현재 로컬 추적 테스트는 공식 콜백 구조를 모사한 계약 검증이다.
- 같은 SKU가 여러 층에서 취출되면 총 잔여 수량과 물리 인스턴스의 원래 층을 구분해야 한다.
  같은 SKU 안의 동일 층 우선 규칙은 물리적 원위치 식별을 보장하지 않는다.
- `review`/`partial`은 자동 결제 차단을 뜻하지 않는다. 미확정 반납이 있으면 기존 상품이 남아 청구될 수 있다.

## 13. 변경 파일과 검증 상태

| 파일 | 역할 |
|---|---|
| [service/pipeline.py](crk_model/service/pipeline.py) | 작은 채널 제외, 행동 후보 우선, 검증 취출·손 증거 수집 |
| [perception/motion_evidence.py](crk_model/perception/motion_evidence.py) | 손·상품 연결, 놓임 완료, 영상 내 방향별 행동 후보 |
| [adapters/yolo_detector.py](crk_model/adapters/yolo_detector.py) | 선택적 `model.track()`, 손 ID, 영상별 추적 구간, 패딩 제외 |
| [ledger/freezer_returns.py](crk_model/ledger/freezer_returns.py) | 채널별 이력 보존과 제한적인 시각적 반납 연결 |
| [ledger/freezer_session.py](crk_model/ledger/freezer_session.py) | CLOSE의 복수 반납 공동 배정 |
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | 혼합 취출·반납에 검증된 채널 이력 사용 |
| [ledger/cross_zone.py](crk_model/ledger/cross_zone.py) | 무관한 교차존 재판정으로 행동 정체성이 사라지는 문제 방지 |
| [ledger/settler.py](crk_model/ledger/settler.py) | 새 연결 경로 적용, 이력 소비와 사유 기록 |
| [ledger/events.py](crk_model/ledger/events.py), [journal.py](crk_model/ledger/journal.py), [archive.py](crk_model/ledger/archive.py) | 신규 증거 저장 및 구 기록 호환 |
| [core/config.py](crk_model/core/config.py), [adapters/serve.py](crk_model/adapters/serve.py) | 추적 설정 로딩과 검출기 연결 |
| [freezer.env.example](freezer.env.example), [.env.example](.env.example), [adapters/README.md](crk_model/adapters/README.md) | 설정과 운영 설명 |

새 회귀는 `test_freezer_vision_priority.py`, `test_hand_tracker.py`,
`test_freezer_camera_views.py`와 저녁 세션 fixture에 추가했다.
작은 채널·PARTIAL 이력·상품 보존, 미래 취출/중복 반납 차단, 잘못된 SKU·수량·불안정 반납 거부,
세션 배정의 동점과 명확한 비전 보존, 카메라별 손 ID 분리, 패딩 제외,
실제 손 이탈·정지 확인, 시각 정렬 없이 영상 내 행동 구간의 관측을 보존하는 것을 검증했다.

무게 시각 기반 영상 후보 제한을 제외한 뒤의 검증 결과:

```text
.venv/bin/python -m pytest -q
740 passed, 25 skipped

변경 Python 파일 ruff 검사 통과
git diff --check 통과
```

이 기록은 로컬 코드와 저장 데이터 검증 결과다. 실제 기기 배포·실영상 추적은 수행하지 않았다.
이 절의 최초 구현은 커밋 `4390e7a`에 포함돼 있다.
이후 요청한 시각 정렬 기능 제거는 현재 작업 트리에 있으며 이번 작업에서 커밋·push하지 않았다.
실제 기기 `.env`, 등록 상품 DB, 원본 YAML 및 결제 이력도 수정하지 않았다.
이번 문서 보충은 링크·섹션 앵커·코드 블록과 `git diff --check`로 확인했다.

<a id="freezer-20261119"></a>

# 2026-11-19 냉동 6세션 오판정 분석과 CLOSE 정산 보완

## 작업 목적과 결과 요약

11월 19일 6세션의 실제 취출과 추론 결과를 비교해 원인을 로직·모델 인식으로 나눴다.
로직 문제 4가지는 CLOSE 정산에서 고쳤다. 모델 혼동은 로직으로 고칠 수 없어 기록만 남긴다.
새 env는 추가하지 않았고, 무게 처리 기본 경로와 트리거 판정은 바꾸지 않았다.

| 세션 | 실제 취출 | 기록된 결과 | 변경 후 (저장 데이터 재정산) | 원인 |
|---|---|---|---|---|
| ses-1-1795055066 | 4층 핫도그·4층 청양·3층 오리로스 | 3층 오리지널×1, 4층 오리지널×2 | 상품 동일, 3·4층 status `review` | 모델 혼동(101→102, 92→102) + refit |
| ses-2-1795055845 | 1층 대패오리·2층 너겟·5층 삼계탕 | 정답 | 동일 | — |
| ses-1-1795061395 | 1층 땡초교자·3층 육즙교자·2층 닭발 | 1층 육즙×1, 2층 육즙×1 | 1층 육즙×1, 3층 육즙×1, 2층 미청구(`review`) | 모델 혼동(96→97) + 교차존 강제 억제 + 손에 든 상품 재청구 |
| ses-2-1795062111 | 5층 용가리·1층 매운오리·2층 너겟 | 매운오리·너겟·닭발 | 동일 | 인식 부족(용가리 3표). 보류 항목 |
| ses-3-1795062865 | 4층 청양×2 | 청양×1 + 오리지널×1 | 청양×2 | 로직(무게가 같은 조합으로 교체) |
| ses-4-1795064208 | 5층 용가리×2 | 정답 | 동일 | — |

교자 세션은 청구 개수가 2개로 같다. 다만 3층 육즙교자는 실제 취출을 맞게 청구했고,
2층의 잘못된 육즙교자 청구는 빠졌다. 1층은 여전히 땡초교자를 육즙교자로 인식한 결과이고,
2층의 실제 닭발은 청구 근거가 없어 미청구다(과청구보다 미청구 원칙).

## 1. 무게가 같은 조합이 맞는 스냅을 바꾸던 문제 (ses-3 청양×2)

트리거 판정은 청양(101)×2 COMPLETE였다(−1055g, 1060g과의 잔차 5g).
CLOSE의 비전 조합이 청양+오리지널(530+530=1060g, 잔차 5g)을 찾아 결과를 바꿨다.
두 상품의 등록 무게가 같아 무게는 아무것도 가르지 못했고, 비전만으로 정체성을 바꾼 것이다.
기존 확신 스냅 보호(⑤)는 상대 후보 102의 conf도 1.0(≥0.92)이라 적용되지 않았다.

조합의 모든 상품 단위 무게가 스냅 상품과 count gate(15g) 안에 있고,
잔차 개선이 5g 미만이면 게이트를 통과한 스냅을 유지한다.

```text
freezer_combo_rejected_equal_weight:zone4:P102=1,P101=1:keep=P101=2
```

무게가 조합을 실제로 더 잘 설명하는 경우는 기존대로 조합을 쓴다.
예: ses-8의 76+75(100/95g)는 잔차가 5g→0g으로 줄어 조합 유지.
이 세션의 결과 status는 `review`다. 101/102 conf가 동률이라 기존 `ambiguous_runner_up_complete` 규칙이 적용된다.

## 2. 손에 든 상품 때문에 진짜 취출이 지워지던 문제 (교자 세션 3층)

교차존의 session42 강제 억제는 "소스 외에 같은 클래스를 유일 후보로 든 피해 zone이 2곳 이상이면 순수 유출"로 본다.
교자 세션에서는 97을 유일 후보로 든 zone이 2층·3층이라 3층의 실제 육즙교자(−335g)가 지워졌다.

2층의 97은 FOV 유출이 아니라 1층에서 꺼낸 상품을 손에 든 채 2층을 연 것이었다.

| zone | 전체 후보 97 | head_votes | first_pos_ratio |
|---|---|---:|---:|
| 1층 (소스) | 185표 | 0 | 0.54 |
| 3층 (실제 취출) | 229표 | 0 | 0.27 |
| 2층 (손에 든 상품) | 196표 | 52 | 0.0 |

피해 zone을 셀 때 carried-in 지문 zone(전체 후보 `head_votes ≥ 5`)은 제외한다.
문턱 5는 `MotionEvidence.held_min_head` 기본값과 같은 값이고, env를 추가하지 않았다.
그러면 3층은 2-zone 규칙(soft 페널티 후에도 이기면 인정)으로 돌아가 97 partial이 유지된다.
`head_votes`가 기록되기 전 세션(값 0)은 기존 session42 동작과 같다.

## 3. 손에 든 상품이 다른 층에 다시 청구되던 문제 (교자 세션 2층)

2층 −205g에 97(370g)이 identity partial로 청구됐다. 실제는 닭발(200g)이었지만,
닭발은 7표로 share 기준에서 탈락해 판정 후보에 없었다.

`freezer_session.suppress_carried_over_partials()`를 CLOSE에 추가했다
(2026-11-25 11-18 되돌림으로 `freezer_session.py`가 없어져 `freezer_carried_over.py`로 옮겼다. 내용은 같다).
교차존 보정 뒤, 혼합 취출·반납 해석 전에 실행한다.
아래 세 조건이 모두 맞을 때만 PARTIAL 판정에서 해당 클래스를 뺀다.

1. 더 앞선 이벤트가 같은 클래스를 이미 청구했다 (손에 든 상품의 출처).
2. 이 이벤트의 전체 비전 후보가 carried-in 지문(`head_votes ≥ 5`)을 가진다.
3. 어떤 개수 n으로도 무게가 근접 밴드 2×gate_n(n) 안에 들지 않는다.
   gate_n(n) = 15g + 5g×(n−1).
   교자 세션 예시: n=1 잔차 165g > 30g, n=2 잔차 535g > 40g.

뺀 자리에 다른 상품을 채우지 않는다. 남은 무게는 설명되지 않은 취출일 수 있으므로,
해당 zone의 결제 status를 `review`로 올린다.

```text
zone2:freezer_carried_over_suppressed:P97:delta=-205.0g:trigger_ts=1795061404.454
```

무게가 그 상품과 맞거나(같은 상품을 하나 더 꺼냈을 수 있음), `head_votes`가 0이거나,
앞선 청구가 없으면 아무것도 바꾸지 않는다. COMPLETE 판정은 대상이 아니다.

## 4. refit으로 바뀐 정체성을 complete로 내보내던 문제 (ses-1-1795055066)

`freezer_vision_first_unique_refit`과 `refit_arbitrated`는 비전 1위 후보를 무게가 맞는 다른 상품으로 바꾼 COMPLETE다.
이 세션에서는 101→102 교체가 3번 있었고, 무게 차이는 0g이었다.
청구는 그대로 두고 해당 zone의 결제 status를 `review`로 올린다.

```text
zone4:refit_identity_replaced:trigger_ts=1795055068.669
```

청구 상품은 여전히 오리지널이다. 모델 혼동 자체는 이 변경으로 고쳐지지 않는다.

## 5. 보류: 무게가 맞지 않고 반납 증거가 더 많은 후보 미청구

ses-2-1795062111 5층은 닭발(103)이 청구됐다. 이 판정에는 다음 문제가 있다.
- 실제 취출은 용가리다.
- 닭발은 반납 방향 13표, 취출 방향 5표였다.
- 무게도 어떤 개수와도 맞지 않았다.

"이런 후보는 청구하지 않는다"는 규칙은 로드셀 무게가 안정될 때까지 보류하기로 했다(사용자 결정).
현재는 5층 닭발 partial 청구가 그대로 남는다.
- 2026-11-25: 로드셀 무게를 안정화된 것으로 판단해 보류 조건은 풀렸지만, 이 규칙은 구현하지 않기로 했다(사용자 결정).

## 6. 로직으로 해결하지 않은 원인

- **모델 혼동 쌍**: 101↔102, 96↔97, 92↔102. 무게 차이가 7g 이하라 무게로 거부할 수 없다.
  학습 데이터 보강이 필요하다. 이번 변경은 이 경우를 `review`로 드러내는 데까지만 한다.
- **ses-1-1795055066 4층 ch0 −535g**: 핫도그 등록 무게 475g과 60g 차이가 난다.
  아직 설명이 안 돼 원시 로드셀 기록 확인이 필요하다. 고정 보정은 적용하지 않았다.
- **인식 부족**: ses-2-1795062111 용가리 3표, 교자 세션 2층 닭발 7표(share 탈락).
- 11-19 YAML의 닭발 등록 무게는 200g이다(11-18 절의 표는 201g).

## 7. 판단 흐름에서 바뀐 위치

```text
CLOSE: ghost 강등
  → 교차존 보정 (피해 zone 집계에서 carried-in zone 제외)        ← 2
  → carried-over partial 제거                                   ← 3 (신규)
  → 혼합 취출·반납 해석 → 복수 반납 공동 배정 → 반납 차감
  → freezer 재solve (무게가 같은 조합 교체 거부)                  ← 1
  → zone status (refit·carried-over 제거 → review)             ← 4, 3
```

(2026-11-25: "복수 반납 공동 배정"은 11-18 되돌림으로 빠졌다. 현재 흐름은 [11-25 절](#freezer-20261125) 참고.)

| 기록 | 의미 |
|---|---|
| `freezer_combo_rejected_equal_weight` | 무게가 같은 조합으로 스냅을 바꾸지 않고 유지 |
| `freezer_carried_over_suppressed` | 손에 든 상품의 무게 불일치 재청구를 제거하고 zone을 review로 표시 |
| `refit_identity_replaced` | refit이 비전 1위와 다른 상품으로 바꾼 COMPLETE. zone을 review로 표시 |

## 8. 검증

저장된 YAML 트리거의 판정은 그대로 두고 CLOSE 정산만 다시 실행했다.
YOLO 재추론이나 실영상 처리는 하지 않았다.
- 정산 설정: `Settings` 기본값, 모든 zone FREEZER 프로파일.
- 재고: YAML에 없어 490개로 가정했다.
- 재정산 도구 확인: 같은 도구를 HEAD(`8433acf`) 코드로 돌리면 11-19 6세션 모두 기록된 청구 결과와 같다.

| 범위 | 변경 전후 차이 |
|---|---|
| 11-19 6세션 | 위 요약 표의 3세션만 변경 (ses-3 청양×2, 교자 세션 2·3층, ses-1-1795055066 status) |
| 11-12~11-16 YAML 11세션 | 청구 상품 변경 없음. ses-1-1794812134 4층에 refit note만 추가(status는 원래 review). ses-2-1794789461 4층 −17.5g에 붙어 있던 오리지널 partial 제거로 status partial→review |
| ses-1-1794471430 | 구 행동별 정산(`freezer_actions`) 기록이라 비교에서 제외 |

새 회귀 테스트:
- `tests/test_ledger.py`
  - `test_equal_weight_combo_keeps_gate_passed_snap`
  - `TestFreezerCarriedOver`: 제거 1건, 조건 하나라도 빠지면 유지 3건
  - `TestRefitReviewStatus`: unique_refit·refit_arbitrated는 review, single은 complete
- `tests/test_cross_zone.py`
  - `test_carried_in_zone_is_not_counted_as_bleed_victim`: head 52면 3층 유지, head 0이면 기존 session42 억제

변경 전 코드에서는 위 테스트 중 변경을 검증하는 5건이 실패하고 대조 케이스 5건은 통과한다.

```text
.venv/bin/python -m pytest -q
750 passed, 25 skipped

변경 Python 파일 ruff: tests/test_cross_zone.py:1029 F841 1건 (HEAD부터 있던 기존 경고, 이번 변경과 무관)
git diff --check 통과
```

## 9. 변경 파일

| 파일 | 역할 |
|---|---|
| [ledger/settler.py](crk_model/ledger/settler.py) | 무게가 같은 조합 거부, carried-over 패스 연결, refit·carried-over zone의 review status |
| [ledger/cross_zone.py](crk_model/ledger/cross_zone.py) | `CARRIED_IN_MIN_HEAD`, `_carried_in_zones`, session42 피해 zone 집계 제외 |
| `ledger/freezer_session.py` (11-25부터 [ledger/freezer_carried_over.py](crk_model/ledger/freezer_carried_over.py)) | `suppress_carried_over_partials` |
| [tests/test_ledger.py](tests/test_ledger.py), [tests/test_cross_zone.py](tests/test_cross_zone.py) | 11-19 세션 값 기반 회귀 |

이 절의 변경은 작업 트리에만 있고 커밋·push하지 않았다.
실제 기기 `.env`, 등록 상품 DB, 원본 YAML, `README.md`는 수정하지 않았다.

<a id="refactor-20261125"></a>

# 2026-11-25 코드 경량화: CLOSE 정산 정리와 꺼진 경로 제거

11-19 절 이후 전체 코드 경량화 검토 결과 중 아래 항목을 반영했다.
청구 결과는 바꾸지 않는 정리가 목적이다. 동작이 바뀌는 곳은 5절에 따로 적었다.

| 구분 | 내용 | 청구 영향 |
|---|---|---|
| A | cross_zone·ghost_ledger·settler 중복 정리 | 없음 (18세션 재정산 동일) |
| C-1 | zone notes를 ambiguous/refit note 기록 뒤에 모음 | 없음 (`ZoneBasket.notes`만 보강) |
| C-3 | render CLI 마무리 인코드 실패 격리 | 없음 (분석 도구) |
| B-1 | 옛 냉동 행동별 정산(`freezer_actions`) 제거 | 신규 트리거 없음. 11-12 기록 재처리만 영향 |
| B-2 | 조기 종료(early termination) 제거 | 없음 (env 3종 모두 0이던 기능) |

## 1. A — CLOSE 정산 중복 정리

| 위치 | 변경 |
|---|---|
| `cross_zone._rejudge` | 후보만 바꾼 재판정 호출 5곳(cross_zone 4, ghost_ledger 1)을 하나로 |
| `cross_zone._strip_classes` | "오염 클래스 제거, 남는 상품 없으면 NO_DETECTION" 4곳을 하나로 |
| `_credible_trial_replacement` | `_trial_replacement_valid`를 흡수. 지문 중복 억제는 신뢰도 하한 0, 동률 판별·잔차 패스는 `source_conf_min` |
| 지문 중복 억제 | 같은 이벤트를 두 번 재판정하던 것을 한 번 계산해 재사용 |
| `_tie_break_by_replaceability` | 실행되지 않던 첫 번째 정의 삭제 |
| `_mutual_exemptions`, `_repass_event` | 유일 호출자가 항상 넘기던 인자의 기본값·`or {}` 폴백 삭제 |
| `ghost_ledger.weight_backed_zones` | ghost `_weight_backed_classes`와 settler `_backed_zones_by_class`(같은 게이트)를 하나로 |
| settler 콤보·단일 종 교체 | 후보 수집(`_zone_evidence`)·자격 제외 ①②(`_exclude_session_explained`)·실존 하한 ③(`_exclude_low_evidence`) 공용화, 콤보 note 문자열 `_fmt_combo` |

재판정 캐시는 CLOSE 라우터가 정산마다 새로 만들어지고 telemetry·miss_log를 읽는 곳이 없어 결과에 영향이 없다.

## 2. C-1 — zone notes 누락

`_notes_for_zone`이 `ambiguous_runner_up_complete`·`refit_identity_replaced` 기록보다 먼저 실행돼,
두 note가 세션 notes에는 남지만 zone notes(`ZoneBasket.notes`)에는 빠졌다. 기록 뒤로 옮겼다.
18세션 재정산에서 바뀐 것은 4세션의 zone notes뿐이고, 청구·status·세션 notes는 같다.

## 3. C-3 — render CLI 실패 격리

`sink.close()`(마무리 인코드)가 `finally` 안에 있어 ffmpeg 실패 예외가 `except OSError` 밖으로 나가
남은 카메라·트리거 렌더가 모두 중단됐다. close를 try 안으로 옮기고, `OSError`·인코드 대기 timeout은
그 카메라만 건너뛴다. 예상 밖 예외는 sink를 정리한 뒤 그대로 올린다.

## 4. B — 꺼진 경로 제거

**옛 행동별 정산 (`freezer_actions`)**: 11-12에 생성 코드가 들어갔다가 같은 날 제거됐고, 이후에는
옛 저널·아카이브 재생에만 쓰였다. `FreezerAction` 타입, `TriggerEvent.freezer_actions`, 저널·아카이브
직렬화, settler의 행동별 SKU 차감·보호 경로, freezer_session·freezer_movements의 예외 처리를 지웠다.
옛 저널·YAML에 `freezer_actions` 키가 있어도 읽기는 되며 키만 무시한다.

**조기 종료**: 이슈 #22(0805 냉장 20종 실기) 이후 기본 off였고 env 예시 3종 모두 0이었다.
`perception/early_termination.py`, `Settings.early_termination_enabled`, env `MODEL__VISION__EARLY_TERMINATION`,
`SensorProfile.early_termination_allowed`, `TriggerTrace.early_terminated`(아카이브 `trace.early_terminated`),
조기 종료 입력으로만 쓰이던 `HandLatch.frames_since_exit`를 지웠다. 기기 `.env`에 이 키가 남아 있어도 무시된다.

## 5. 동작이 바뀌는 곳

- **ses-1-1794471430 (11-12, `freezer_actions` 기록)**을 다시 정산하면 zone2(−370g)·zone3(−470g)가
  `review` → `complete`(청구 없음)로 바뀐다. 두 트리거 모두 상품 없는 PARTIAL 판정이라 청구는 원래도 0이다.
  행동별 경로는 이를 `freezer_action_unresolved`로 review에 올렸지만, 일반 경로의 zone status는
  상품이 있는 PARTIAL만 본다.
  - 참고: 신규 트리거에서도 "무게는 빠졌는데 상품 없는 PARTIAL"이면 zone이 `complete`(청구 없음)로 나갔다.
    같은 날 [11-25 무게 안정화 절](#freezer-20261125)에서 review로 바꿨다. 이 세션의 2·3층도 다시 review다.
- 조기 종료는 기본 off라 신규 트리거 동작 변화는 없다. 켜 두었던 기기라면 이제 항상 전 프레임을 추론한다.

## 6. 검증

저장 YAML 18세션(11-12~11-19)의 트리거 판정을 그대로 두고 CLOSE 정산만 다시 실행해, 오늘 작업 전
작업 트리 복사본과 비교했다. YOLO 재추론·실영상 처리는 하지 않았다.

| 단계 | 결과 |
|---|---|
| A 후 | 18세션 출력 전체(청구·status·세션/zone notes) 동일 |
| C-1 후 | zone notes 4세션 보강 외 동일 |
| B 후 | C-1 후와 동일 (재정산 도구는 원래 `freezer_actions`를 넣지 않음). 넣어서 비교한 ses-1-1794471430은 5절 |

```text
.venv/bin/python -m pytest -q
726 passed, 25 skipped

ruff (crk_model, tests): 기존 경고 2건만 (gateway/state_machine.py:365 E501, tests/test_cross_zone.py:1029 F841 — HEAD부터 있던 것)
```

테스트 수 750 → 726: 옛 행동별 경로 13건, 조기 종료 13건 삭제, render 실패 격리 2건 추가.
- `tests/test_render_cli_failures.py` (신규, ffmpeg·numpy 없이 실행): 마무리 인코드 실패 시 그 카메라만 건너뜀 —
  수정 전 코드에서 실패한다. 예상 밖 예외는 sink 정리 후 전파.
- `tests/test_t2_batch.py::test_pipeline_prefetch_closes_unconsumed_side_on_error`: 조기 종료 대신 top 디코드 실패로
  side 프리페처가 닫히는지 확인하도록 바꿨다.
- `tests/test_session_archive.py::test_actual_freezer_save_is_readable_by_standard_safe_loader`: `freezer_movement`
  튜플로 표준 YAML 저장을 확인하도록 바꿨다. 옛 `!!python/tuple` 아카이브 읽기 테스트는 그대로 둔다.

## 7. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/cross_zone.py](crk_model/ledger/cross_zone.py) | A (−93줄) |
| [ledger/settler.py](crk_model/ledger/settler.py) | A, C-1, B-1 (−108줄) |
| [ledger/ghost_ledger.py](crk_model/ledger/ghost_ledger.py) | A, `weight_backed_zones` |
| [ledger/events.py](crk_model/ledger/events.py), [journal.py](crk_model/ledger/journal.py), [archive.py](crk_model/ledger/archive.py), [freezer_session.py](crk_model/ledger/freezer_session.py), [freezer_movements.py](crk_model/ledger/freezer_movements.py) | B-1 (archive는 B-2 trace 키 포함) |
| [service/pipeline.py](crk_model/service/pipeline.py), [model_service.py](crk_model/service/model_service.py), [worker.py](crk_model/service/worker.py), [core/config.py](crk_model/core/config.py), [core/profiles.py](crk_model/core/profiles.py), [perception/\_\_init\_\_.py](crk_model/perception/__init__.py), [frames/motion_gate.py](crk_model/frames/motion_gate.py), `perception/early_termination.py`(삭제) | B-2 |
| [adapters/render_cli.py](crk_model/adapters/render_cli.py) | C-3 |
| `.env.example`, `refrg.env.example`, `freezer.env.example` | `MODEL__VISION__EARLY_TERMINATION` 삭제 |
| 테스트 7개 파일 + 신규 1개 | 위 6절 |

`crk_model` 본체는 오늘 작업 전보다 424줄 줄었다.

이 절의 수치(테스트 726건, 줄 수)는 같은 날 이어진 11-18 되돌림 이전 기준이다.
`freezer_session.py`는 되돌림으로 삭제됐다. 최신 수치는 [11-25 무게 안정화 절](#freezer-20261125)에 있다.

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다. 실제 기기 `.env`, `README.md`는 수정하지 않았다.

<a id="freezer-20261125"></a>

# 2026-11-25 로드셀 무게 안정화: 11-18 비전 우선 설계 되돌림과 같은 층 반납 보완

## 1. 판단

로드셀 무게를 안정화된 것으로 판단했다(사용자 결정). 무게 신뢰가 낮다는 전제로 만든
11-18 커밋 두 개(`4390e7a` 비전 기반 추론 설계, `8433acf` 시계열 후보 제한 제거)를 코드에서 되돌려
11-16(`7bb4f25`) 기준으로 맞췄다. 11-19 절 5번은 보류 조건이 풀렸지만 구현하지 않기로 했다(사용자 결정).

## 2. 되돌린 내용

| 11-18 기능 | 되돌린 뒤 |
|---|---|
| 손 ID 추적 (`MODEL__VISION__TRACKER`=bytetrack, `Detection.track_id`, 클립별 추적 초기화, 행동 상세 `action_details`) | 없음. 기기 `.env`에 `MODEL__VISION__TRACKER`가 남아 있어도 무시된다 |
| 방향 영상 후보 우선(`vision_priority`)·행동 정체성 보존(`freezer_action_identity_preserved`) | 트리거 판정은 전체 영상 후보 + 기존 segment 재시도 |
| 무게가 안 맞는 반납의 비전 연결(`matched_vision_presence`, `return_completed`) | 없음. 반납은 앞선 취출 실측 delta와 ±15g으로 검증 |
| 채널 검증 취출(`verified_takes`)·작은 부채널 독립 판정 제외 | 취출 이력은 판정 상품 기준(`record_take`) |
| 세션 전체 반납 공동 배정(`freezer_session.resolve_session_returns`)·행동 완료 시각 정렬 | 반납은 시간순으로 하나씩 매칭 |
| 교차존 보정의 `vision_priority` 보호 | 없음 |

되돌리는 방법: 커밋은 건드리지 않고, 파일마다 (작업 트리, HEAD, `7bb4f25`) 3-way 병합으로 두 커밋의
변경만 뺐다. 커밋하지 않은 11-19·11-25 변경이 닿지 않은 파일(`yolo_detector.py`, `serve.py`,
`detector.py`, `motion_evidence.py`, `test_freezer_camera_views.py`)은 `7bb4f25`와 같다.
`freezer_session.py`, `test_freezer_vision_priority.py`, `test_hand_tracker.py`,
`fixtures/freezer_cross_floor_20261116_evening.json`은 삭제했다.

유지한 것:
- 11-19 항목 1~4. 항목 3(carried-over 억제)은 `freezer_session.py` 삭제로 `freezer_carried_over.py`로 옮겼다.
  무게가 맞지 않음을 근거로 청구를 빼는 규칙이라 무게 신뢰 전제와 맞다.
- 11-25 경량화 A·B·C.

## 3. 같은 층 반납 보완

비전이 반납 SKU를 정하지 못한 경우에만 같은 층 취출 이력과 실측 무게로 보완한다.

| 경우 | 처리 | note |
|---|---|---|
| 반납 정체성 없음·모호(`missing_identity`·`ambiguous_identity`), 같은 층 잔여 취출 중 실측 무게가 맞는 SKU가 하나 | 그 SKU 차감 | `freezer_return_same_floor_weight:vision=…` |
| 위가 안 되고, 같은 층 미청구 취출과 반납 무게가 ±15g(count gate) 안 | 서로 상쇄. 청구 변화 없음, review 아님 | `freezer_unbilled_take_returned:take=…:return=…` |
| 영상 증거 없는 무게 반납 | 같은 층 청구 상품 매칭 → 같은 층 미청구 취출 상쇄 → 다른 층 순 | 위와 같음 |

확정하지 않는 경우(기존처럼 미해결·검토):
- 무게가 맞는 SKU가 둘 이상(같은 무게 SKU)이거나 개수가 갈림
- 영상에 다른 후보만 보임
- 비전이 다른 SKU를 뚜렷하게 본 `no_prior_take`(같은 무게라도 무게로는 정체성을 못 가른다)
- 비전 SKU의 무게 불일치(`weight_mismatch`), 반납 무게 미안정(`not_stabilized`)
- 다른 층으로 간 정체성 없는 반납

## 4. 청구 없이 빠진 무게 → review

냉동 층에 50g(`min_trigger_delta_grams`) 이상 빠졌는데 청구 상품이 없는 판정이 있으면 확인한다.
상품 없는 PARTIAL과 NO_DETECTION(`forced_final_no_match`, 교차존·carried-over 억제 결과 등)을 모두 포함한다.
반납·층간 이동을 반영한 층 순변화가 청구 무게보다 50g 이상 더 빠졌으면 그 층을 `review`로 올린다
(`freezer_unbilled_weight_drop:unexplained=Xg`). 50g 미만이거나 같은 층 반납으로 상쇄되면 무시한다.
냉장은 이번 규칙을 적용하지 않았다.

## 5. 검증

저장 YAML 18세션(11-12~11-19)의 트리거 판정을 그대로 두고 CLOSE 정산만 다시 실행했다.

| 단계 | 결과 |
|---|---|
| 되돌린 직후 | 되돌리기 전과 청구·status 동일. notes 차이 3줄(ses-2-1795055845 5층에 교차존 재판정 시도 기록 추가, 결과는 원 판정 유지) |
| 새 규칙 후 | 청구 동일. status 3곳 `complete`→`review`: ses-1-1794471430 2층(370g)·3층(470g) 미청구, ses-5-1794795995 3층(320g — 교차존 보정이 닭발 청구를 1층 유출로 지운 층). 교자 세션 2층(205g)은 원래 review, note만 추가 |

한계: 저장 YAML의 트리거 판정은 기록 당시 파이프라인이 만든 것이다. 특히 11-19 6세션은 11-18 비전 우선
파이프라인의 판정이라, 되돌린 트리거 판정 로직(방향 후보 우선, 정체성 보존, 부채널 제외)의 효과는
이 재정산에 반영되지 않는다. 트리거 판정까지 보려면 실기 영상 재추론이 필요하다.

```text
.venv/bin/python -m pytest -q
706 passed, 25 skipped (731 collected)

ruff (crk_model, tests): 기존 경고 2건만 (gateway/state_machine.py:365 E501, tests/test_cross_zone.py:1029 F841)
```

테스트: 11-18 전용 테스트 삭제로 726 → 694. 새 규칙 12건 추가로 706.
기대값이 바뀐 기존 테스트 3건은 같은 층 반납이 이제 차감되는 경우다.
- `test_freezer_return_matching.py`: 정체성 없음·모호 같은 층 반납
- `test_freezer_returns.py`: 영상 정체성 없는 같은 층 반납, 카메라 정체성 충돌

같은 경우의 다른 층 반납은 계속 미해결로 남는지 테스트를 따로 추가했다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| `crk_model` 전반(11-18 변경 파일) | 되돌림 — 2절 |
| [ledger/freezer_returns.py](crk_model/ledger/freezer_returns.py) | `match_same_floor_return`, `UnbilledTake`, `cancel_unbilled_take` |
| [ledger/settler.py](crk_model/ledger/settler.py) | 같은 층 반납 연결, `_unbilled_weight_drop` review |
| [ledger/freezer_carried_over.py](crk_model/ledger/freezer_carried_over.py) | 11-19 항목 3 이동 |
| `.env.example`, `freezer.env.example` | `MODEL__VISION__TRACKER` 삭제(되돌림) |
| [tests/test_freezer_return_matching.py](tests/test_freezer_return_matching.py), [tests/test_freezer_returns.py](tests/test_freezer_returns.py) | 5절 |
| `docs/03`, `docs/05`, `crk_model/ledger/README.md`, `tests/README.md` | 반납 규칙·note·테스트 수 |

`crk_model` Python 코드: HEAD 13,960줄, `7bb4f25` 13,486줄, 현재 13,398줄.

## 7. 남은 것

- 11-19 5번(무게가 어떤 개수로도 안 맞고 반납 방향 표가 취출보다 많은 후보 미청구): 구현하지 않는다(사용자 결정). ses-2-1795062111 5층 닭발 partial 청구는 그대로 남는다.
- 루트 `README.md`의 조기 종료 언급 2줄(120·137행)은 사용자 수정이 있어 손대지 않았다.

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다. 되돌리기 전 작업 트리는 세션 스크래치패드에 백업했다.

<a id="dedupe-20261125"></a>

# 2026-11-25 중복 코드 정리 (경량화 검토 A의 나머지)

[11-25 코드 경량화](#refactor-20261125)에서 cross_zone·settler만 하고 남긴 A 항목(동작 변화 없는 중복)을 모두 정리했다.
같은 날 [무게 안정화 되돌림](#freezer-20261125) 이후의 코드가 기준이다.

| 영역 | 정리한 중복 | 줄 수 |
|---|---|---:|
| `core/config.py` | 설정 87개의 기본값이 필드와 `from_env()`에 두 번 적혀 있던 것을 필드 하나로. `from_env`는 (필드 → env 키, 파서) 표로 읽는다 | 526 → 482 |
| `perception/voting.py` | `combine`·`debug_summary`가 같은 게이트를 각자 계산하고 클래스별 유효표를 4번씩 다시 세던 것을 `_evaluate()` 하나로 | 412 → 405 |
| `perception/motion_evidence.py`, `ingest/bocpd.py`, `adapters/yolo_detector.py` | 트랙·튜브 매칭 루프, 임계 산식, 구간→세그먼트 변환, 허용 클래스 정규화, predict 호출 반복 | 975 → 962 (세 파일 합) |
| `service/pipeline.py` | 트레이 이벤트 재판정·재시도 3곳 반복을 `_judge_event`·`_complete_retry`로 | 975 → 970 |
| `ledger/archive.py` | 상품·후보 dict와 json/yaml 쓰기 반복 | 465 → 449 |
| `judgment/strategies.py` | 세그먼트 매칭 병합, 냉동 분리 취출 게이트, 표 순위 정렬 5곳, 개수 맞춤 3곳, 아무도 넘기지 않던 생성자 인자 5개(→ 클래스 상수, 값 동일) | 1327 → 1335 |
| `adapters/analyze_cli.py`·`render_cli.py`·`label_cli.py`·`http_app.py` | 세 CLI의 세션 지정·조회 흐름을 `adapters/_archive_cli.py`(신규)로, 효과 없는 코드 | 1996 → 2040 (신규 51줄 포함) |

`journal.py`는 helper를 만들면 오히려 길어져 그대로 뒀다. `crk_model` Python 코드 합계는 13,398 → 13,365줄이다.
strategies·CLI는 줄 수가 늘었지만 같은 로직·메시지가 한 곳에만 있게 됐다.

## 검증

정리 전 작업 트리 복사본과 새 코드를 별도 프로세스에서 같은 입력으로 돌려 출력을 바이트 단위로 비교했다.
모두 동일했다. 영역별 최종 합본에서도 다시 돌렸다.

| 영역 | 비교 범위 |
|---|---|
| config | env 7,746가지(빈 값, 예시 env 3종, 키별 65개 값, 무작위 조합) — 결과·예외 메시지 |
| perception | voting·motion 2만 시드 × 해시 시드 2, BOCPD 2만, YOLO 5천(가짜 모듈) |
| pipeline·저장 | `TriggerPipeline.process` 2,500건, 재시도 3,500건, 저널·아카이브 직렬화·YAML 저장 |
| judgment | JudgmentContext 5.6만 × 라우터 설정 8종, 약 160만 줄 + telemetry·miss_log |
| CLI·http_app | 세 CLI 인자 조합(출력·종료 코드·생성 파일), http_app TestClient |

```text
.venv/bin/python -m pytest -q
706 passed, 25 skipped
저장 YAML 18세션 재정산: 정리 전과 출력 전체 동일
ruff: 기존 경고 2건만
```

실행하지 못한 것: 실제 ultralytics/TensorRT, ffmpeg·numpy 렌더링(이 PC에 없음). 해당 코드는 바꾸지 않았다.

## 정리 중 발견한 기존 문제 (수정하지 않음)

- `judgment/strategies.py` `_strong_repeated_candidate`: 상품 조회에 `class_id > 0` 필터가 없어 손(0)·미매핑(-1) 상품이 대안으로 뽑힐 수 있다.
- `analyze_cli`: unit 잔차 폴백에서 `break`가 안쪽 루프만 빠져, 같은 클래스가 여러 층에 있으면 마지막 층 값이 앞 값을 덮는다.
  `--session X`의 파일이 매핑이 아닌 JSON/YAML이면 TypeError로 종료한다.
- `config`: `MODEL__SESSION__ERROR_POLICY`만 빈 값·대소문자·공백을 기본값으로 넘기지 않고 오류를 낸다.
  bool env는 오타(`ture`)를 조용히 False로 읽는다. 숫자 env의 공백 값은 오류다.

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-20261126"></a>

# 2026-11-26 냉동 반납 보완: 11-25 실기 세션 검토

## 1. 배경

11-25 실기 6세션(기기 커밋 `7bb4f25`)에서 반납을 제대로 처리하지 못한 경우가 대부분이었다.
같은 날 기기에서 맞았던 ses-4-1795593217·ses-7-1795593955·ses-1-1795594411 YAML도 받아 함께 검토했다.

| 세션 | 정답 | 기기 청구 | 지금 (저장 데이터 재정산) |
|---|---|---|---|
| ses-3-1795592912 | 95 | 102 | **95** |
| ses-5-1795593345 | 94+92 | 94+93 | 94+93 (4층 92를 영상이 93으로 봄) |
| ses-6-1795593508 | 102 | 102+98 | **102** |
| ses-8-1795594034 | 93+98 | 94+98 | 94+98 (1층 93을 94로 봄 — 2개 취출·1개 반납으로 정산) |
| ses-2-1795594482 | 102+97+98 | 95+95+98 | 95+98, 1층 review — 1층 영상이 없는 저장 데이터 한계. 영상이 돌면 102+98 (4절) |
| ses-3-1795594851 | 97+101+98 | 98+97+97+98 | **97+102+98** (101을 102로 봄) |
| ses-4-1795593217 | 102 | 94+102 | **102** (1층 94를 2층에 반납 — 세션 총 −523g = 상품 1개. 사용자 확인) |
| ses-7-1795593955 | 99+102 | 99+102 | 99+102 (유지) |
| ses-1-1795594411 | 97+103+100 | 97+103+100 | 97+103+100 (유지 — 5층 닭발 중복을 교차존 대신 ③이 트리거 단계에서 뺌) |

## 2. 사용자 결정

- 반납 매칭 허용오차 25g. env가 아닌 코드 전역값 `core/profiles.FREEZER_RETURN_TOLERANCE_GRAMS`.
  취출 판정 허용오차(`tolerance_grams` 15g)는 그대로 — 25g 이상에서는 무게가 맞는 후보가 늘어
  공유 카메라에 오염된 영상 1위가 이긴다(ses-2-1795055845 94→93, ses-2-1794789461 102→99 등).
- 상품 크기 기준(이전 검토의 185g = 최소 상품 − 15g)을 **가장 가벼운 등록 상품의 절반**(현재 100g)으로.
  상품이 아닌 채널 변화는 최대 75g, 상품 채널은 최소 362g이고, 80~185g 어디든 24세션 결과가 같다(60g은 ses-3-1795594851 깨짐).
- E2(모호한 반납도 세션 무게로), D2(상쇄 움직임이면 영상 추론) 반영. F(무게로 불가능한 partial 제거)는 취출이 사라져 제외.
- 비슷한 상품(93/94, 101/102, 92/93, 96/97)은 모델 문제로 둔다. 다만 취출 자체는 청구에 나타나야 한다.
- 11-19 5번은 계속 구현하지 않는다.

## 3. 변경

정산 입력 복사본만 고친다(아카이브·보고용 `weight_delta`는 원본). 모두 냉동 프로파일에만 적용.

| 번호 | 내용 | 위치 | note | 해결 세션 |
|---|---|---|---|---|
| ① | 한 트리거 안 상품 크기 채널 하나 감소·하나 증가 → 취출·반납 두 이벤트 | `freezer_close_checks.split_tray_movements` | `freezer_tray_split` | ses-3-1795592912 4층 |
| ② | 단일 SKU 취출 이력을 상품 채널 실측으로 기록(여러 개면 등록 무게, 다른 상품이 섞여 절반 넘게 무거우면 등록 무게) | `freezer_returns.take_measurement` | — | ses-2-1795594482 2층 (−467.5 → −475g) |
| ③ | 멀티 트레이에서 50g 미만 채널은 판정하지 않음(11-18 `4390e7a` 복원) | `pipeline._judge_tray_events` | `freezer_small_channel:chN` (reason code) | ⑥과 함께여야 함 |
| ④ | 순변화 50g 미만인데 상품 크기 하강·상승이 모두 있던 무청구 층 → review | `freezer_close_checks.masked_movement_zones` | `freezer_masked_movement` | ses-2-1795594482 1층 |
| ⑤+E2 | 비전 반납 SKU가 취출 이력에 없거나(`no_prior_take`) 모호하면(`ambiguous_identity`) 모든 층 취출 중 무게가 맞는 유일한 SKU로 차감 — 그 SKU가 영상에 3표 이상, 여러 SKU 조합으로도 설명되면 거부, 반납·출발 층 review | `freezer_returns.match_session_weight_return` | `freezer_return_session_weight` | ses-6 4층, ses-8 3층, ses-3-1795594851 1층, ses-4 2층 |
| ⑥ | 다른 층 무게 검증 COMPLETE와 같은 지문인 무게 불일치 PARTIAL 재청구 제거 | `freezer_close_checks.suppress_partial_fingerprint_duplicates` | `freezer_fingerprint_partial_duplicate` | ses-3-1795594851 1층 98 |
| ⑦ | 반납 직후 같은 층 무청구 작은 감소(상품 크기 미만)를 반납 무게에 합산 | `freezer_close_checks.fold_contact_release` | `freezer_return_contact_release` | ses-3-1795594851 1층 (+786.7 −65 = +721.7g) |
| ⑧ | 정체성만 보존한 count=1 PARTIAL이 층의 유일한 청구면 층 최종 무게로 개수 복원(n≥2, 오차 ≤ n×25g, 재고 이하, PARTIAL 유지) | `freezer_close_checks.recover_partial_count` | `freezer_partial_count_from_weight` | ses-8 1층 (−1473.3g → 94×2) |
| D2 | 저무게 스킵 대상이어도 상품 크기 하강·상승이 모두 있으면 영상 추론. 트리거 판정은 무청구, 작은 순변화를 반납 증거로 만들지 않음 | `pipeline._freezer_masked_movement` | `freezer_masked_movement` (reason code·judgment reason) | ses-2-1795594482 1층 |
| 혼합 | 혼합 분해: 취출 이력 ② 적용, 반납 SKU가 이력에 없거나 반납 방향이 없으면 ⑤와 같은 조건으로 찾기, 반납 실측 − 순변화로 구한 취출 무게는 취출 방향 1위 SKU로 tolerance×2·재고 안이면 인정 | `freezer_movements._split_mixed`, `_derived_take` | `freezer_mixed_resolved` | ses-2-1795594482 1층 |
| 25g | 냉동 반납 매칭 전부(정산·혼합 분해·같은 층 보완·세션 무게)에 25g | `profiles.return_tolerance` | — | ses-3-1794808045, ses-6-1794796052, ses-4 |

정산 순서: 교차존·carried-over → ⑥ → ① → 혼합 분해 → ⑧ → ⑦ → 반납 매칭(②·⑤·25g) → ④ → net/교차존/freezer resolve.

## 4. 검증

저장 YAML 27세션(11-12~11-25, ses-4·ses-7·ses-1 포함)을 CLOSE만 다시 정산했다. 트리거 단계의 ③은 저장 후보로
멀티 트레이 판정을 근사 재판정해 적용했다(영상 재추론 아님). 시제품 결과와 repo 결과가 25세션 모두 같다(ses-7·ses-1은 repo로만 확인).

HEAD 대비 청구가 바뀐 세션:

| 세션 | HEAD | 지금 | 정답 대비 |
|---|---|---|---|
| ses-3-1795592912 | 102 | 95 | 정답 |
| ses-6-1795593508 | 102+98 | 102 | 정답 |
| ses-3-1795594851 | 98+97+97+98 | 97+102+98 | 101→102만 다름(비슷한 상품) |
| ses-4-1795593217 | 94+102 | 102 | 정답 |
| ses-3-1794808045 | 92+99+100 | 92+99 | 삼계탕 반납 연결(912.5 대 취출 890g). 92는 11-16부터 남은 문제(반납 하중 부족, 정답은 99만) |
| ses-6-1794796052 | 95×2 | 95 | 정답 |
| ses-2-1794812242 | 92+92 | 94 | 11-16 기대값 복귀 |

ses-8은 청구가 같다(94+98). HEAD는 1개 청구 + 반납 미해결이었고, 지금은 2개 취출 − 3층 반납 1개다.
ses-8을 포함한 나머지 20세션은 청구가 같고 status·notes만 바뀐다(review 추가 등).

ses-2-1795594482 1층은 기기가 영상을 건너뛰어 후보가 없다. D2로 영상이 돌았다고 가정한 6가지
(반납을 99로 봄 / 95로 혼동 / 반납 방향 없음 × 트레이 1·2개)에서 모두 102+98이 된다(3층 97은 아래 6절).
같은 상품을 꺼냈다 넣은 왕복(−10g)은 D2로 영상이 돌아도 청구하지 않고 review만 남는다.

```text
.venv/bin/python -m pytest -q
748 passed, 25 skipped (773 collected)
ruff (crk_model): 기존 경고 1건만 (gateway/state_machine.py:365 E501)
```

## 5. 기대값이 바뀐 기존 테스트 (14건)

| 원인 | 테스트 | 변경 |
|---|---|---|
| E2 | `test_freezer_return_matching.py::test_other_floor_return_without_vision_identity_stays_unresolved[ambiguous]` | 모호 반납은 세션 무게 차감 + review로 분리(`test_other_floor_ambiguous_return_matches_unique_session_weight_for_review`) |
| E2 | `test_freezer_returns.py::test_camera_identity_conflict_on_other_floor_keeps_prior_take_for_review` | 차감 + 두 층 review |
| D2 | `test_freezer_returns.py::test_overlapping_segments_keep_existing_zero_weight_skip` | 영상 추론은 돌고 트리거 무청구. 상품 크기 미만 상쇄는 기존 스킵 유지 테스트 추가 |
| 25g | `test_measured_return_tolerance_boundary` | 15.1g 거부 → 25.1g 거부 |
| 25g | `test_catalog_weight_alone_cannot_override_disagreeing_measured_delta` | 반납 490 → 491g (실측과 26g 차) |
| 25g | `test_freezer_return_measurements.py` 5건 | 끝점 경계 905.1 → 915.1g, 끝점이 필요한 경우를 총 925g·채널 920g으로, 11-16 오후 재현 테스트는 25g에서 삼계탕이 연결됨으로 |
| 25g | `test_freezer_session_returns.py` 4건 | 채널 잔차 24.2g → 30g(25g 밖) |

새 테스트: `tests/test_freezer_sessions_20261125.py` 39건(`fixtures/freezer_sessions_20261125.json` 9세션 포함).

## 6. 남은 것

- **ses-2-1795594482 3층 97**: 영상에 97·96 검출은 있었지만(top 튜브 진단에 97이 24·23회) 신뢰도가 투표 진입 기준 미만이라
  후보가 없다. 무게 365g은 96(373)·97(370) 모두 맞아 무게로 정할 수 없다 → 미청구 + review. 모델 문제.
- 비슷한 상품: ses-5 92→93, ses-8 93→94, ses-3-1795594851 101→102. 취출은 청구에 나타난다.
- ses-2-1795594482 1층 D2 결과는 가정값 검증이다. 실기에서 같은 동작(같은 층 취출 + 다른 상품 반납)을 다시 확인해야 한다.
- 25g의 대가: 25g 안쪽 상품(95 475 / 98 460 / 99 500, 92 523 / 101·102 530)은 반납 무게로 더 구분되지 않는다.
  영상이 정체성을 못 정하면 ⑤의 조합 가드로 차감하지 않고 review로 남는다.

## 7. 변경 파일

| 파일 | 변경 |
|---|---|
| [core/profiles.py](crk_model/core/profiles.py) | `FREEZER_RETURN_TOLERANCE_GRAMS`, `return_tolerance`, `product_size_floor` |
| [ledger/freezer_close_checks.py](crk_model/ledger/freezer_close_checks.py) | 신규 — ①④⑥⑦⑧ |
| [ledger/freezer_returns.py](crk_model/ledger/freezer_returns.py) | ② `take_measurement`·`record_take_measured`, ⑤ `match_session_weight_return` |
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | 혼합 분해 보완 |
| [ledger/settler.py](crk_model/ledger/settler.py) | 정산 순서 연결, 25g, ⑤, review 조건 |
| [service/pipeline.py](crk_model/service/pipeline.py) | D2, ③ |
| 테스트 | 5절, 신규 `test_freezer_sessions_20261125.py`·fixture |
| `docs/03`, `docs/05`, `crk_model/ledger/README.md`, `tests/README.md` | 규칙·note·테스트 수 |

`crk_model` Python 코드: 13,365 → 13,948줄. 새 env는 없다.

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="zeroset-20261126"></a>

# 2026-11-26 Edge 로드셀 영점 확인 (Edge_Environment)

대상 저장소: `/Users/yoona/Desktop/Edge_Environment` (브랜치 `HG/freeze`). 이 저장소(CRK-model-HG) 코드는 바꾸지 않았다.

## 1. 배경

영점(`POST /calibrate`, IO board `MC LZ`)이 제대로 적용되지 않아 채널에 이전 무게가 남는 경우가 있다.
4층(트레이 2개)에서 왼쪽 500g을 꺼냈는데 오른쪽에 이전 세션의 −600g이 남아 최종 −1100g이 나왔다.

모델은 트리거 안의 시작·끝 무게 차이만 쓰므로 남은 값이 그대로 머물면 영향이 없다. −1100g이 나왔다는 것은
남은 −600g이 세션 도중 움직였다는 뜻이다. 유력한 경로는 음수 영역 펌웨어 문제다(값이 음수로 남으면 펌웨어가
양수 쪽으로 되돌리려 해 값이 오락가락함, CRK-IO-BOARD `docs/FIRMWARE_ZERO_TRACKING_REQUEST.md`).
해당 세션 YAML의 4층 채널 시작·끝 값으로 확정할 수 있다. 저장 27세션에서는 모든 층의 첫 트리거가
0±30g에서 시작해 영점이 정상이었다.

## 2. 영점 시점 검토

변경 전 흐름(`Payments.js`): 문 닫힘(t0) → CLOSE → IO 기록 중지 + 5초 → 카메라 종료(5초 대기 후 stop, 남은 트리거 전송)
→ 영점(t0+10~14초) → 추론 결과 → 결제 승인. 모델 확정은 CLOSE 후 6~12초(ses-7 6초, ses-4 8초, ses-1 12초).

| 후보 | 판단 |
|---|---|
| 카메라 종료 직후 (현재) | 유지. 트리거가 모두 전송돼 그 세션 정산에 영향이 없고, 영점 시간이 추론·결제 대기에 흡수된다 |
| 추론·결제 뒤 | 추론은 IO board를 쓰지 않아 정확도 이득이 없고, 다음 손님과 겹칠 가능성만 커진다 |
| 세션 시작 때마다 | 모든 손님이 3~5초 늦게 문을 연다. 사용자 선택으로 넣지 않음 |

변경 전 구멍: 영점 결과를 다시 읽어 확인하지 않음, 실패해도 마지막 성공 후 25분까지 재시도 없음,
카메라 종료·기록 중지 실패에도 영점 실행, 1분 점검의 문 상태 조회 중 세션이 시작되는 경합.

## 3. 사용자 결정

- 영점(약 4초) 직후 추가 대기 없이 확인. 모든 채널 ±15g 안이면 성공(처음 ±10g에서 조정).
- 실패하면 재영점은 1번만 → 최대 약 8초.
- 확인은 세션 종료(문 닫힘 → CLOSE → 카메라 종료) 후 한 번. 세션 시작 확인은 넣지 않음.
- IO board가 아예 응답하지 않으면 로드셀 상태 `20`(장비 이상)으로 보고.

## 4. 변경

| 항목 | 내용 |
|---|---|
| 확인 | 영점 응답 직후 `GET /loadcells` → 10채널 모두 ±15g 안이면 성공. 성공 여부는 `/calibrate` 응답이 아니라 다시 읽은 값으로 판단(응답 500이어도 값이 0이면 성공). `EEEEEE`/`VVVVVV` 채널은 확인에서 제외 |
| 재영점 | 실패 시 1번만. 그래도 실패면 다음 1분 점검에서 즉시 재시도(25분 대기 없음). 25분 타이머는 "확인된 영점"만 리셋 |
| 장비 이상 | 영점 전 판독·영점 요청·확인 판독 중 HTTP 응답 자체가 없으면(timeout·연결 끊김) 재영점 없이 멈추고 `hasDeviceError()` = true → `HealthMqtt.LoadcellStatusAPI`가 `20`. Health 보고(IF_02, 안내 표시·센서 오류 음성), 결제 시작·상품 수집 시작 점검에 반영. IO board가 다시 응답하면 해제. 응답은 오는데 값이 남는 실패는 `20` 아님. 무응답 시 최대 약 10초(영점 요청 제한 시간) |
| 생략 | IO 기록 중지나 카메라 종료가 실패하면 세션 직후 영점을 건너뛰고 1분 점검에서 재시도(`Payments.js`가 성공 여부 전달) |
| 경합 | 1분 점검에서 문 상태 조회 뒤 결제·수집 세션 시작 여부를 다시 확인 |
| 로그 | 영점 전 10채널 값, 확인 결과(`result=residual over_15g=ch7=-600g` 등), 무응답 단계 |

## 5. 문 흔들림 검토 (CRK-model-HG 추론 로직, 변경 없음)

카메라(CRK-CAMERA)는 채널 변화가 5g만 넘어도 트리거를 보내므로 문 흔들림도 트리거가 된다. 모델이 거르는 단계:
1. 트리거마다 시작·끝 안정 구간 차이만 사용 — 흔들렸다 돌아오면 0
2. 채널 변화 5g 미만은 변화 없음, 냉동은 트리거 순변화 50g 미만이면 영상 추론 없이 건너뜀(`low_weight_skip`)
3. 무게가 빠진 채널의 끝 구간이 10g 넘게 흔들리면 그 트리거 무게를 쓰지 않음(`final_delta_unstable`)
4. 트레이 2개 층의 50g 미만 채널은 상품으로 판정하지 않음(11-26 ③)
5. 정산: 50g 미만 빠진 무게는 review도 올리지 않고 작은 증가는 note만
6. D2(11-26): 100g 이상 하강·상승이 둘 다 있을 때만 영상 추론, 트리거 단계 무청구

저장 27세션: 무게가 작아 건너뛴 트리거 44건 모두 35g 이하, 흔들림으로 무게 판정을 포기한 트리거 0건.
흔들림 보정은 50g 미만이거나 왔다 돌아오는 변화만 거르므로, 남은 값이 600g 움직이는 경우는 막지 못한다 — 영점 확인이 필요한 이유.

## 6. 검증

가짜 IO board(영점 응답 4초)로 `LoadcellZeroset.js` 실제 코드를 16가지 경우로 실행, 모두 통과:
정상(4초), −600g 잔여 후 재영점 성공(8초), 두 번 다 실패(8초), 실패 후 1분 점검 재시도, 성공 직후 주기 점검 대기,
±15g 경계(15g 성공·20g 실패), 영점 응답 500이지만 값 0, 에러 채널 제외, 카메라 종료 실패 시 생략,
문 조회 중 세션 시작 시 생략, 유휴 상태 재시도, 영점 요청 무응답 → `20`, IO board 복구 → `29`,
영점 전 판독 무응답 → 영점 요청 없이 `20`, 잔여값 실패는 `20` 아님. `node --check` 통과.
실제 장비에서는 실행하지 않았다.

## 7. 남은 것

- 실기 확인: 영점 로그(`[ZEROSET]`)로 잔여값이 얼마나 자주·크게 생기는지 본다.
- 빈 트레이가 펌웨어 문제로 계속 ±15g 밖에서 흔들리면 유휴 상태에서 1분마다 영점을 반복할 수 있다 — 로그에 `calibrate failed after 2 attempts`가 이어지면 재시도 간격 조정 검토.
- 세션 직후 무응답이면 IO board가 다시 응답할 때까지(1분 점검) 결제가 막힌다.
- 기존 문제(수정 안 함): `HealthMqtt.DeadboltStatusAPI`가 `/health` 실패 시 이전 응답(`IOBoardRes`)을 지우지 않아 `LoadcellStatusAPI`가 오래된 `29`를 볼 수 있다(무응답이면 deadbolt `10`으로 결제는 막힘).
- −1100g 세션 YAML을 받으면 원인 확정.

## 8. 변경 파일 (Edge_Environment)

| 파일 | 변경 |
|---|---|
| `server/routes/RestAPI/LoadcellZeroset.js` | 확인·재영점 1회·즉시 재시도·장비 이상·경합 방지·로그 |
| `server/routes/Mqtt/HealthMqtt.js` | `LoadcellStatusAPI` 맨 앞 장비 이상 확인(`20`) |
| `server/routes/RestAPI/Payments.js` | 기록 중지·카메라 종료 성공 여부를 `fireAfterSession`에 전달(결제 흐름 변경 없음) |
| `README.md` | 결제 흐름 9단계에 영점 추가, "로드셀 영점(zeroset)" 절 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-carried-in-20261126"></a>

# 2026-11-26 들고 온 상품 규칙: 11-26 실기 반납 층 오청구

상품 번호는 1~12(구 92~103 −91)로 쓴다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-1-1795659665 | 3층 10 취출, 2층 8 취출 + 10 반납 | 8 | 11 (3층) |
| ses-1-1795661722 | 2층 11 취출, 5층 7 취출 + 11 반납 | 7 | 11 (2층) |

ses-1-1795659665 YAML은 새 번호(11)로, ses-1-1795661722 YAML은 구 번호(102·98·103)로 기록돼 있다 — 기기 모델·설정 확인 필요.

## 2. 원인

top·side 카메라를 모든 층이 공유해, 다른 층에서 꺼내 들고 온 상품이 반납 층 클립에 **취출 방향**으로도 잡힌다.
ses-1-1795659665 2층 혼합 분해에서 반납(+525g)은 세션 무게로 3층 11(실측 530g)에 맞았지만, 남은 취출 505g을
취출 방향 1위인 11로 판정했고, 반납과 같은 SKU라 "같은 SKU 반복은 분해하지 않는다" 가드에 걸려 분해 자체를 버렸다.
그래서 3층 11 청구가 남았다. 2층 8은 영상 2표뿐이라 후보가 없다(모델 문제).

## 3. 변경

`freezer_movements._split_mixed`: 취출 방향 후보(3표 이상)가 모두 반납 SKU이고, 그 반납이 모두 **다른 층** 취출 이력을
돌려놓은 것이면 들고 온 상품으로 본다. 반납은 연결하고, 이 층 취출은 영상 근거가 없으므로 무청구
(judgment reason `freezer_mixed_take:carried_in_unidentified`, 후보 비움). 남은 무게는 기존
`freezer_unbilled_weight_drop`으로 review가 된다. 같은 층 취출 이력의 같은 SKU는 지금처럼 분해하지 않는다.
취출 방향에 다른 SKU도 보이면 기존 분해 그대로다. 새 env·상수 없음.

## 4. 검증

저장 YAML 29세션(ses-1-1795661722 추가) CLOSE 재정산(영상 재추론 아님). HEAD 대비 바뀐 세션은 ses-1-1795659665 하나다.

| 세션 | HEAD | 지금 | 정답 대비 |
|---|---|---|---|
| ses-1-1795659665 | 11 (3층) | 청구 없음, 2층 review(미청구 505g) | 11 오청구 제거. 8은 영상 근거가 없어 review |
| ses-1-1795661722 | 11 (2층), 5층 review | 같음 | 아래 5절 |

```text
.venv/bin/python -m pytest -q
753 passed, 25 skipped (778 collected)
```

새 테스트: `tests/test_freezer_sessions_20261126.py` 5건(`fixtures/freezer_sessions_20261126.json` 2세션, 새 번호.
ses-1-1795661722는 class_id만 −91 변환). 규칙을 빼면 ses-1-1795659665 재생·들고 온 상품 테스트 2건이 실패한다.

## 5. 남은 것

- **ses-1-1795661722 5층 반납 무게 부족**: 마지막 하강(−520g) 뒤 상승이 +457.5g으로, 2층 11 실측 525g보다 67.5g 적다
  (반납 허용오차 25g 초과) → 반납 미확정이라 들고 온 상품 규칙까지 가지 않는다. 세션 총 −511.7g도 7(460g) 하나만
  빠진 것보다 50g 넘게 많아, 반납한 11이 저울에 다 실리지 않았을(벽·칸막이·다른 상품에 기댐) 가능성이 있다 — 영상 확인 필요.
  무게만 보면 "5층에서 꺼낸 것과 넣은 것이 거의 같은 무게"라 11 청구가 일관된다. 허용오차를 늘리면 4(475)·7(460)·8(500)이
  반납 무게로 구분되지 않아 바꾸지 않았다. 반납 무게가 맞았다면 결과는 청구 없음 + 5층 review다.
- 반납 층에서 꺼낸 상품의 검출 부족(8 2표, 7 3표): 후보가 없어 청구할 수 없고 review로 남는다. 모델 문제.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | `_split_mixed` 들고 온 상품 규칙 |
| `tests/test_freezer_sessions_20261126.py`, `tests/fixtures/freezer_sessions_20261126.json` | 신규 |
| `docs/03-judgment-and-settlement.md`, `crk_model/ledger/README.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-tray-spanning-20261126"></a>

# 2026-11-26 두 트레이에 걸친 상품: ses-1-1795668469

상품 번호는 1~12(구 92~103 −91)로 쓴다. YAML은 구 번호(102·99)로 기록돼 있다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-1-1795668469 | 5층 11 취출, 2층 8 취출 + 11 반납 | 8 | 없음 (2·5층 review) |

## 2. 원인

5층(트레이 2개)의 11이 두 트레이에 걸쳐 놓여 있었다. 채널별로 보면 다음과 같다.

| 채널 | 움직임 | 끝값 |
|---|---|---|
| ch0 | +37.5 → −448.3 (+32.5 → −416) | −410.8 |
| ch1 | +50 → −35 → −70 | −55 |

- 꺼내는 순간 두 채널이 함께 빠졌고 합은 −518.3g으로 11(530g)과 맞는다.
- 시작→끝 합은 −465.8g이다. 놓여 있던 동안 상품 일부(약 60g)가 로드셀 밖(트레이 사이 프레임·벽 등)에 걸쳐 있었던 것으로 보인다.

판정 결과는 다음과 같았다.
1. 트레이별 판정: ch0 −410, ch1 −55 모두 무게가 맞는 상품이 없어 둘 다 11 PARTIAL이었다.
2. 같은 정체성의 PARTIAL이 겹치면 대칭 오염으로 보고 모두 빼는 가드 때문에 청구가 없었다.
3. 5층 취출 이력이 없으니 2층 혼합 분해(−500 뒤 +525)가 반납을 연결하지 못해, 2층 8도 청구되지 않았다.

사용자 제안대로 층 전체로 보되, **시작→끝 합(−465.8g)으로 판정하면 4(핫도그 475g, 3표)로 잘못 바뀐다**.
그래서 두 트레이가 같은 순간 함께 빠진 하강 합을 쓴다.

## 3. 변경

| 위치 | 내용 |
|---|---|
| `freezer_returns.spanning_drop` | 두 채널 이상의 하강이 같은 시간 창에 겹치면 그 합(상품 크기 100g 이상) 중 가장 큰 것. 한 채널의 세그먼트는 겹치지 않으므로 겹치는 하강은 다른 채널이다 |
| `pipeline.tray_spanning_judgment` | 냉동 멀티 트레이 판정이 COMPLETE가 아니고, 판정한 트레이가 **모두 같은 한 상품 PARTIAL**이며, 함께 빠진 하강이 있으면 그 합으로 1회 재판정한다. **같은 상품 1개 COMPLETE일 때만** 채택하고, 아니면 기존 판정을 유지한다. reason `multi_tray_spanning[...]:drop=…g`, reason code `freezer_tray_spanning` |
| `freezer_returns.take_measurement` | 취출 이력 무게 측정값 후보에 함께 빠진 하강 합을 추가(등록 무게와 개수 게이트 안일 때만 선택). 11 이력이 518.3g으로 기록돼 2층 반납 525g과 맞는다 |
| `freezer_movements._split_mixed` | 혼합 분해가 세션 무게로 반납 SKU를 정했으면 그 SKU만 정산의 반납 증거로 넘긴다. 정산 시점에는 분해가 만든 같은 층 취출 이력(8, 500g — 반납 525g과 정확히 25g)도 후보로 겹쳐 세션 무게 반납이 거부됐다 |
| `settler` | 함께 빠진 무게로 판정한 층은 note `freezer_tray_spanning:trigger_ts=…`과 함께 review(시작→끝 순변화와 다름) |

보고용 층 무게(`weight_delta`)는 원본(−467.5g) 그대로다. 새 env·상수는 없다.

## 4. 검증

저장 YAML 30세션 CLOSE 재정산(영상 재추론 아님)이다. 트리거 단계 규칙은 기기 코드에 없었으므로, 멀티 트레이 미확정 트리거를
저장 후보로 채널별 재판정한 뒤 같은 함수(`tray_spanning_judgment`)로 근사 적용했다. HEAD 대비 바뀐 세션은 하나다.

| 세션 | HEAD | 지금 |
|---|---|---|
| ses-1-1795668469 | 청구 없음, 2·5층 review | **8**, 2·5층 review (5층 11은 2층 반납으로 취소) |

다른 멀티 트레이 트리거에서 함께 빠진 하강이 있는 경우는 이 세션 5층뿐이다.
ses-8-1795594034 4층(+50/−780)과 ses-7-1795593955 1층(+45/+261.7)은 부호가 달라 해당하지 않는다.

```text
.venv/bin/python -m pytest -q
758 passed, 25 skipped (783 collected)
```

- **새 테스트:** `tests/test_freezer_sessions_20261126.py` +5건. fixture에 이 세션을 추가했다(5층 트리거는 위 근사 재판정, `trigger_rejudged_tray_spanning_zones`).
- **실제 파이프라인 확인:** BOCPD 채널 분석에서도 두 채널 구간이 같은 시간 창으로 나와 규칙이 동작하는 것을 확인했다. 하강 시점이 다르면 합치지 않는다.
- **규칙을 빼고 확인:** 트리거 규칙을 끄면 파이프라인 테스트가, 정한 SKU 전달을 끄면 세션 재생 테스트가 실패한다.

## 5. 남은 것

- **5층에서 11 무게가 계속 60~70g 덜 잡힌다.** 두 세션 모두 11이 두 트레이에 걸쳐 놓였다.

  | 세션 | 동작 | 측정 | 11 무게 대비 |
  |---|---|---|---|
  | ses-1-1795661722 | 반납 | +427.5/+30 = 457.5g | −67.5g |
  | 이번 세션 | 시작→끝 | −465.8g | −64.2g |

  트레이 사이나 벽에 상품이 걸치지 않게 5층 진열 위치·트레이 간격을 확인해야 한다.
- **ses-1-1795661722는 그대로다.** 반납 때 함께 오른 합도 457.5g이라 이 규칙으로 맞지 않는다(반납 허용오차 25g 초과).
- **트레이 정체성이 다르면 적용하지 않는다.** 한 상품이 두 트레이에 걸쳤는데 트레이별 정체성이 다르게 나오거나, 함께 빠진 합으로도 맞지 않으면 지금처럼 review로 남는다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [service/pipeline.py](crk_model/service/pipeline.py) | `tray_spanning_judgment`, `_judge_tray_events`에서 호출 |
| [ledger/freezer_returns.py](crk_model/ledger/freezer_returns.py) | `spanning_drop`, `take_measurement`·`record_take_measured`에 `segments` |
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | 취출 이력에 `segments` 전달, 세션 무게로 정한 반납 SKU만 넘김 |
| [ledger/settler.py](crk_model/ledger/settler.py) | 취출 이력에 `segments` 전달, `freezer_tray_spanning` review |
| `tests/test_freezer_sessions_20261126.py`, fixture | 5건 추가, 세션 추가 |
| `docs/03-judgment-and-settlement.md`, `crk_model/ledger/README.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-carried-take-20261126"></a>

# 2026-11-26 들고 온 상품 후보 제외: ses-1-1795670038

상품 번호는 1~12(구 92~103 −91)로 쓴다. YAML은 구 번호로 기록돼 있다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-1-1795670038 | 2층 11 취출, 5층 7 취출 + 11 반납 | 7 | 11 (2층) |

ses-1-1795661722와 같은 동작이다. 이번에는 반납 무게가 맞았는데도 실패했다.

## 2. 원인

- **5층 무게:** −515 뒤 +210, +320이 올라왔다. 반납 +530g은 2층 11 이력(525g)과 맞았다.
- **5층 취출 판정:** 취출 무게는 530 − 44.2 = 485.8g이다. 그런데 취출 방향 후보에 들고 온 11이 1위(11표)로 들어 있었다. 7은 5표였다.
  - 공유 카메라라 2층에서 들고 오는 모습이 5층 클립에 취출 방향으로 잡혔다.
  - 라우터는 7 PARTIAL(25.8g 차)을 냈다.
  - 무게 기반 보완(`_derived_take`)은 취출 방향 1위인 11(530g)로 맞춰 보다가 44g이 어긋나 실패했다.
- **결과:** 분해 전체가 버려지고 2층 11 청구가 남았다.

들고 온 상품 규칙(#freezer-carried-in-20261126)은 "취출 후보가 들고 온 SKU뿐"인 경우만 다뤘다.
들고 온 상품과 실제로 꺼낸 상품이 같이 보이는, 더 흔한 경우를 놓쳤다.

## 3. 변경 (`freezer_movements._split_mixed`)

| 내용 | 이유 |
|---|---|
| 다른 층 취출을 돌려놓은 반납 SKU는 이 층 취출 후보에서 빼고 판정한다. 남는 후보가 없으면 기존 들고 온 상품 규칙(무청구 review) | 이번 세션 |
| 반납 구간이 마지막 하강 뒤 상승이 아니면, 첫 하강 앞 상승(반납 → 취출)도 본다. 단 반납 방향 SKU의 앞선 취출 이력과 무게가 직접 맞을 때만(세션 무게 보완 없음) | 들고 온 상품을 먼저 놓고 꺼내는 순서. 손으로 누른 하중(+165 뒤 −690 같은)과 구분 |
| 반납 방향 후보가 없을 때의 세션 무게 분해를 순변화 50g 미만으로 한정하지 않는다(상품 크기 하강·상승은 그대로 필요) | 7 취출 + 11 반납은 순변화가 +60g 안팎이라 D2 조건을 넘는다 |

## 4. 검증

저장 YAML 31세션 CLOSE 재정산(영상 재추론 아님, 트리거 단계 두 트레이 규칙은 저장 후보로 근사)이다. 바뀐 세션은 다음과 같다.

| 세션 | 이전 | 지금 |
|---|---|---|
| ses-1-1795670038 | 11 (2층) | **7**, 2층 review |
| ses-2-1794812242 (1층 1 취출 → 3층 3 취출 + 1 반납, 정답 3) | 3, 1·3층 review | 3, 1층 review — 들고 온 1이 3층 후보에서 빠져 "2위 후보와 비슷함" review가 사라짐 |

나머지 29세션은 청구·review·note가 같다.

같은 동작의 변형 7가지는 가상 이벤트로 고정했다. 모두 2층 11 취출 뒤 5층 이벤트를 두었다.

| 변형 | 결과 |
|---|---|
| 취출 → 반납 | 7 |
| 반납 → 취출 | 7 |
| 반납 방향 없음 +30g | 7 |
| 반납 방향 없음 +60g | 7 |
| 실제 취출만 보임 | 7 |
| 7 미검출 | 청구 없음 + 5층 review |
| 누름 + 취출 (반납 아님) | 11 유지 |

수정 전 코드로 돌리면 이 세션 재생과 변형 4가지가 실패한다.

```text
.venv/bin/python -m pytest -q
766 passed, 25 skipped (791 collected)
```

## 5. 남은 것

- **ses-1-1795661722:** 5층 반납 무게가 457.5g으로 11(525g)보다 67.5g 적어 연결되지 않는다(반납 허용오차 25g 초과). 5층 진열 위치 확인이 필요하다(#freezer-tray-spanning-20261126 5절).
- **이 층에서 꺼낸 상품이 영상에 3표 미만이면** 청구할 수 없고 review로 남는다(ses-1-1795659665 2층 8).
- **반납 → 취출 순서에서 반납 앞에 누름이 섞이면** 반납 구간 무게가 커져 맞지 않는다(예: +30 +525 −480). 이때는 기존처럼 review로 남는다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | 들고 온 SKU 후보 제외, 반납 → 취출 순서, 반납 방향 없는 분해 조건 |
| `tests/test_freezer_sessions_20261126.py`, fixture | 변형 7가지, 세션 추가 |
| `docs/03-judgment-and-settlement.md`, `crk_model/ledger/README.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-carried-retry-20261126"></a>

# 2026-11-26 손에 든 후보를 뺀 취출 재판정: ses-7-1795671117

상품 번호는 1~12(구 92~103 −91)로 쓴다. YAML은 구 번호로 기록돼 있다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-7-1795671117 | 4층 4 취출, 1층 만두 취출, 4층 12 취출, 3층 4 반납 | 만두 + 12 | 12 (1층 review) |

4층 4는 3층 반납으로 정상 취소됐고, 12도 정상 청구됐다. 1층 만두만 빠졌다.

## 2. 원인

1층 클립(−370g)에 4층에서 꺼내 손에 든 4(핫도그)가 163표로 잡혔다. 이 표는 클립 시작부터 보였고, T2 held 판정으로도 113표가 손에 든 트랙이었다.
실제로 꺼낸 만두는 5가 5표, 6이 6표였다. 1위의 10%(16표)인 share 하한에 걸려 후보에서 빠졌다.
남은 후보(4, 12)로는 370g이 맞지 않아 12×2 PARTIAL이 됐다. 교차존 보정이 이것을 지워 청구가 없었다(review).

## 3. 변경

`pipeline.carried_take_retry`는 트레이 1개 취출 판정이 COMPLETE가 아닐 때만 1회 다시 판정한다.
- **손에 든 후보:** T2 held 표(`held_shadow`)가 그 후보 표의 절반 이상인 클래스다. 보류 중인 표 몰수(T2 active)는 쓰지 않고, shadow 계측값만 읽는다.
- **share 탈락 후보 복구:** 손에 든 후보를 뺀 최다 득표 x `min_vote_share`(0.1) 이상이면 되살린다.
- **재판정과 채택:** 무게와 구간은 그대로 두고 영상 후보만 바꿔 라우터를 다시 돌린다. **COMPLETE일 때만 채택**하고, 아니면 기존 판정을 유지한다.
- **표시:** 채택하면 judgment reason은 `carried_retry[...]`, reason code는 `freezer_carried_retry`이다. 되살린 후보는 이벤트 영상 후보에 덧붙인다.
- **review:** 정산은 채택한 층을 review로 올린다(note `freezer_carried_retry:trigger_ts=…`). 처음부터 확정된 판정이 아니고, 진열 상품을 손에 든 상품으로 잘못 판정할 가능성이 남기 때문이다(7월 10·11차 실기에서 정답 오판 5건·3건).
- **동작 조건:** held 판정이 꺼져 있으면(`HELD_TRACK_DEMOTION=off`) 동작하지 않는다. 멀티 트레이 판정 경로에는 적용하지 않는다.

새 env·상수는 없다.

## 4. 검증

저장 YAML 35세션을 재생했다. 트리거 단계 규칙은 기기 코드에 없었으므로, 저장 후보와 투표 요약으로 같은 함수를 적용한 근사다(영상 재추론 아님).
HEAD 대비 바뀐 세션은 하나다.

| 세션 | HEAD | 지금 |
|---|---|---|
| ses-7-1795671117 | 12 (4층), 1층 review | **6 (1층) + 12 (4층)**, 1·4층 review |

COMPLETE가 아닌 취출 트리거 63개(PARTIAL 33, NO_DETECTION 30) 중 재판정 조건에 드는 것은 6개였다.
- **채택(2개):** 이 세션 1층과 ses-1-1795594411 5층(PARTIAL 9+12 → COMPLETE 9, 정답 9)이다. 뒤쪽은 멀티 트레이라 이번 코드 범위 밖이고, 지금 기기 코드의 ③이 이미 같은 결과를 낸다.
- **버림(4개):** COMPLETE가 아니어서 기존 판정을 유지했다.

청구된 취출 71개 중 청구 상품이 held 다수로 표시된 경우는 6건이다. 정답을 아는 5건은 모두 다른 층에서 들고 온 상품이었고, 정답 취출이 held로 잘못 표시된 경우는 없었다.

```text
.venv/bin/python -m pytest -q
771 passed, 25 skipped (796 collected)
```

새 테스트는 `tests/test_freezer_sessions_20261126.py` +5건이다. fixture에 이 세션을 추가했다(1층은 위 근사, `trigger_rejudged_carried_zones`).
재판정 호출을 끄면 파이프라인 테스트가, review 표시를 끄면 세션 재생·review 테스트가 실패한다.

## 5. 남은 것

- **만두 종류:** 1층 만두가 5인지 6인지는 사용자 설명에 없다. 재판정은 6으로 봤다(5·6은 혼동 쌍).
- **ses-3-1795670834:** 3층 만두 2 → 1층 2 취출 + 만두 반납이다. 정답을 정할 근거가 없어 이번 변경과 완화책 모두 적용하지 않았다(사용자 결정).
  - 2(750g)와 만두 2개(740·746g)가 무게로 구분되지 않는다.
  - 1층 취출 영상은 들고 온 만두가, 반납 영상은 방금 꺼낸 2가 덮는다.
  - 층별 상품 배치 정보는 없다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [service/pipeline.py](crk_model/service/pipeline.py) | `carried_take_retry`, 트레이 1개 판정 경로에서 호출 |
| [ledger/settler.py](crk_model/ledger/settler.py) | 트리거 재판정 review를 두 트레이·손에 든 후보 공통으로(`freezer_carried_retry` 추가) |
| `tests/test_freezer_sessions_20261126.py`, fixture | 5건 추가, 세션 추가 |
| `docs/03-judgment-and-settlement.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-close-swap-20261126"></a>

# 2026-11-26 마감 정산 다른 한 종 교체 기준: ses-1-1795676588

상품 번호는 1~12로 쓴다. YAML도 새 번호로 기록돼 있다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-1-1795676588 | 2층 8·10 취출, 3층 11 취출, 용가리 7 취출 | 8 + 10 + 11 + 7 | 8 + 10 + 11 + **4** |

사용자 설명은 "4층에서 용가리"였지만, YAML에서 7을 취출한 트리거는 zone 5다.
트리거 판정 4개(2층 10·8, 3층 11, 5층 7)는 모두 맞았다. 5층만 마감 정산에서 7이 4(핫도그)로 바뀌었다.

## 2. 원인

- **스냅 게이트 실패:** 5층 트리거는 ch0 −475g으로 7(460g)을 COMPLETE로 확정했다. ch1 −5g은 작은 채널이라 판정에서 뺐다.
  마감 정산 ④는 존 순변화 −480g을 쓴다. 7과 20g 차이라 게이트(15g)를 넘었다. 2종 조합도 없었다.
- **다른 한 종 교체:** 마지막 구제인 `_single_species_swap`이 동작했다.
  - 원래 클래스 7(29표, conf 1.0)을 후보 풀에서 **먼저 뺀 뒤** 증거 하한을 쟀다.
  - 다른 층 무게로 설명된 8·10·11도 빠지고 4(8표, conf 0.31)만 남았다. 남은 풀의 1위라 득표율 하한(1위 대비 0.5)을 그대로 통과했다.
  - 4는 475g으로 −480g과 5g 차이라 교체됐다.
- **4의 정체:** 옆 카메라 아래쪽 끝에서 잡힌 conf 0.6~0.77 검출이다. 바로 앞 프레임의 너겟(8)과 같은 위치이고, 취출 방향 표는 없다. 모델이 너겟 일부를 핫도그로 본 것으로 보인다.

이 경로는 "영상이 강하게 지목한 다른 한 종"(ses-5 재구성: 원래 10표, 교체 후보 28표·conf 1.0)을 위한 것이다.
여기서는 무게만 더 맞는 약한 후보를 골랐다. 무게만으로 상품을 정하지 않는다는 원칙과도 어긋난다.

## 3. 변경

`settler._single_species_swap`의 증거 하한(`combo_min_vote_ratio` 득표율 또는 `combo_min_conf`)을 **원래 판정 클래스를 포함한 풀**에서 잰 뒤, 원래 클래스를 후보에서 뺀다.
2종 조합(`_vision_combo`)이 스냅 클래스를 풀에 둔 채 하한을 재는 것과 같은 기준이다.
- 이 세션: 4는 8표 < 29 × 0.5, conf 0.31 < 0.8이라 빠진다. 교체 없이 트리거 판정 7을 유지한다(`freezer_close_gate_failed:zone5:keep_incremental`). 5층은 원래대로 review(`ambiguous_runner_up_complete`)다.
- ses-5 재구성: 68은 28표로 풀 1위라 그대로 교체된다.

순변화에 작은 채널(−5g)을 넣는 ④의 무게 계산은 바꾸지 않았다. 모든 냉동 존의 스냅에 영향을 주고, 이 세션도 7이 15g 경계에 걸려 근거가 약하기 때문이다.
새 env·상수는 없다.

## 4. 검증

저장 YAML 36세션을 재정산했다(영상 재추론 아님).
다른 한 종 교체가 일어난 세션은 이 세션 하나였다. 바뀐 세션도 이 세션뿐이다.

| 세션 | 수정 전 | 지금 |
|---|---|---|
| ses-1-1795676588 | 8 + 10 + 11 + 4 | **8 + 10 + 11 + 7** (정답) |

```text
.venv/bin/python -m pytest -q
774 passed, 25 skipped (799 collected)
```

새 테스트는 두 건이다.
- `tests/test_ledger.py`: 원래 클래스보다 증거가 약한 후보는 무게가 더 맞아도 교체하지 않는다. 기존 교체 테스트(ses-5 재구성)와 약한 증거 테스트는 그대로 통과한다.
- `tests/test_freezer_sessions_20261126.py`: 이 세션 재생에서 5층은 7이고 교체 note가 없다. fixture에 세션을 추가했다(기존 5세션 항목은 그대로).

수정을 되돌리면 `tests/test_ledger.py` 새 테스트가 실패하는 것을 확인했다.

## 5. 남은 것

- **모델:** 5층 클립에서 너겟 일부를 핫도그(4)로, 2·3층 클립에서 10·11을 서로 섞어 봤다(10·11은 혼동 쌍). 트리거 판정은 무게로 맞췄지만 모델 혼동은 남아 있다.
- **세 층 모두 review:** 각 층에 표가 비슷한 다른 후보가 있어 `ambiguous_runner_up_complete`로 review가 된다. 이번 변경과 무관한 기존 동작이다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/settler.py](crk_model/ledger/settler.py) | `_single_species_swap` 증거 하한을 원래 클래스 포함 풀 기준으로 |
| `tests/test_ledger.py` | 1건 추가 |
| `tests/test_freezer_sessions_20261126.py`, fixture | 1건 추가, 세션 추가 |
| `docs/03-judgment-and-settlement.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-ab-20261126"></a>

# 2026-11-26 수정안 A·B: ses-3-1795673059, ses-4-1795673607

상품 번호는 1~12로 쓴다. 두 YAML 모두 새 번호로 기록돼 있다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-3-1795673059 | 1층 2 취출, 2층 12 취출, 3층 10 취출 | 2 + 12 + 10 | 2 + **2** |
| ses-4-1795673607 | 3층 6·10 취출, 2층 8 취출 후 3층 반납 | 6 + 10 | 없음 |

ses-3의 "2층에서 13"은 13번 상품이 없어, 2층 무게 −210g에 맞는 12(닭발 200g)로 봤다.

## 2. 원인

- **A — ses-3 2층 2 중복 청구 (로직):**
  - 1층에서 2(750g)를 든 하강(66.3~67.2초)이 2층 트리거가 열린 뒤(65.6초)였다. 그래서 2층 클립에 2가 꺼내는 방향으로 찍혔고 head_votes는 0이다.
  - 2층 −210g은 2로 어떤 개수도 맞지 않는다. 그런데 carried-over 억제는 head_votes ≥ 5일 때만 동작했다.
  - 교차존 보정도 "다시 판정해도 2 PARTIAL이 이기면 유지" 규칙이라 무게를 보지 않고 남겼다(`cross_zone_penalty_gate_failed:keep_original`).
- **B — ses-4 3층 6 미청구 (로직):**
  - ch0 −405g, ch1 −490g 두 트레이가 모두 6 PARTIAL로 판정됐다(영상 후보가 6 하나).
  - 가드 ②(PARTIAL끼리 같은 정체성이면 대칭 오염으로 보고 전부 제외)가 둘 다 뺐다. 두 하강이 다른 순간이라 걸침 재판정도 안 됐다.
  - 6은 99표이고 손에 든 흔적이 없으며, 층 무게 895g이라 최소 1개는 들어 있다.
- **모델:**
  - ses-3: 2층 12는 검출 대부분이 투표 진입 신뢰도 미달로 1표였다. 3층 10은 손에 든 2(202표)에 가려 7표로 share 탈락했고, ch1 −585g이 530g과 55g 차이다.
  - ses-4: 3층 10은 주로 11로 봤다(11 7표, 10 1표). 2층 너겟은 4·8 혼동이지만, 3층 반납과 연결돼 최종 무청구다(정답과 같음).

## 3. 변경

### A. 다른 층에서 이 트리거가 열린 동안 꺼낸 상품 (`ledger/freezer_carried_over.py`)

carried-over 억제의 "다른 층에서 온 상품" 지문에 하나를 더했다.
앞서 C를 청구한 **다른 층** 이벤트의 무게 하강이 이 이벤트가 열린 동안(ts ~ 마지막 변화 시각) 끝난 경우다.
층끼리 같은 로드셀 시계라 영상-무게 시각 맞춤은 필요 없다.

나머지 조건(앞선 청구, 이 층 무게가 C의 어떤 개수와도 근접 밴드 밖, PARTIAL만)은 그대로다.
이 지문은 **이 층 하강이 C 1개보다 상품 크기(100g) 이상 가벼울 때만** 쓴다. 이 층에서는 C 1개가 빠질 수 없었다는 뜻이다.
두 층에서 C를 하나씩 꺼낸 진짜 취출은 다음 셋 중 하나라 지우지 않는다(사용자 확인 질문, 같은 날 보완).
- 무게가 C에 가깝다.
- 일부가 로드셀 밖에 걸쳐 덜 읽혔다(−715·−680g / 750g).
- C와 다른 상품을 함께 꺼내 더 무겁다(−1000g).

다음이면 역시 쓰지 않는다.
- 이 층 하강이 상품 크기(100g) 미만이다. 접촉 잔여는 기존 규칙(지문 중복 PARTIAL 제거·미청구 review) 몫이다.
- 이 층에 상품 크기 이상 올라간 구간이 있다. 이 층 취출 + 반납 혼합이면 C 취출이 실제일 수 있다.
- 출처 층 청구가 그 층 무게와 맞지 않는다. 어느 쪽이 실제 취출인지 가를 수 없다.

note는 기존 형식 뒤에 `:lifted_during_trigger`를 붙인다. 층은 review다. 빼낸 자리를 다른 상품으로 채우지 않는다.

### B. 같은 한 상품만 보인 두 트레이 (`service/pipeline.py`)

`tray_shared_identity_judgment`가 동작하는 조건은 셋이다.
- 멀티 트레이의 상품 트레이가 모두 같은 한 상품 C의 PARTIAL이다.
- 그래서 가드 ②가 전부 뺐고, 청구가 없다.
- 걸침 재판정도 안 됐다.

이때 **트레이 무게가 뒷받침하는 개수만큼** C를 PARTIAL로 청구한다. 남은 무게는 reason에 `unexplained=Xg`로 남긴다.
- **영상이 C 하나만 봤을 때만:** 다른 후보는 모두 3표 미만(노이즈)이거나 투표 필터에서 탈락했어야 한다(사용자 결정, 같은 날 보완). 다른 상품도 영상에 보였으면 다른 트레이가 그 상품일 수 있다. 3표는 정산 `_COMBO_VOTE_FLOOR`·혼합 분해의 "영상이 봤다" 기준과 같다.
- **트레이별로 센다:** 트레이 무게가 C n개(n≥1)의 근접 밴드(2×gate_n, 1개면 30g — 트리거 near-gate와 같은 폭) 안이면 n개다.
- **무게가 다른 상품이 설명하면 세지 않는다:** 무게가 C와 확실히 다른(단위무게 차 15g 초과) 다른 상품 1개가 그 트레이 무게를 허용오차(15g) 안에서 설명하면 세지 않는다.
  - 무게가 비슷한 다른 상품을 모델이 못 보고 꺼낸 경우다. 이때 1개만 청구하고 partial로 드러낸다.
  - 예: 너겟 500g + 오리로스 523g, 매운오리 750g + 대패오리 720g, 핫도그 475g + 너겟 500g. 이전에는 같은 상품 2개로 셌다.
  - 무게가 같은 쌍(5·6, 10·11)은 무게로 가를 수 없어 이 거부 근거로 쓰지 않는다.
  두 트레이에서 C를 하나씩 꺼냈는데 각각 15~30g 어긋나 둘 다 PARTIAL이 된 경우는 2개다(−390/−395, −345/−340 → 6×2).
- **밴드 밖:** 어느 트레이도 밴드 안이 아니면, 한 트레이라도 C 1개 무게(허용오차 포함)만큼 빠졌을 때만 1개다.
  ses-4는 −405(35g 어긋남)·−490(120g)이라 1개다.
- **무게가 맞으면:** 두 트레이 무게가 C와 맞으면(−370/−372) 원래 경로(트레이별 COMPLETE 합산)로 2개다. 이 규칙은 관여하지 않는다.

다음이면 쓰지 않는다(가드 ② 유지).
- C가 손에 든 후보다(held_shadow 다수). 판정은 `carried_take_retry`와 같은 함수(`_carried_classes`)다.
- 어느 트레이도 밴드 안이 아니고 C 1개만큼도 빠지지 않았다. 어느 트레이에서도 C를 들어 올렸다고 볼 수 없는, 가드 ②가 막는 대칭 오염 모양이다(130g 상품, 두 트레이 −80g).

judgment reason은 `multi_tray_shared_identity[...]`, reason code는 `freezer_tray_shared_identity`다.
정산은 note `freezer_tray_shared_identity:trigger_ts=…`를 남긴다. 존 상태는 partial이다(review보다 높은 단계).

새 env·상수는 없다.

## 4. 검증

저장 YAML 36세션을 재정산했다(영상 재추론 아님). B는 트리거 단계라 저장 채널 판정에 같은 함수를 적용한 근사다.

**HEAD(c9c8769) 대비 바뀐 세션은 4개이고, 모두 정답이 있는 세션에서 정답 쪽으로만 움직였다. 정답이 없는 18세션은 하나도 바뀌지 않았다.**

| 세션 | HEAD | 지금 | 변경 |
|---|---|---|---|
| ses-7-1795671117 | 12 | 6 + 12 | 손에 든 후보 제외 재판정 |
| ses-1-1795676588 | 4 + 8 + 10 + 11 | 7 + 8 + 10 + 11 | 다른 한 종 교체 기준 |
| ses-3-1795673059 | 2 + 2 | 2 (2층 review) | A |
| ses-4-1795673607 | 없음 | 6 (3층 partial) | B |

정답을 아는 18세션(상품 34개)의 버전별 결과다.

| 버전 | 세션 정답 일치 | 맞게 청구 | 과청구 | 미청구 |
|---|---:|---:|---:|---:|
| 기기 기록 | 2 | 17 | 18 | 17 |
| 7bb4f25 (11-25 기기) | 2 | 17 | 19 | 17 |
| 2bd9258 (11-26 작업 전) | 2 | 17 | 18 | 17 |
| HEAD c9c8769 | 7 | 20 | 11 | 14 |
| 지금 | **9** | **23** | **9** | **11** |

이전 버전보다 나빠진 세션은 없다.
- **A 확인:** 처음 시제품은 11-25 ses-3-1795594851 1층(−65g)을 기존 지문 중복 PARTIAL 규칙보다 먼저 처리했다. 청구는 같았지만 경로가 바뀌었다. 상품 크기 미만 조건을 넣어 기존 경로로 되돌렸다.
- **B 확인:** 기존 가드 ② 테스트(130g 상품, 두 트레이 −105g = 각각 1개에서 25g 차, 근접 밴드 안)는 **의도적으로 기대값을 바꿨다**. 무청구였다가 이제 2개 partial이다. 두 트레이에서 같은 상품을 하나씩 꺼낸 경우라 사용자 요청과 같다.
  가드 ②가 계속 막아야 하는 모양(두 트레이 −80g, 1개보다 확실히 가벼움, 합도 1개와 안 맞음)은 새 테스트로 남겼다.
- **보완 전후:** 같은 날 보완(A 무게 조건, B 트레이별 개수, B 영상 단독·무게 거부 조건) 전후의 36세션 결과와 fixture는 같다. 저장 데이터에 같은 상품을 두 곳에서 하나씩 꺼낸 사례나 무게가 비슷한 상품을 놓친 사례가 없어 테스트로 검증했다.

```text
.venv/bin/python -m pytest -q
800 passed, 25 skipped (825 collected)
```

새 테스트는 `tests/test_freezer_sessions_20261126.py` +23건, `tests/test_service.py` +1건(가드 ② 유지 모양)이다.
- **A:** 제거 + review, 하강 시각·혼합·상품 크기 미만·출처 무게 불일치·무게 일치 5가지는 미동작. 두 층에서 같은 상품을 하나씩 꺼내면 무게 4가지(맞음·35g·70g 덜 읽힘·다른 상품 함께) 모두 둘 다 청구.
- **B:** 실제 BOCPD 파이프라인에서 1개 partial(ses-4 모양), 근접 밴드 트레이 2개 → 2개(2가지), 무게가 맞으면 기존 COMPLETE 2개. 무게가 다른 상품이 설명하는 트레이는 세지 않음(3가지 → 1개). 다른 상품이 3표 이상 보이면 미동작, 2표 노이즈는 무시. 손에 든 후보·1개 무게 미달은 미동작. 정산 partial + note.

fixture에 두 세션을 추가하고, 핵심 note에 A·B note를 넣었다. 기존 6세션 항목은 새 키(`trigger_rejudged_shared_identity_zones`) 외에 그대로다.
다음을 되돌리면 해당 새 테스트가 실패하는 것을 확인했다.
- A 전체, A의 무게 조건
- B 전체, B의 트레이별 개수, B의 영상 단독 조건, B의 무게 거부 조건

기존 테스트 기대값을 바꾼 것은 위 가드 ② 테스트 하나다.

## 5. 남은 것

- **모델:** ses-3 2층 12·3층 10, ses-4 3층 10은 영상 근거가 약해 청구하지 못한다. 각각 review·partial로 드러난다.
- **B의 개수 한계:** 트레이 무게가 근접 밴드(30g) 밖으로 어긋나면 그 트레이는 세지 않는다. 같은 상품을 두 트레이에서 하나씩 꺼냈는데 둘 다 30g 넘게 어긋나면 1개만 청구된다(partial로 드러남).
- **B의 정체성 한계:** 영상이 C만 봤고, 다른 트레이에서 무게가 C와 거의 같은 다른 상품(15g 이내 — 4·7, 1·10·11 등)을 모델이 못 보고 꺼냈으면 C로 센다. 무게로 가를 수 없는 경우라 모델 문제다. 한 트레이 COMPLETE 경로도 같다.
- **B의 남은 위험:** 영상이 본 C를 실제로는 꺼내지 않았고, 두 트레이 모두 다른 상품이면 1개를 잘못 청구할 수 있다(partial로 드러남). 손에 든 후보는 held 판정으로 걸러진다.
- **A의 무게 한계:** 진짜로 C를 꺼냈는데 이 층 무게가 C보다 100g 넘게 덜 읽히면, 다른 층의 같은 C 하강이 겹칠 때 지워진다(review로 드러남).
- **A 위험 검토(B의 "무게 비슷한 상품" 위험과 같은 것이 있는지):**
  - **같은 위험은 없다:** A는 청구를 지우기만 하고 상품을 정하거나 개수를 늘리지 않는다. 지우는 것도 이 층 무게로 C 1개가 빠질 수 없을 때(C보다 100g 이상 가벼움)뿐이다. 그래서 무게가 비슷한 다른 상품을 C로 세는 일이 생기지 않는다.
  - **무게가 C에 가깝거나 무거운 다른 상품:** A는 손대지 않는다(기존 동작 그대로).
  - **출처 층이 C를 잘못 본 경우:** 이 층 무게가 C일 수 없다는 판단은 그대로라, 지우는 결과는 맞다.
  - **양쪽 다 지워지는 일:** 없다. 출처 층은 무게가 C와 맞아야 하고 이 층은 C보다 확실히 가벼워야 하므로 둘 다 해당할 수 없다.
  - **실제로 확인한 경우:** 나중에 그 상품을 이 층에 반납하면 반납이 출처 층 취출 이력과 맞아 0개가 된다(테스트 추가). 두 상품 PARTIAL, 출처 층 트리거가 더 늦게 열린 경우는 교차존 보정·지문 중복 PARTIAL 제거가 기존대로 처리해 과청구가 없다.
- **실기 확인:** B는 기기에 올려야 실제로 동작한다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/freezer_carried_over.py](crk_model/ledger/freezer_carried_over.py) | A: `_lifted_during` 지문, note 접미사 |
| [ledger/settler.py](crk_model/ledger/settler.py) | A에 상품 크기 전달, B 정산 note |
| [service/pipeline.py](crk_model/service/pipeline.py) | B: `tray_shared_identity_judgment`, `_carried_classes` 공용화 |
| `tests/test_freezer_sessions_20261126.py`, fixture | 17건 추가, 세션 2개 추가 |
| `tests/test_service.py` | 가드 ② 테스트 기대값 변경(두 트레이 근접 밴드 → 2개), 가드 ② 유지 모양 1건 추가 |
| `docs/03-judgment-and-settlement.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-partial-lot-20261126"></a>

# 2026-11-26 층 무게로 확인된 PARTIAL 취출 이력: ses-1-1795681459

상품 번호는 1~12로 쓴다. YAML도 새 번호다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-1-1795681459 | 3층 11 취출, 2층 8 취출 + 11 반납 | 8 | **11** |

영상은 셋 다 잡았다. 취출 방향은 11(7표)·8(6표), 반납 방향은 11(7표)이다. 4(핫도그) 22표는 모델 오검출이고, 판정에는 쓰이지 않았다.

## 2. 원인 (로직)

- **3층 판정:** ch0 +31.25g(작은 채널)은 판정에서 빠졌다. ch1 −557.5g만으로 11을 봐서 27.5g이 어긋났고 PARTIAL이 됐다(`unique_refit+full_delta_unexplained`). 층 순변화 −526.25g은 11과 3.75g 차이다.
- **혼합 분해의 이력:** `resolve_mixed_movements`는 COMPLETE 취출만 취출 이력에 넣는다. 그래서 3층 11이 이력에 없었다.
  - 2층 −525/+510 움직임에서 반납 +510g(11)을 맞출 이력이 없었다.
  - 그 결과 8 취출 + 11 반납 분해가 실패했다(`unmatched_return:zone2:+20.0g`). 2층은 무청구, 3층 11은 그대로 청구됐다.
- **정산 반납 매칭과의 차이:** 뒤 단계 `_pass_returns`는 원래 PARTIAL을 포함한 모든 취출을 이력에 넣는다. 두 단계의 기준이 달랐다.

## 3. 변경 (`ledger/freezer_movements.py`)

혼합 분해의 취출 이력에 COMPLETE 취출과 함께, **청구 상품 합이 층 순변화를 개수 게이트(gate_n, 1개면 15g) 안에서 설명하는 PARTIAL 취출**을 넣는다(`_floor_weight_verified`).
무게로 확인되지 않은 PARTIAL(정체성만 보존한 청구 등)은 지금처럼 넣지 않는다.
(같은 날 폭을 근접 밴드 2·gate_n(1개면 30g)으로 넓혔다 — [근접 밴드 취출 이력](#freezer-near-lot-20261126).)
이력 무게는 기존 `take_measurement`를 그대로 쓴다. 3층은 층 순변화 526.25g이 선택돼 반납 510g과 16.25g 차이(반납 허용오차 25g 안)다.

결과:
- 2층은 8 취출(반납 510 − 순변화 20 = 490g, 8과 10g 차) + 11 반납으로 분해된다.
- 반납이 3층 11 이력과 맞아 3층 11은 취소된다.
- 청구는 **8**(정답)이다. 3층은 PARTIAL 판정이 남아 존 상태가 partial이다(청구 없음).

새 env·상수는 없다.

## 4. 검증

저장 YAML 37세션을 재정산했다(영상 재추론 아님). **바뀐 세션은 이 세션뿐**이고, 다른 36세션은 청구·상태·note가 모두 그대로다.

정답을 아는 19세션(상품 35개) 기준 결과다.

| 기준 | 세션 정답 일치 | 맞게 청구 | 과청구 | 미청구 |
|---|---:|---:|---:|---:|
| c9c8769 (오늘 오후 커밋 전) | 7 | 20 | 12 | 15 |
| HEAD fca7768 (이 변경 전, 기기 결과와 같음) | 9 | 23 | 10 | 12 |
| 지금 | **10** | **24** | **9** | **11** |

```text
.venv/bin/python -m pytest -q
803 passed, 25 skipped (828 collected)
```

fixture에 이 세션을 추가했고, 기존 8세션 항목은 그대로다. 새 테스트는 두 건이다.
- 이 세션 재생: 8 청구, 분해 note.
- 3층 순변화가 11과 60g 어긋나면 이력에 넣지 않음.

이 변경을 되돌리면 세션 재생 테스트 2건이 실패한다.

## 5. 남은 것

- **트리거 단계:** 기기 트리거 판정은 여전히 PARTIAL(작은 채널 제외)이다. 층 전체 무게로 트리거 판정을 다시 하는 것은 이번 범위가 아니다. 정산 결과는 이 변경으로 맞는다.
- **모델:** 4(핫도그) 22표는 너겟(8) 오검출로 보인다(4·8 혼동). 판정에는 영향이 없었다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | `_floor_weight_verified`, 혼합 분해 이력 조건 |
| `tests/test_freezer_sessions_20261126.py`, fixture | 2건 추가, 세션 추가 |
| `docs/03-judgment-and-settlement.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경도 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-near-lot-20261126"></a>

# 2026-11-26 근접 밴드 취출 이력: ses-1-1795682705

상품 번호는 1~12로 쓴다. YAML도 새 번호다. 기준 코드는 앞 절까지 커밋된 `55e2deb`(기기와 같음)다.

## 1. 배경

| 세션 | 동작 | 정답 | 기기 청구 |
|---|---|---|---|
| ses-1-1795682705 | 2층 10 취출, 3층 6 취출 + 10 반납 | 6 | **11** |

- 2층 −510g: 영상은 11(67표)로 봤다. 10·11은 같은 530g이라 모델이 헷갈린 것이다.
- 3층: −370g(6 취출) 뒤 +530g(10 반납), 순변화 +155g. 영상은 취출 방향 11(17표)·6(11표), 반납 방향 11(29표)·6(13표)을 봤다.
- 반납도 11로 봤으므로 정체성은 일관된다. "2층 11 취출 → 3층에 11 반납"으로 연결되면 청구는 6만 남는다.

## 2. 원인 (로직)

- **2층 판정:** −510g은 11과 20g 차다. 개수 게이트(gate_n 15g) 밖, 근접 밴드(2·gate_n 30g) 안이라 트리거가 정체성·개수를 보존해 PARTIAL로 청구했다(`freezer_vision_first_near_gate`, 접촉 하중 오염 마진).
- **혼합 분해의 이력:** 앞 절 `_floor_weight_verified`는 gate_n(15g) 안의 PARTIAL만 이력에 넣었다. 2층 11이 이력에 없었다.
  - 3층 −370/+530에서 반납 +530g을 맞출 이력이 없어 분해가 실패했다.
  - 정산 반납 매칭은 3층을 순변화 +155g 반납으로만 봐서 11(510g)과 맞지 않았다(`freezer_return_unresolved:weight_mismatch`).
  - 결과: 2층 11 청구 유지, 3층 6 미청구(review).
- 즉 **청구는 했는데 반납으로 취소될 수 없는 취출**이었다. 청구 기준(근접 밴드)과 이력 기준(gate_n)이 달랐다.

## 3. 변경 (`ledger/freezer_movements.py`)

`_floor_weight_verified`의 폭을 근접 밴드 2·gate_n(1개면 30g)으로 넓혔다.
- 트리거 near-gate(near_factor 2.0), `_weight_decisively_inconsistent`와 같은 폭이다. 새 상수·env는 없다.
- 30g 밖 PARTIAL과 정체성만 보존한 청구(무게가 상품과 크게 다름)는 지금처럼 넣지 않는다.

결과:
- 3층이 6 취출(반납 530 − 순변화 155 = 375g, 6과 5g 차) + 11 반납으로 분해된다.
- 반납이 2층 11 이력(510g, 20g 차, 반납 허용오차 25g 안)과 맞아 2층 11은 취소된다.
- 청구는 **6**(정답)이다. 2층은 PARTIAL 판정이 남아 존 상태가 partial이다(청구 없음).

## 4. 검증

저장 YAML 38세션을 재정산했다(영상 재추론 아님). **바뀐 세션은 이 세션뿐**이다.
새 폭으로 이력에 새로 들어가는 PARTIAL 취출은 코퍼스에 7건(20~30g 차) 있지만, 다른 6건은 청구·상태·note가 그대로다.

정답을 아는 20세션(상품 36개) 기준 결과다.

| 기준 | 세션 정답 일치 | 맞게 청구 | 과청구 | 미청구 |
|---|---:|---:|---:|---:|
| `55e2deb` (이 변경 전, 기기와 같음) | 10 | 24 | 10 | 12 |
| 지금 | **11** | **25** | **9** | **11** |

```text
.venv/bin/python -m pytest -q
806 passed, 25 skipped (831 collected)
```

fixture에 이 세션을 추가했고, 기존 9세션 항목은 그대로다. 새 테스트는 두 건이다.
- 이 세션 재생: 6 청구, 3층 분해 note.
- 2층 순변화가 11과 35g 어긋나면(근접 밴드 밖) 이력에 넣지 않음.

폭을 gate_n으로 되돌리면 세션 재생 테스트 2건이 실패한다.

## 5. 남은 것

- **모델:** 2층 10을 11로 봤다(10·11 혼동). 이번에는 반납도 11로 봐서 상쇄됐지만, 10을 꺼내 가져가면 11로 청구된다. 같은 무게라 로직으로 가를 수 없다.
- **표시:** 2층 트리거 판정이 PARTIAL로 남아 존 상태가 partial이다. 청구 결과는 맞다.

## 6. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/freezer_movements.py](crk_model/ledger/freezer_movements.py) | `_floor_weight_verified` 폭 2·gate_n |
| `tests/test_freezer_sessions_20261126.py`, fixture | 2건 추가, 세션 추가 |
| `docs/03-judgment-and-settlement.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경은 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-carried-out-20261126"></a>

# 2026-11-26 다음 층으로 들려 나간 상품: ses-2·8·9·10·11

상품 번호는 1~12로 쓴다. 이번 YAML 5개는 기기가 구 번호(92~103)로 기록해 fixture에서 class_id만 −91 변환했다.
기준 코드는 앞 절까지 커밋된 `cbb1270`이다.

## 1. 결과 요약

| 세션 | 동작 (사용자 설명) | 기기 청구 | 이 변경 전 | 지금 |
|---|---|---|---|---|
| ses-8-1795685730 | 12·8·7 취출 | 12+7 | 12+7 | **12+8+7** (정답) |
| ses-9-1795685842 | 2·1 취출 | 3+1 | 3+1 | **2+1** (정답) |
| ses-10-1795685937 | 8·4·9 취출 | 4×2+9 | 4×2+9 | **8+4+9** (정답) |
| ses-2-1795684642 | 11·1 취출 | 11×2 | 11×2 | 11×2 (2층 review) — 고치지 않음 |
| ses-11-1795686352 | 1 취출 | 7 | 7 | 7 (2·5층 review) — 고치지 않음 |

## 2. 공통 원인: 꺼낸 상품을 손에 든 채 다음 층을 열었다

세 세션 모두 같은 모양이다.
- 꺼낸 층 영상: 그 상품이 첫 프레임에는 손에 없고(head_votes 0), 취출 방향 후보로 보였다.
- 다음에 연 층 영상: 그 상품이 첫 프레임부터 손에 있었다(head_votes ≥ 5, 기존 carried-in 지문 문턱).

이 흔적은 "그 상품을 앞 층에서 꺼내 들고 갔다"는 비전 근거다. 그런데 정산은 이 흔적을 반대로 쓰거나 쓰지 않았다.

| 세션 | 꺼낸 층 | 들려 나간 상품 (꺼낸 층 → 다음 층) | 문제 |
|---|---|---|---|
| ses-8 | 1층 −681g | 8: 20표·취출 방향 5표·head 0 → 5층 head 5 | 두 층 영상에 보였는데 8을 COMPLETE로 청구한 트리거가 없어 **유령**으로 판정 → 12+8(700g) 조합이 막혀 12만 청구 |
| ses-9 | 1층 −732.5g | 2: 243표·취출 방향 47표·head 0 → 2층 head 22 | 3(720g, 12.5g 차)이 2(750g, 17.5g 차)보다 무게가 가까워 3으로 청구. 3은 2층에 보이지 않음 |
| ses-10 | 1층 −480g | 8: 48표·취출 방향 11표·head 0 → 4층 head 6, 5층 head 8 | 4(475g)·8(500g) 표 48 동률, 무게로 4. 4는 4층에서 head 0(4층에서 따로 꺼낸 4) |

ses-8의 유령 판정은 무게가 안 찍혀서가 아니다. 로드셀은 1층 −681.2g을 정상 기록했다.
유령 규칙(07-23 ghost ledger)의 조건은 세 가지다.
- 3표 이상 받은 층이 2곳 이상이다.
- 서로 다른 영상(에피소드)이 2개 이상이다.
- 세션 어디서도 COMPLETE(무게가 청구 상품과 개수 게이트 안에서 맞음)로 청구된 적이 없다.

8은 셋 다 해당했다. 1층 판정은 12 PARTIAL(200g으로 −681g 설명 못 함)이었고, 5층 판정은 7 COMPLETE였다.
그런데 1층 영상은 8을 꺼내는 장면을 잡았다(첫 프레임엔 없음, 꺼내는 방향 5표 — 12의 27표보다는 약함).
유령 규칙은 꺼내는 방향 표와 첫 프레임에 손에 있었는지를 보지 않아 이 근거를 버렸다.
또 1층 −681g은 두 개(12+8)라 8 하나짜리 트리거 판정은 COMPLETE가 될 수 없었다.
8을 확인할 길은 마감 정산 조합뿐이었는데, 유령 규칙이 바로 그 조합에서 8을 뺐다.

ses-9·10은 무게대가 같은 쌍(720/750g, 475/500g)이라 무게로는 가를 수 없다.
무게 스냅은 무게가 조금 더 가까운 쪽을 골랐을 뿐이다.

## 3. 변경 (`ledger/freezer_carried_out.py` 신규, `ledger/settler.py`)

들려 나간 상품의 조건 (이벤트 E, 상품 C):
- E는 정상 냉동 취출 이벤트다.
- C는 E 비전 후보(3표 이상)이고 E 첫 프레임에는 손에 없었다(head_votes < 5).
- C는 E의 취출 방향 후보(3표 이상)다.
- E 뒤 C가 처음 보인 다른 층 이벤트에서 C가 첫 프레임부터 손에 있었다(head_votes ≥ 5).

문턱은 기존 값(표 3 = 콤보 자격 표, head 5 = `CARRIED_IN_MIN_HEAD`)을 그대로 쓴다. 새 env는 없다.

**① 꺼낸 층에서는 유령이 아니다** (`ghost_exempt_classes`, ses-8)
- C가 E 층 밖에서 보인 곳(3표 이상)이 전부 E 뒤의 손에 든 모습이면, E 층의 CLOSE 재solve(콤보·한 종 교체)에서 C를 유령으로 빼지 않는다.
- 다른 층에서 손 없이(head < 5) 보인 적이 있으면 예외를 두지 않는다.
- 다른 층에서는 지금처럼 유령이다.
- note: `zone1:freezer_carried_out_not_ghost:class8`

**② 같은 무게대 1개 청구의 정체성 교체** (`adopt_carried_out_identity`, ses-9·10)

모든 조건이 맞을 때만 바꾼다.
- E가 D 1개로 청구됐다(COMPLETE 또는 PARTIAL).
- 들려 나간 상품이 D가 아닌 C 하나뿐이다.
- D는 다음 층에 들려 간 흔적이 없다(E 뒤 D가 처음 보인 다른 층에서 head < 5, 또는 안 보임).
- C는 세션 어디에도 청구되지 않았다(같은 상품을 겹쳐 세지 않는다).
- E에서 C의 표가 D 이상이다.
- 무게 거부권: 꺼낸 무게가 C의 근접 밴드(2 × count gate, 1개면 30g) 안이다.

결과는 C 1개 PARTIAL이다(judgment reason `freezer_carried_out_identity`, 존 상태 partial).
- 반납 매칭이 바뀐 정체성을 보도록 반납 정산(`_pass_returns`) 전에 바꾼다.
- 바꾼 층은 CLOSE 재solve가 무게 스냅으로 되돌리지 않게 보존한다(`freezer_identity_ledger_preserved`).
  보존하지 않으면 ses-9는 2(17.5g 차)가 gate 15g 밖이라 한 종 교체가 다시 3으로 바꾼다(확인함, `freezer_close_resolve_swap`).

```text
zone1:freezer_carried_out_identity:billed=class3:adopted=class2:trigger_ts=1795685843.414
zone1:freezer_carried_out_identity:billed=class4:adopted=class8:trigger_ts=1795685938.181
```

무게가 정체성을 정하지 않는다는 원칙은 그대로다. 정체성은 영상의 손에 든 흔적이 정하고, 무게는 근접 밴드 밖이면 막는 거부권만 쓴다.
손 ID·박스 수를 개수로 세지 않는다 — 바꾸는 것은 이미 1개로 청구된 상품의 정체성뿐이다.

## 4. 고치지 않은 두 세션

**ses-2-1795684642 (11·1 취출 → 11×2)**
- 2층 −1065g(ch0 −522.5g, ch1 −542.5g). 1(525g)·11(530g)은 같은 무게대다.
- 영상은 11 147표·1 63표를 봤지만 **취출 방향 후보는 11(46표)뿐**이고, 1은 반납 방향 5표다. 다음 층(4층)에서도 1은 head 1로 손에 든 흔적이 없다.
- 11×2 → 11+1 교체는 11-19 ses-3-1795062865(청양×2 → 청양+오리지널 오교체, 상대 후보 표 비율 40%)와 같은 모양이라 동일 무게 콤보 거부(⑥)가 막는다. 이번 세션 상대 후보 비율도 43%로 가를 근거가 없다.
- 채널별 무게(522.5g이 1에 2.5g 더 가깝다)로 가르면 무게로 정체성을 정하는 것이라 하지 않았다.
- 2층은 `review`로 드러나 있다.

**ses-11-1795686352 (1 취출 → 7)**
- 2층 −515g을 영상이 11(36표)·7(25표)로 봤다. 1은 투표 share에서 탈락해 후보에 없다(모델).
- 5층 움직임(+125 +40 −590 −25 +365 +150, 순변화 +55.6g)이 "7 취출 −459.4g + 11 반납 +515g"으로 분해됐다. 이어 다시 연 2층 영상에는 7(head 7)·11(head 13)이 손에 있었다.
- 1의 비전 근거가 없어 어떤 규칙으로도 1을 청구할 수 없다. 5층 분해를 막아도 2층 11 청구(오정체성)로 바뀔 뿐이다.
- 2·5층은 `review`로 드러나 있다.

## 5. 검증

저장 YAML 43세션을 재정산했다(영상 재추론 아님). **바뀐 세션은 ses-8·9·10 세 개뿐**이고 셋 다 정답으로 바뀌었다.

정답을 아는 25세션(상품 47개) 기준 결과다.

| 기준 | 세션 정답 일치 | 맞게 청구 | 과청구 | 미청구 |
|---|---:|---:|---:|---:|
| `cbb1270` (이 변경 전) | 11 | 31 | 12 | 16 |
| 지금 | **14** | **34** | **10** | **13** |

```text
.venv/bin/python -m pytest -q
817 passed, 25 skipped (842 collected)
```

fixture에 5세션을 추가했고(ses-2·11은 known_gap에 원인 기록), 기존 10세션 항목은 그대로다. 새 테스트 항목은 11건이다(fixture 재생 5건 포함).
- ses-8 재생: 12+8+7, 유령 예외 note. 5층에서 8이 손 없이 보였으면(head 0) 유령 유지 → 12+7.
- ses-9·10 재생: 정답 청구, 교체 note, 1층 partial.
- 조건을 하나씩 빼면 교체하지 않음: 다음 층 head 0 / 이 층 head 5 / C 표 < D 표 / D도 다음 층에 손에 든 채 / 무게 근접 밴드 밖(−715g) / C가 다른 층에 이미 청구.

## 6. 남은 것

- **모델:** 1·11(오리로스·오리지널, 525/530g) 혼동이 두 세션(ses-2·11)에 나왔다. 무게로 가를 수 없어 영상 인식이 나아져야 한다.
- **실기 확인:** head_votes는 카메라 첫 프레임 구간의 표다. 다음 층 카메라가 앞 층 선반을 같이 비추는 배치라면 손이 아니라 선반 재고가 head 표를 만들 수 있다. 그 경우에도 C가 앞 층 취출 방향 후보여야 하고, 청구 상품 D는 다음 층에 들려 간 흔적이 없어야 교체된다.

## 7. 변경 파일

| 파일 | 변경 |
|---|---|
| [ledger/freezer_carried_out.py](crk_model/ledger/freezer_carried_out.py) | 신규: 들려 나간 상품 지문, 유령 예외, 정체성 교체 |
| [ledger/settler.py](crk_model/ledger/settler.py) | 반납 정산 전 교체 호출·교체 층 보존, CLOSE 재solve 유령 예외 |
| `tests/test_freezer_sessions_20261126.py`, fixture | 11건 추가, 5세션 추가 |
| `docs/03-judgment-and-settlement.md`, `tests/README.md` | 규칙·테스트 수 |

이 절의 변경은 작업 트리에만 있고 커밋·push하지 않았다.

<a id="freezer-review-20261127"></a>

# 2026-11-27 냉동 8세션 검토: ses-33·36·37·41·42·45·51·60

**2026-11-30: ①′·②·③을 코드에 반영했다.** 아래 1~7절은 11-27 당시 검토·시제품 측정 기록이며,
현재 코드 반영 내용과 재생 결과는 **8절**, 변경 사항을 사례로 풀어 쓴 설명은 **9절**에 있다.
bbox 취출 근거 평가·등록무게 확인·다종 층 재계산은 후속 검토 항목이다.
수정 전 기준 코드는 `75fda69`다. 당시 검증은 저장 YAML을 CLOSE 단계에서 재정산한 것이며 영상을 다시 추론하지 않았다
(트리거 판정은 저장값을 쓰고, 기존 재생 도구의 두 트레이 걸침·손에 든 후보 재판정 근사만 적용했다).

상품 번호는 1~12로 쓴다. 이번 YAML은 기기가 구 번호(92~103)로 기록했다. 기기 note를 인용할 때만 구 번호를 괄호로 붙인다.

## 1. 결과 요약

| 세션 | 실제 (사용자 설명) | 기기 청구 | 원인 분류 | 시제품 적용 후 |
|---|---|---|---|---|
| ses-60-1795746514 | 8 | 4 | 정산 순변화에 잡음 채널이 섞임 | **8** (정답) |
| ses-51-1795745697 | 1·6 취출 후 1을 같은 층 반납 | 6+1 | 반납 방향 후보와 취출 이력의 무게 불일치 | **6** (정답) |
| ses-33-1795743188 | 9 | 12×5 | 영상 근거 없는 작은 단위 ×n 청구 | 미청구 + review (설명 안 된 870g) |
| ses-41-1795744489 | 1·10·4 | 1+12×4+4 | 영상 근거 없는 작은 단위 ×n 청구, 10은 영상에 0표 | 1+4 + review (530g) |
| ses-36-1795743822 | 11×2·6×2 | 6×3+2 | 2 띠 오검출 + 두 채널에 걸친 다종 취출 | 변화 없음 |
| ses-37-1795744010 | 9·7 | 11×2+7 | 2 띠 오검출 + 9의 무게가 등록값보다 180g 무거움 | 변화 없음 |
| ses-42-1795744707 | 2·1·6 | 2+1 (3층 review 370g) | 6 인식 부족(취출 방향 3표), 5·6 혼동 | 변화 없음 |
| ses-45-1795745037 | 12·8·11×2 | 12+11 (3층 review 1052g) | 8 인식 부족(4표), 조합 무게 차가 게이트 밖 | 변화 없음 |

CLOSE 보완으로 결과를 바꿀 수 있는 것은 4세션(ses-60·51·33·41)이다. 나머지 4세션은 비전 오검출·인식 부족과
무게 불일치가 남는다. ses-36·37의 잘못된 품목/수량 청구는 그대로이고, ses-42·45의 누락은 미청구 + review로 남는다.

## 2. 세션별 원인

**ses-60 (8 → 4)**
- 1층 트리거 −490.6g: ch0 +9.4g(작은 채널이라 제외), ch1 −500g → 8 COMPLETE(conf 1.0). 비전은 4 21표, 8 6표였다.
- 76초 뒤 +21.7g 트리거(`below_min_weight_change`, ch0 +20g·ch1 −5g)가 따로 기록됐다.
- CLOSE 재solve는 층 순변화를 모든 트리거 delta 합으로 잡는다. −490.6 + 21.7 = −468.9g이 되어 8 스냅이 31.1g 차로 게이트(15g)를 넘었다.
- 마지막 구제인 다른 한 종 교체가 4(475g, 6.1g 차)로 바꿨다. 상품 채널로 무게가 맞았던 판정을 잡음 채널 차이로 뒤집은 것이다.

**ses-51 (6+1 → 정답 6)**
- 2층 −515g → 1 COMPLETE, 4층 −370g → 6 PARTIAL, 2층 +520g 반납 순서다. 2층 ch0은 −515g에서 +5g로 원래 수준으로 돌아왔다.
- 반납 트리거에서 bbox 이동 구간을 반납 방향으로 분류해 만든 후보는 6 7표·12 4표였다.
  이는 전체 영상 득표(12 41표·6 28표·1 12표)와 별개다. 사용자 설명상 6도 취출한 상태지만,
  해당 bbox가 실제 6인지 또는 다른 상품이 6으로 분류됐는지는 영상 확인 전에는 단정하지 않는다.
  1은 전체 영상 후보 12표(head 2)였지만 반납 방향 후보로 채택되지 않았다.
- 6(370g)은 무게로 반박돼 `weight_mismatch`가 됐다. 그런데 같은 층 반납 보완(11-25)은 `missing_identity`·`ambiguous_identity`일 때만 열린다.
- 반납이 미해결로 남아 모든 냉동 층이 보존(`freezer_identity_ledger_preserved`)됐고 1이 그대로 청구됐다.

**ses-33 (9 → 12×5)**
- 5층 +160g(ch1 0→160g): 반납 후보 9 4표·12 3표라 `ambiguous_identity`로 미해결이다. 트레이를 누른 흔적으로 보인다.
- 이어진 −1030g 트리거(ch1 160→−870g)
  - 비전: 9 47표(head 0), 12 27표(head 12, 첫 프레임부터 보임), 5 10표, 1 5표
  - 취출 방향 후보: **9 8표뿐**
  - 9(915g)는 115g 차로 반증됐고, 단일 적합 단계에서 12×5(1000g, 30g 차 ≤ 5개 게이트 35g)가 COMPLETE로 청구됐다(`vision_top_not_billed:class100`).
- 반납 미해결로 층이 보존돼 CLOSE가 손대지 않았다.
- 순변화 −870g은 9 등록무게 915g과 45g 차라 9도 무게 거부권에 걸린다(아래 5절 데이터 항목).

**ses-41 (10 → 12×4)**
- 2층 1번 트리거 −255g: ch0 −515g → 1(정답), ch1 +260g은 반납 미해결(`ambiguous_identity`)이다.
- 2층 2번 트리거 −800g(ch1 +260→−540g)
  - 비전: 2 148표, 4 94표, 1 74표, 12 11표
  - 취출 방향 후보: 4 46표, 1 15표
  - 손에 든 후보를 뺀 재판정(`carried_retry`)에서 2(750g)가 50g 차로 반증되고, 약한 12(11표)×4 = 800g이 COMPLETE가 됐다.
- ch1 순변화 −540g은 10(530g)과 맞지만 **10은 영상에 한 번도 잡히지 않았다(0표).** 어떤 규칙으로도 10을 청구할 근거가 없다.

**ses-36 (11×2·6×2 → 6×3+2)**
- 3층 −1800g(ch0 −705g, ch1 −1095g). 층 합계는 11×2 + 6×2 = 1800g과 정확히 같다.
- 상품이 두 채널에 걸쳐 채널별로는 맞지 않았다.
  - ch1: 6×3(1110g, 15g 차) COMPLETE
  - ch0: 2 identity partial(750g, 45g 차)
- 비전: 2 130표, 6 81표, 11 46표, 5 32표, 1 30표. 취출 방향: 6 21표, 5 14표, 11 8표.
- **2의 130표 중 123개가 아래 3절의 띠 오검출이다.** CLOSE는 다종 층이라 재계산하지 않는다(`freezer_close_multi_kind:keep_incremental`).

**ses-37 (9 → 11×2)**
- 5층 −1555g: ch0 −460g → 7(정답), ch1 −1095g → 11×2 유일 적합 PARTIAL(1060g, 35g 차).
- 비전: 2 77표(**전부 띠 오검출**), 9 52표, 7 41표, 12 21표, 11 12표. 취출 방향: 11 8표.
- ch1 −1095g은 9(915g)보다 180g 무거워 9는 무게 거부권에 걸린다.

**ses-42 (6 누락)**
- 1층 −727.5g → 2 near_gate PARTIAL(정답), 2층 −520g → 1(정답).
- 3층 −370g → 2 identity partial이 이미 청구된 2라 걷혀 미청구 370g review가 됐다.
- 6은 취출 방향 3표뿐이고 비전 후보에도 없다. 무게가 같은 5(373g)는 13표로 share에서 탈락했다. 무게로 5·6을 가를 수 없어 지금의 미청구 + review가 맞는 동작이다.
- 3층 2의 131표 중 102개가 띠 오검출이다. 띠가 share 기준을 끌어올려 약한 진짜 후보를 떨어뜨린다.

**ses-45 (8·11 누락)**
- 1층 ch1 −730g → 12+11 조합(정답).
- 3층 −1052g(ch0 −70g, ch1 −980g) → 12×5 partial이 교차존 정리로 제거되어 미청구 1052g review가 됐다.
- 8+11 = 1030g은 22g 차로 2개 게이트(20g) 밖이고, 8은 4표뿐이다. 미청구 + review가 맞는 동작이다.

## 3. 가장 큰 원인: 2(매운오리) 띠 모양 오검출

이 절의 오검출 분류는 사용자 정답과 저장 자료를 사후 대조한 분석이다. 운영 중 bbox의
모양만 보고 상품 분류의 정오를 확정할 수 있다는 뜻은 아니다. bbox로 평가할 수 있는 것은
얼마나 관측됐는지, 위치와 이동이 취출 근거를 어느 정도 뒷받침하는지다.

저장 YAML의 `trace.frame_detections`(프레임별 bbox)로 확인했다.

- 저장 세션 전체에서 2(구 93) 검출 1729개 중 **864개가 높이 25px 미만의 가는 띠**다. 다른 상품은 훨씬 적다(4 176/2522개, 6 90/1432개, 12 47/1620개, 1 7/1221개).
- 띠는 두 카메라 모두 같은 자리(y≈190)에 있다.
  - 위 카메라: 중심 ≈ (205, 190), 약 79×16px (526개)
  - 옆 카메라: 중심 ≈ (69, 191), 약 72×15px (317개)
  - 같은 자리 띠가 가끔 4·12·3·1·5·9로도 분류된다(옆 카메라 4 140개, 위 카메라 12 32개 등).
- 실제로 2를 꺼낸 세션은 정상 크기 박스가 대부분이다.

| 트리거 | 띠 | 정상 크기 | 실제 |
|---|---:|---:|---|
| ses-9-1795685842 1층 | 9 | 234 | 2 취출 |
| ses-5-1795593345 4층 | 0 | 99 | 2 취출 |
| ses-42 1층 | 61 | 29 | 2 취출 |
| ses-36 3층 | 123 | 7 | 2 없음 |
| ses-37 5층 | 77 | 0 | 2 없음 |
| ses-41 2층 2번 | 145 | 3 | 2 없음 |

- 띠가 움직임 증거를 통과하는 이유: 움직임 판정이 트랙의 **누적 이동거리**(best_path)를 문턱 12px과 비교한다.
  정지한 박스도 폭이 흔들리면 거리가 쌓인다(ses-36 위 카메라 2 트랙: 201회 관측, best_path 421.9px).
- 영향: ses-36·37·41·42에서 득표 1위를 차지하고, 진짜 후보를 share 하한에서 떨어뜨렸다. ses-36에서는 직접 청구(2 identity partial)됐다.
  예전 세션(ses-1-1794471430, ses-1-1795061395, ses-2-1795055845, ses-10-1795685937, ses-7-1795671117, ses-9-1795685842)에도 띠가 있다.

## 4. 수정 방향 (우선순위 순)

**1. [비전] bbox의 취출 근거 평가 — 미반영, 11-30 사용자 설명 반영**
- 당시 제안한 "띠 오검출 필터"는 채택하지 않는다. 가늘거나 특정 위치에 있다는 이유로
  상품 분류가 틀렸다고 판정해 검출을 삭제할 수는 없다. 화면 끝에서 잘린 정상 상품도 있다.
- 검토 범위는 bbox가 얼마나 관측되고, 위치·이동이 취출을 얼마나 뒷받침하는지 평가하는 것이다.
  bbox 관측의 충분성과 모델이 붙인 상품명의 정확성은 별개의 정보다.
- 누적 이동거리는 작은 흔들림도 더해진다. 순이동이나 중심 범위와 함께 평가하는 안은
  실제 취출을 놓치지 않는지 먼저 측정해야 한다. 이번에는 bbox 필터·이동 문턱을 바꾸지 않았다.
- 변경 효과는 저장 프레임 검출부터 투표·판정을 다시 돌려 측정해야 한다. 재현 도구와 정답이
  확인된 사례가 필요하며, 모델 재학습용 오답도 실제 영상·정답 대조로 확인한 자료만 쓴다.

**2. [정산] ③ 영상 근거 없는 ×n 청구 차단 (ses-33·41) — 시제품 측정함**
- 냉동 취출 판정의 상품 C×n(n ≥ 2)을 청구하지 않는 조건은 셋이다(모두 만족할 때).
  - 그 이벤트에 취출 방향 근거(3표 이상 후보)가 있다.
  - C는 취출 방향 후보가 아니다.
  - C는 비전 득표 1위도 아니다.
- 청구하지 않은 무게는 기존 `freezer_unbilled_weight_drop`으로 review에 드러난다.
- 근거: 저장 세션의 12×n 청구 5건(ses-33, ses-41, ses-45, ses-7-1795593955, ses-7-1795671117)은 모두 오답이었다.
- 취출 방향 근거가 없는 이벤트(예전 기록, 합성 테스트)에는 적용하지 않는다. 그래야 예전 실기 사례 테스트(옷 프린트 유령이 1위인데 23×4가 맞았던 13차 ses-20 등)가 그대로 통과한다.

**3. [정산] ② 무게로 반박된 반납의 같은 층 보완 (ses-51) — 시제품 측정함**
- 반납 사유가 `weight_mismatch`이면 다음 조건으로 같은 층 반납을 확인한다.
  - 반납 방향 후보로 나온 상품은 이미 무게로 반박됐으므로 제외한다.
  - 같은 층에서 꺼낸 상품 중 무게(반납 허용오차 25g)가 맞는 상품이 하나뿐이다.
  - 그 상품이 이번 영상에 3표 이상 보였다.
- 조건이 맞으면 그 상품으로 차감하고 층은 review로 둔다(note `freezer_return_same_floor_weight:vision=weight_mismatch`).
- 다른 층 반납과 "반납 방향 후보 자신이 무게로 반박된 경우"에는 적용하지 않는다. 반납 측정 원칙(맞는 측정값을 나중에 고르지 않는다) 테스트가 그대로 통과한다.

**4. [정산] ①′ 채널로 확인된 COMPLETE 보호 (ses-60) — 시제품 측정함**
- CLOSE 재solve에서 단일 종 스냅이 게이트를 넘어도, 다음을 모두 만족하면 콤보·다른 한 종 교체를 하지 않고 트리거 판정을 유지한다.
  - 그 층 청구가 이 판정 하나뿐이다.
  - 판정이 COMPLETE(refit·near_gate 아님)다.
  - 상품 크기 채널(50g 이상) 무게가 청구와 게이트 안에서 맞는다.
  - 나머지 트리거가 전부 `below_min_weight_change`다.
  - 층간 반납 보정이 없다.
- 기존 note `freezer_close_gate_failed:...:keep_incremental`을 그대로 남기고, 확인 note를 하나 더 붙인다.

**5. [데이터] 9(삼계탕) 등록무게 915g 확인**
- 실측 취출: ses-2-1795055845 −885g, ses-10-1795685937 −890g, ses-3-1794808045 −890g(반납 상품 채널 +905.8g), ses-33 순변화 −870g.
- 등록값이 실측보다 25~45g 무겁다. ses-33은 이 차이 때문에 9가 무게 거부권에 걸렸다.
- ses-37 ch1 −1095g은 예외다. 9+12(1115g, 20g 차)와 맞으므로 12도 함께 꺼냈는지, 트레이를 눌렀는지 영상 확인이 필요하다.

**6. [bbox 취출 근거 검증 후] 다종 층 재계산 (ses-36)**
- 층 합계가 취출 방향 후보 조합으로 정확히 설명되면 채널별 판정 대신 층 단위로 다시 푼다.
- **현재 득표만으로 바로 적용할 수 없다.** 지금은 2+11×2(1810g, 득표 합 176)가
  11×2+6×2(1800g, 득표 합 127)를 이길 수 있다. bbox 취출 근거 평가의 효과부터 검증해야 한다.
- 5·6(373/370g) 혼동은 무게로 가를 수 없다. bbox 근거를 보완해도 상품 분류가 맞는다는
  보장은 없으므로, 다종 층 재계산으로 정답이 되는지는 별도 실기 확인이 필요하다.

## 5. 검토했다가 버린 안

| 안 | 결과 | 버린 이유 |
|---|---|---|
| ① CLOSE 순변화에서 `below_min_weight_change` 트리거 빼기 | ses-60과 ses-2-1795062111 5층(7)이 맞게 바뀜 | ses-10-1795685937 5층 9가 6+8로 깨짐. 잡음 −5g을 빼자 6+8(870g)이 2개 게이트 20g 안에 들어왔다. 정답이던 세션을 깨므로 채택하지 않았다 |
| ② 초안: 세션 무게 반납 보완에 `weight_mismatch` 추가 | ses-51 해결 | 반납 측정 원칙 테스트 2건 충돌(같은 상품의 측정값을 맞는 쪽으로 고르게 됨) |
| ③ 초안: 취출 방향 1위·득표 1위가 아닌 ×n 전부 차단 | 과청구 감소 폭은 비슷 | 테스트 18건 충돌. 비전 후보·취출 방향 근거가 없는 합성 이벤트 13건과 예전 실기 사례 재구성 5건이다 |
| 누름(+Xg) 뒤 취출을 채널 순변화로 합치기 (ses-33 +160g, ses-41 +260g) | ses-41 ch1이 −540g이 됨 | 10은 0표라 1(523g)×2로 바뀔 위험. ③만으로 review가 드러나므로 넣지 않음 |

## 6. 11-27 당시 측정 기록 (시제품 ①′·②·③ 함께)

정답을 아는 47세션(상품 91개)으로 쟀다. 정답은 이 문서의 기존 표(11-12·11-19·11-25·11-26)와 이번 사용자 설명에서 모았다.

| 기준 | 세션 정답 일치 | 맞게 청구 | 과청구 | 미청구 |
|---|---:|---:|---:|---:|
| `75fda69` (현재) | 22 | 62 | 33 | 29 |
| 시제품 ①′·②·③ | **24** | **63** | **20** | **28** |

- 저장 YAML 51세션 중 **바뀐 세션은 5개**다.
  - ses-60: 4 → 8 (정답)
  - ses-51: 6+1 → 6 (정답)
  - ses-33: 12×5 → 미청구 + review(870g)
  - ses-41: 1+12×4+4 → 1+4 + review(530g)
  - ses-3-1795670834 1층: 틀린 5×2 제거. 이 층은 −725g 취출 뒤 +730g 같은 층 반납이라 상쇄되어 0개가 맞다
- 하나씩 켰을 때도 바뀌는 세션은 각자 대상 세션뿐이었다(①′: ses-60, ②: ses-51, ③: ses-33·41·ses-3-1795670834).
- 시제품을 켠 사본에서 기존 테스트가 모두 통과했다: 817 passed, 25 skipped.

```text
zone1:freezer_close_channel_verified:keep=P17937492280276406=1        (ses-60, ①′)
zone2:freezer_return_same_floor_weight:vision=weight_mismatch        (ses-51, ②)
zone5:proto_multi_count_unsupported:class103x5:trigger_ts=1795743198.892  (ses-33, ③, 구 번호)
zone2:proto_multi_count_unsupported:class103x4:trigger_ts=1795744498.580  (ses-41, ③, 구 번호)
```

note 이름은 시제품 것이다. 적용할 때 정식 이름으로 바꾼다.

## 7. 남는 한계 (로직으로 고칠 수 없음)

- **ses-41:** 10(청양)이 영상에 0표다. 청구 근거가 없고, review(530g)로 드러나는 것이 최선이다.
- **ses-42:** 6이 취출 방향 3표뿐이고, 무게가 같은 5가 더 많이 보였다. 5·6 혼동은 11-19부터 반복된 모델 문제다.
- **ses-45:** 8이 4표뿐이고 조합 무게 차(22g)도 게이트 밖이다.
- **ses-37:** 9가 비전 2위(52표)인데 무게가 180g 맞지 않는다. 영상 확인 결과에 따라 데이터 문제인지 판정 문제인지 갈린다.

## 8. 2026-11-30 코드 반영과 검증 결과

①′·②·③을 반영했다. env는 추가하지 않고 기존 문턱(방향 3표, 상품 채널 50g,
count gate와 개수 slack, 반납 허용오차 25g)을 쓴다.

- `ledger/freezer_close_checks.py`: `suppress_unsupported_multi_counts`로 근거 없는 ×n을
  반납 매칭 전에 뺀다. 취출 방향 근거가 없거나 청구 SKU가 취출 방향/최다 득표이면 유지한다.
  일부 품목만 뺀 경우도 마지막 CLOSE 재solve가 무게 조합으로 그 ×n을 다시 만들지 못하게
  해당 층을 보존한다. 앞선 반납 매칭·순변화 차감은 그대로 적용한다.
  `channel_verified_complete`는 안정된 상품 채널로 확인된 유일한 COMPLETE를 후속 저무게
  스킵 때문에 콤보·다른 한 종으로 바꾸지 않게 한다. refit·near_gate·층간 반납 보정은 제외한다.
- `ledger/freezer_returns.py`·`ledger/settler.py`: `weight_mismatch`도 같은 층 보완을 허용한다.
  반납 후보 SKU 자체는 제외하고, 같은 층 잔여 취출 중 무게가 맞는 다른 SKU가 하나뿐이며
  이번 영상에 3표 이상 보였을 때만 차감한다. 해당 층은 review다.
- 정식 note는 `freezer_multi_count_unsupported`, `freezer_return_same_floor_weight:vision=weight_mismatch`,
  `freezer_close_channel_verified`다. 기존 게이트 실패 note와 보고용 원본 delta·트리거 수는 보존한다.

### 이번 8세션 재생

| 세션 | 수정 전 | 수정 후 | 남는 문제 |
|---|---|---|---|
| ses-60 | 4 | **8** | 청구는 정답. 후보 동률로 review는 유지 |
| ses-51 | 1+6 | **6** | 청구는 정답. 반납 층 review·6 취출 층 partial |
| ses-33 | 12×5 | **미청구, 5층 review 870g** | 9 등록무게와 45g 차이 |
| ses-41 | 1+12×4+4 | **1+4, 2층 review 532g** | 10 미검출. 잔차는 순변화 1055g − 청구 1 등록무게 523g = 532g |
| ses-36 | 6×3+2 | 동일 | 띠 오검출·다종 트레이 걸침 |
| ses-37 | 11×2+7 | 동일 | 9 채널 1095g과 등록 915g 불일치 |
| ses-42 | 2+1 | 동일 | 6 누락, 3층 review 370g |
| ses-45 | 12+11 | 동일 | 8·11 누락, 3층 review 1052g |

첨부 8세션은 `tests/fixtures/freezer_sessions_20261127.json`에 저장 판정·비전 후보·채널
증거를 담았다. 상품 번호는 1~12로 변환하고 product_id·측정값은 보존했다. 트리거 판정의
근사 갱신은 하지 않았으며, fixture의 `ground_truth`와 `expected`·`known_gap`을 구분했다.

추가로 로컬 저장 YAML **51세션**을 수정 전 `75fda69`와 현재 코드에서 같은 조건으로
재생했다. 청구가 바뀐 것은 위 **4세션뿐**이며 나머지 47세션은 청구·층 상태가 같았다.
6절의 시제품 측정은 트리거 재판정 근사를 포함한 과거 결과다. 이번 저장 판정 그대로의
재생에서는 ses-3-1795670834가 추가로 바뀌지 않았다. 시제품에서 보고한 5×2 취출 후
같은 층 반납 형태는 별도 조건 테스트로 보호하며, 이 세션 전체의 정답은 확정하지 않는다.

### 자동 검증과 남는 작업

- `tests/test_freezer_sessions_20261127.py`: **47건 추가**. 8세션 재생, 원본 불변,
  가드 조건, 25g 반납 경계, 개수 게이트, 같은 SKU 측정값 재선택 금지를 검증했다.
- 전체 테스트: **864 passed, 25 skipped (889 collected)**. 변경한 Python 파일의 Ruff 검사 통과.
  전체 Ruff는 기존 오류 2건(`gateway/state_machine.py` E501, `tests/test_cross_zone.py` F841)이 남는다.
- `docs/03-judgment-and-settlement.md`·`tests/README.md`를 갱신했다.
- 검증 범위는 저장 판정의 CLOSE 재정산이다. 영상 재추론·실기 장비 확인은 아직 하지 않았다.
  bbox 취출 근거 평가를 바꾸려면 프레임 재투표 도구로 효과를 먼저 측정한다. 삼계탕 등록무게와
  ses-37의 1095g 실측 확인, 모델 개선, 다종 층 재계산은 후속으로 남긴다.

<a id="freezer-changes-explained-20261130"></a>

## 9. 수정 사항을 쉽게 설명하면

이번에 바꾼 것은 냉동 장비에서 문을 닫은 뒤 청구를 확정하는 정산 규칙 세 가지다.
YOLO가 붙이는 상품명, bbox 필터, bbox 이동량 계산은 이번에 바꾸지 않았다.
기존 영상 후보·취출 방향 기록과 무게 기록을 함께 보고, 청구를 유지하거나 차감할 조건을 보완했다.

bbox가 잡히고 움직였다는 정보는 "취출 근거가 어느 정도 있는가"를 판단하는 자료다.
그 박스가 삼계탕인지 닭발인지 맞게 분류됐는지는 그 정보만으로 확정할 수 없다.
또한 아래의 "3표"는 영상 검출의 표 수이며, 상품을 세 개 꺼냈다는 뜻이 아니다.

### 9-1. 무게에 맞춰 작은 상품을 여러 개 청구하던 경우를 제한

ses-33에서는 실제로 삼계탕을 꺼냈다. 영상에는 삼계탕과 닭발 등이 후보로 있었고,
취출 방향에는 삼계탕이 8표 보였다. 하지만 취출 트리거의 감소량은 1030g이라
삼계탕 등록무게 915g과 맞지 않았다. 이전 코드는 닭발 200g × 5개 = 1000g이
5개 허용오차 안에 든다는 이유로 닭발 5개를 청구했다.

이제 다음 조건이 모두 맞으면 그 상품의 다개 청구를 뺀다.

1. 해당 취출 이벤트에 3표 이상인 취출 방향 후보가 있다.
2. 청구하려는 상품은 취출 방향에서 3표 이상 관측되지 않았다.
3. 그 상품은 전체 비전 후보의 최다 득표 상품도 아니다.
4. 그 상품을 2개 이상 청구하려는 상황이다.

따라서 ses-33의 닭발 5개, ses-41의 닭발 4개 청구가 제거된다. 이 규칙은 bbox가
오검출인지 판별하지 않는다. 해당 상품을 여러 개 꺼냈다고 청구할 근거가 부족하다는 판단이다.
최다 득표 상품이나 취출 방향에서 확인된 상품은 이 규칙으로 제거하지 않으므로,
그런 후보 자체가 잘못 분류된 경우까지 해결하지는 못한다.

닭발을 빼고 삼계탕이나 청양을 자동으로 넣지는 않는다. ses-33은 실제 삼계탕도 무게가
기준과 맞지 않아 미청구이며, 설명되지 않은 870g을 review로 남긴다. ses-41은 오리로스와
핫도그만 청구하고 설명되지 않은 532g을 review로 남긴다. 청양은 영상 후보에 없다.

일부 상품만 청구에서 뺀 경우에는 마지막 무게 조합 계산이 같은 다개 청구를 다시 만들지
못하게 했다. 앞선 반납 처리와 전량 반납에 따른 순변화 차감은 계속 적용한다.

### 9-2. 반납 방향에 다른 상품이 보였어도, 같은 층 반납을 제한적으로 확인

ses-51에서는 2층 오리로스와 4층 육즙교자를 꺼낸 뒤 오리로스를 2층에 반납했다.
기록에는 bbox 이동이 반납 방향으로 분류된 구간에서 육즙교자로 분류된 검출 7표와
닭발로 분류된 검출 4표가 반납 후보로 남았다. 전체 영상에서 많이 보인 순서는
닭발 41표·육즙교자 28표·오리로스 12표로, 반납 방향 후보의 순위와 다르다.
이는 실제 육즙교자가 반납됐다는 확인이 아니다. 손에 든 상품의 이동인지, 다른 상품이
육즙교자로 분류된 것인지는 영상 확인 전에는 확정할 수 없다. 반납 무게는 520g인데
육즙교자는 370g이라 무게가 맞지 않았다. 이전에는 이 상태에서 반납 연결이 끝나지 않아
오리로스까지 청구에 남았다.

이제 이런 무게 불일치가 생기면, 무게가 안정된 반납에서 다음을 추가로 확인한다.

1. 반납 후보로 나왔으나 무게가 맞지 않았던 상품들은 제외한다.
2. 같은 층에서 앞서 꺼냈고 아직 반납하지 않은 상품 중, 취출 때 측정한 무게와
   반납 무게가 ±25g 안에서 맞는 상품 종류·수량이 유일한지 확인한다.
3. 그 상품이 이번 트리거의 전체 영상 후보에도 3표 이상 있는지 확인한다.

ses-51은 오리로스 취출 515g과 반납 520g이 5g 차이고, 반납 트리거의 전체 영상 후보에
오리로스도 12표 있었다. 따라서 오리로스 취출 한 개를 반납으로 차감해 육즙교자만 청구한다.
반납 방향 영상과 다른 근거를 보완해 연결했으므로 반납 층은 review로 남긴다.

무게가 맞는 상품이 여럿이거나 영상에서 충분히 관측되지 않으면 이 보완은 적용하지 않는다.
다른 층의 상품을 이 규칙으로 찾거나, 이미 반박된 같은 상품을 다른 측정값으로 다시
맞추지도 않는다. 상품 분류가 틀렸음을 확정하는 기능은 아니다.

### 9-3. 상품 트레이 무게로 확인된 판정이 작은 흔들림 때문에 바뀌지 않게 보호

ses-60은 상품이 놓인 트레이에서 500g이 빠져 치킨너겟 한 개로 확정됐다.
다른 채널의 약 +9.4g과 나중 트리거의 약 +21.7g이 더해지면서, 문을 닫은 뒤
층 전체 감소량은 약 469g으로 보였다. 이전에는 핫도그 등록무게 475g이 이 값에
더 가깝다는 이유로, 처음의 치킨너겟 판정을 핫도그로 바꿨다.

이제 층 전체 무게로 개수를 다시 맞추는 검사가 실패했더라도 다음을 모두 만족하면
상품 종류나 조합을 바꾸는 마지막 계산을 멈추고 기존 판정을 유지한다.

1. 그 층에서 청구한 판정이 하나뿐이고, 그 판정의 상품 종류도 하나다.
2. 판정이 COMPLETE이며, 다른 후보를 무게로 대신 맞춘 refit이나 근접 판정 near_gate가 아니다.
3. 안정된 채널 기록에서 50g 이상 변한 채널이 하나뿐이고, 그 감소량이 청구 무게와
   기존 개수 허용오차 안에서 맞는다.
4. 나머지 트리거는 모두 50g 미만이라 추론을 건너뛴 기록이다.
5. 다른 층 반납에 따른 무게 보정이 없다.

ses-60은 실제 상품 트레이의 −500g 근거가 있으므로 치킨너겟 한 개를 유지한다.
작은 변화도 측정 기록과 층 순변화에는 남겨 둔다. 이 보호는 영상 분류의 정확성을
보장하는 기능이 아니며, 이미 채널 무게로 확인한 판정을 뒤의 약한 산술 근거로 바꾸는 것을 제한한다.

### 결과와 검증 범위

ses-51·60은 청구 상품이 사용자 정답과 같아졌다. ses-33·41은 잘못된 다개 청구를
제거했지만 실제 상품을 전부 복원하지는 못했다. ses-36·37·42·45는 기존 결과가 유지됐다.
따라서 "bbox 근거를 보완하면 나머지 세션도 정답이 된다"고 확정할 수는 없다.

저장 51세션 비교에서는 위 네 세션의 청구가 바뀌었고, 다른 47세션의 청구·층 상태는 같았다.
자동 테스트는 앞서 실행한 결과 864건 통과·25건 skip이다. 이는 저장 판정 재정산과
조건별 회귀 검증 결과이며, 실제 영상 재추론이나 장비 재시험 결과는 아니다.

<a id="freezer-review-20261130-ses4"></a>

# 2026-11-30 검토: ses-4-1796000100, 청양 대신 오리로스 중복 청구

사용자 정답은 오리로스·닭가슴살 청양·핫도그 각 한 개다. 저장 결과는 **오리로스 두 개와
핫도그 한 개**다. 총 개수는 세 개로 같지만 청양 한 개가 오리로스로 대체됐다.
첨부 YAML과 09:55 로그를 현재 코드 `75c9dfc`와 대조했다. 이번에는 생산 코드를 수정하지 않았다.
구 번호 92=오리로스, 95=핫도그, 101=청양, 102=오리지널, 103=닭발이다.

## 1. 두 채널이 모두 오리로스로 판정된 과정

2층은 트리거 한 건에 채널 두 개의 감소가 함께 기록됐다.

| 기록 | 관측 무게 | 판정에 사용된 근거와 결과 |
|---|---:|---|
| ch0 | −525g | 이번 오리로스 등록무게 525g과 일치 → 오리로스 1개 COMPLETE |
| ch1 | −517.5g | 오리로스 525g과 7.5g 차, 기존 15g 허용오차 안 → 오리로스 1개 COMPLETE |
| 2층 합계 | −1042.5g | 오리로스 2개 1050g과 7.5g 차 → 두 개 청구 유지 |
| 4층 합계 | −462.5g | 원 트리거의 오리로스 PARTIAL이 교차존 보정으로 핫도그 1개가 됨 |

2층의 두 채널은 같은 전체 영상 후보를 공유한다. 그 후보는 오리로스 53표, 핫도그 30표,
오리지널 20표, 닭발 16표다. 청양은 최종 후보에 없다. 두 채널 모두 무게가 맞는
오리로스가 득표 1위여서 같은 종류를 각각 선택했다. 실제 어떤 상품이 어느 채널에서
빠졌는지는 이 표와 전체 득표만으로 단정하지 않는다.

오리로스가 두 번 나왔다는 이유만으로 한 개를 다른 종류로 바꾸는 규칙은 없다.
정상적으로 오리로스를 두 개 꺼낸 경우도 같은 결과를 만들 수 있기 때문이다.
`pipeline._collision_complete_retry`도 모든 중복 COMPLETE를 바꾸는 기능이 아니며,
`same_weight_collision_guard`로 판정된 중복에 한정된다. 이번 두 판정은 그 조건이 아니다.

## 2. 청양은 완전 미검출이 아니라, 최종 투표까지 이어지지 않음

이전 설명의 "0표"는 최종 투표 후보 기준으로 구분해서 읽어야 한다.

- 투표 진입 신뢰도 검사 전의 `motion_evidence`에는 청양 bbox가 top 3회, side 8회 관측됐다.
- side에는 120~133번 위치의 6관측이 취출 방향으로 분류됐고, 아래 원점 Y가
  253.6→60.4px로 193.2px 감소했다. 이는 청양으로 분류된 bbox의 이동 진단이며,
  실제 청양의 동일성을 영상으로 확인한 결과는 아니다.
- 반면 `vote_summary.classes`, `vision_candidates`, `freezer_movement.take_candidates`에는
  청양이 없다. 저장 `frame_detections`에도 청양은 없다.
- 코드의 순서는 필터 → 프레임 기록 → 이동 진단 → 투표다. 이동 진단은 진입 신뢰도
  미달 검출도 관측하지만, 프레임 기록과 투표는 같은 진입 신뢰도 컷을 적용한다.
  따라서 이 흔적들이 최종 표가 되지 않은 것은 코드 경로상 **진입 신뢰도 컷 미달**로 판단된다.

당시 실제 진입 문턱값과 탈락한 청양 bbox의 원 신뢰도는 이 아카이브에 없다.
문턱을 어느 값으로 낮추면 청양이 몇 표 살아날지는 이 자료로 계산할 수 없다.
오리지널 20표가 실제 청양을 잘못 분류한 것인지도 원본 영상을 보지 않고 확정하지 않는다.

## 3. CLOSE의 조합 거부가 의미하는 것

로그에는 `freezer_combo_rejected_equal_weight`가 있다. CLOSE가 검토한 대안은
**오리로스 + 청양이 아니라 오리로스 + 오리지널**이었다. 그 대안도 같은 무게대라
기존 오리로스 두 개를 바꿀 근거가 부족하다고 보아 유지했다.

이 보호를 없애도 현재 영상 후보로 청양이 복원되는 것은 아니다. 오리지널로 바뀌면
사용자 정답과 여전히 다르다. 무게만으로 오리로스·청양·오리지널의 정체성을 고를 수 없다.

## 4. 이전 ses-41 및 이번에 반영한 세 규칙과의 관계

| 항목 | ses-41-1795744489 | ses-4-1796000100 |
|---|---|---|
| 2층 무게 기록 | 첫 트리거 −515g / +260g, 다음 트리거 −800g | 한 트리거에서 −525g / −517.5g |
| 잘못된 청구 | 닭발 4개 | 오리로스 2개 중 한 개 |
| 다개 청구 상품의 영상 근거 | 닭발은 최다 득표·취출 방향 후보 모두 아님 | 오리로스는 최다 득표이며 취출 방향 20표 |
| 11-30 다개 청구 차단 | 닭발 4개 제거 | 조건 불충족으로 오리로스 2개 유지 |

사용자 행동은 같아도 저장된 무게·영상 후보의 형태가 다르다. 이번 건에서 다개 청구
차단을 오리로스까지 확대하면, 실제 오리로스 두 개를 꺼낸 정상 사례를 구분할 근거가 없다.
같은 층 반납 보완은 반납이 없어 해당하지 않고, 상품 채널 COMPLETE 보호는 50g 이상
변한 채널이 두 개라 해당하지 않는다.

## 5. 재현과 다음 검토 범위

현재 코드로 저장 판정을 CLOSE 재생해 오리로스 2개·핫도그 1개를 재현했다.
보고된 오리로스 등록무게 525g은 그대로 사용했다(이전 fixture의 523g으로 덮지 않음).
아카이브에 없는 전체 상품 스냅샷은 기존 12상품 목록, 재고는 재생용 12개를 사용했으므로
미청구 상품의 등록무게·재고까지 실기와 동일한 스냅샷 재생은 아니다.

다음 검토의 우선 대상은 **청양 bbox의 원 신뢰도와 투표 진입 문턱**이다. 문턱을 낮추는 안은
실제 취출을 추가로 잡는 효과와 다른 후보를 늘리는 영향을 함께 측정해야 한다.
청양이 후보에 들어와도 두 채널이 같은 전체 득표를 공유하는 구조에서는 정답을 보장하지
못하므로, 각 취출 구간의 bbox 관측과 후보를 연결할 근거도 검토해야 한다.
이번 자료만으로 특정 bbox를 오검출로 삭제하거나, 오리지널 표를 청양 표로 치환하지 않는다.
영상 재추론·기기 재시험은 하지 않았다.

## 6. 취출 구간별 후보 연결을 검토하려면

현재 저장 자료만으로 바로 적용할 수 있는 수정안은 아니다. 이 문서의 기존
"무게 시각에 맞춘 영상 후보 제한은 제외" 절에서도, 시계열 연동 정보가 없어
11-18에 해당 기능을 제거했다고 기록했다. 앞서 후보 연결을 개선 대상으로 제시한 것은
추가 계측이 필요한 구조 검토이며, 현재 데이터로 검증된 해결책은 아니다.

현재 bbox에는 카메라별 프레임 번호 pos가 있고 로드셀에는 시각이 있지만,
각 프레임의 실제 촬영 시각을 연결하는 정보는 없다. HTTP 트리거 ts도 촬영 시작 시각이
아니며, 생략되면 첫 로드셀 샘플 시각을 사용한다. 파일명이나 pos/FPS로 시각을 추정해
채널에 배분하는 방식을 재도입하지 않는다.

실행하려면 다음 순서가 필요하다.

1. 카메라/Edge에서 각 저장 프레임의 실제 촬영 시각을 함께 전달하도록 한다.
   로드셀 시각과의 시계 기준·오프셋·전송 지연을 확인한다. 프레임 누락이 있으면
   최초 시각과 고정 FPS만으로는 부족하므로, 저장 프레임과 촬영 시각의 대응을 보존한다.
2. 모델 측에는 채널 번호가 붙은 무게 세그먼트를 진단으로 보존한다. 런타임의
   `ChannelWeightEvent.segments`에는 채널 소속이 있지만, 현 아카이브의 `segments`는
   채널 번호 없는 평탄 목록이다. 현재 이벤트 구조에는 보완할 자료가 이미 일부 있다.
3. 동기화 오차를 측정한 뒤, 각 채널의 하강 구간과 겹치는 영상에서 bbox 이동·관측 수·
   원 confidence·기존 투표 진입 결과를 묶어 구간별 후보를 만든다.
   이 과정에서 confidence 문턱을 임의로 낮추거나 상품명을 바꾸지는 않는다.
4. 진단 전용으로 전체 후보 판정과 비교한다. 구간이 겹치거나 두 카메라가 충돌하거나
   한 상품을 여러 구간이 동시에 주장하면 자동 연결하지 않는다.
   시간 동기화만으로 물리 채널과 상품의 대응이 확정되는 것은 아니다.
5. 같은 상품 두 개 취출·여러 상품 동시 취출·다른 층 상품을 들고 있는 경우·반납이 섞인
   경우를 포함해 정답 자료로 검증한 다음 판정에 사용할지 결정한다.

동기화 정보가 없는 기존 YAML에는 이 연결을 소급 적용할 수 없다. 현재 파일은 기기 내
AVI 경로만 담고 있으며, 해당 원본 영상도 이 로컬 작업 공간에는 없다.

## 7. ses-33의 무게는 두 문제를 나눠 확인

저장된 `loadcell_terminal_levels`에서 5층 ch1의 연속 안정값은 다음과 같다.

| 단계 | 시작 안정값 | 종료 안정값 | 변화량 |
|---|---:|---:|---:|
| 앞선 증가 | 0g | +160g | +160g |
| 다음 취출 트리거 | +160g | −870g | −1030g |
| 두 기록의 처음과 끝 | 0g | −870g | −870g |

따라서 −1030g은 증가한 상태 +160g을 기준으로 잡은 감소량이며,
앞선 증가까지 포함한 채널 전체 순감소는 870g이다. 수치의 연결은 기존 자료로 확인된다.
그러나 +160g이 손 누름인지 다른 하중인지, 전체 870g이 상품의 완전한 하중인지는
안정값만으로 확정할 수 없다. 안정값은 변동이 작다는 뜻이지, 하중이 모두 트레이에
실렸다는 보장은 아니다.

확인은 다음 두 갈래로 진행한다.

1. **실제 상품 무게와 로드셀을 비교한다.** 판매 포장 전체를 별도 저울로 재고,
   같은 포장을 손을 뗀 상태에서 장비에 놓아 취출·반납한다. 여러 포장과 두 채널에서
   반복해 포장별 저울값, 등록값, 손을 뗀 시작/종료 하중, 취출/반납 delta를 함께 기록한다.
   기준 추를 두 채널에 올려 영점·측정 오차도 확인한다. 이를 통해 등록값 오류와
   트레이 밖으로 하중이 빠지는 문제를 구분한다.
2. **증가 후 감소가 나뉘는 과정을 재현한다.** 같은 상품을 누름 없이 취출하는 경우와,
   접촉 후 취출하는 경우의 채널별 원시 시계열·안정값·영점 변경 기록을 비교한다.
   여러 트리거를 묶는 규칙을 검토할 때는 같은 물리 채널의 끝점이 이어지고,
   사이에 다른 상품 동작이나 영점 재설정이 없다는 근거가 필요하다.
   무게가 특정 상품에 더 잘 맞는다는 이유로 시작점을 고르지 않는다.

기존 자료에는 삼계탕으로 기록된 885g·890g·890g 취출도 있어 등록 915g과의 차이를
확인할 이유는 있다. 다만 이것만으로 등록값을 특정 값으로 바꾸지는 않는다.
별도 저울과 로드셀이 모두 비슷하게 가벼우면 등록무게를 검토하고, 별도 저울은 등록값과
맞는데 로드셀만 가벼우면 영점·설치·접촉·하중 전달을 확인한다.

등록무게 확인과 앞선 증가를 포함할지의 판단은 별개다. 등록값을 바꿔도 원 취출
트리거 −1030g이 그대로면 같은 문제가 남을 수 있다. 또한 기존 등록 915g과 순감소
870g은 45g 차이여서 현재 한 개 허용오차 15g 밖이다. 지금은 허용오차를 넓히거나
앞선 +160g을 자동으로 합쳐 삼계탕을 청구하는 변경을 하지 않는다.
확인된 측정 기준과 영상 후보가 함께 기존 기준을 만족할 때 정산 변경을 검토한다.

<a id="vision-product-audit-20261130"></a>

# 2026-11-30 상품별 비전 후보 확보 점검

요청은 현재 자료에서 비전이 취약한 상품을 순위로 보는 것이다. 비교 지표는 **실제로
꺼낸 상품이 해당 취출층의 최종 `vision_candidates`에 남지 못한 건수**로 정했다.
이는 상품 종류별 bbox 정답 정확도가 아니며, 모델 confidence와 투표·필터의 영향을
함께 포함한다. 후보가 있다는 사실도 올바른 최종 청구를 보장하지 않는다.

## 1. 집계 범위와 기준

- 로컬 YAML 52개 중, 사용자 설명에서 취출 상품·층을 확인할 수 있는 **50세션**을 사용했다.
  범위는 11-12~11-30이다. YAML의 `ground_truth`는 모두 비어 있어, 이 문서의 사용자
  동작 설명과 fixture의 story, 이번 대화에서 정정·확인한 내용을 정답 자료로 대조했다.
- 평가 단위는 **세션·실제 취출층·상품 종류**다. 같은 층에서 같은 상품을 두 개 꺼내도
  한 건이며, 같은 상품을 다른 층에서 꺼내면 각각 한 건이다. 반납한 상품도 실제 취출이
  있었으므로 포함했다. 원래 청구가 맞았는지로 정답 라벨을 대신 만들지 않았다.
- 이 단위로 정답 117건 중 영상 추론을 건너뛴 2건을 제외해 **115건**을 비교했다.
  제외된 것은 ses-4-1794473128 5층 핫도그 왕복과 ses-2-1795594482 1층 오리지널이다.
  영상이 실행되지 않은 것을 모델의 검출 실패로 세지 않았다.
- 취출층에서 50g 이상 감소한 트리거, 100g 이상 하강 세그먼트가 있는 트리거 또는
  50g 이상 감소한 채널이 있는 트리거를 비교했다. 해당 층의 관련 트리거 중 한 번이라도
  정답 상품이 후보에 남았으면 후보 확보로 셌다. 순수 반납 트리거로 취출 누락을 덮지 않았다.
- ses-1-1794471430과 ses-3-1795670834는 실제 동작 라벨이 미확정이라 제외했다.
  오리고기 세부 종류가 불명인 ses-2-1794472980 4층, 만두 종류가 미확정인
  ses-7-1795671117 1층, 사용자 설명의 13을 무게로 12라고 추정했던 ses-3-1795673059
  2층도 상품 순위에서 제외했다. 이 세션의 나머지 확인된 상품은 포함했다.

## 2. 후보 누락 건수 순위

| 순위 | 상품 | 비전 실행 비교 건수 | 최종 후보 누락 | 누락 원인 기록 |
|---|---|---:|---:|---|
| 1 | 닭가슴살 청양(10) | 11 | **8 (72.7%)** | 진입 통과 기록 없음 6, 상대 득표 비율 탈락 1, 전체 프레임 대비 득표율 탈락 1 |
| 2 | 오리로스(1) | 12 | **3 (25.0%)** | 층별 합산 기록에서는 세 건 모두 상대 득표 비율 탈락. 1건은 실제 취출 구간에 표가 없고 후속 구간에서만 검출 |
| 3 | 육즙고기교자(6) | 9 | **2 (22.2%)** | 진입 통과 기록 없음 1, 상대 득표 비율 탈락 1 |
| 공동 4 | 매운오리불고기(2) | 6 | 1 (16.7%) | 진입 통과 기록 없음 |
| 공동 4 | 닭발(12) | 8 | 1 (12.5%) | 상대 득표 비율 탈락 |
| 공동 4 | 용가리치킨(7) | 14 | 1 (7.1%) | 상대 득표 비율 탈락, 해당 상품 3표 |
| 공동 4 | 치킨너겟(8) | 16 | 1 (6.2%) | 진입 통과 기록 없음 |
| 소표본 참고 | 땡초고기교자(5) | 1 | 1 | 육즙교자 강세에서 상대 득표 비율 탈락. 한 건으로 일반화 불가 |

누락 건수가 같은 상품은 공동 순위다. 땡초교자는 실제 취출 종류가 확인된 표본이
한 건뿐이라 본 순위에서 분리했다. 만두 종류가 미확정인 사례를 임의로 보태지 않았다.

"진입 통과 기록 없음"은 이동 진단에 해당 분류의 검출 흔적이 있지만, 동일한 진입
confidence 문턱을 적용하는 프레임 bbox 기록과 투표 표에는 없는 경우다. 코드 경로상
진입 confidence 컷의 영향으로 해석했다. 탈락한 원 confidence와 당시 설정값은
아카이브에 없어 모델 자체와 문턱 설정의 책임을 이 수치만으로 나눌 수는 없다.

오리로스는 층별 관련 트리거를 합치면 3건 모두 진입한 검출 표가 있고, 그 표는 다른 후보
대비 비율에서 탈락했다. 다만 ses-11-1795686352는 실제 −515g 취출 구간에는 오리로스
투표·저장 bbox 기록이 없고, 뒤의 −46.7g 혼합 이동 구간에서만 9표가 있었다. 세 건 모두
실제 취출 구간에서 검출됐으나 share 조건만으로 빠졌다는 뜻은 아니다.
따라서 "모델이 오리로스를 아예 검출하지 못한 비율이 25%"라고 해석하면 안 된다.
청양도 8건 전부 완전 미검출이 아니며, confidence 진입과 비율 조건으로 나뉜다.

## 3. 상품별로 확인할 사례

- **청양:** ses-41-1795744489, ses-4-1796000100에서 후보 누락. 그 밖에
  ses-3-1795594851, ses-1-1795659665, ses-1-1795682705 등 청양을 꺼낸 장면에서
  오리지널 후보가 남는 사례가 반복된다. 우선 점검 상품이다.
- **오리로스:** ses-1-1795055066 3층, ses-5-1795593345 4층,
  ses-11-1795686352 2층. 앞의 두 건은 각각 6표·8표로, 최다 후보 188표·99표의
  10%인 18.8표·9.9표에 못 미쳐 탈락했다. 저장된 오리로스 bbox confidence는 두 건에서
  약 0.82~0.97로, 관측 수 부족과 상대 득표 조건을 개별 bbox의 낮은 confidence와
  혼동하면 안 된다. 마지막 건의 9표는 실제 −515g 취출 뒤의 혼합 이동 구간 기록이며,
  그 구간에서도 최다 후보 용가리 101표의 10%에 못 미쳤다. 관측이 적은 물리적 원인은
  원영상 대조 없이 가림·각도·다른 상품으로의 분류 중 하나로 단정하지 않는다.
- **육즙교자:** ses-2-1795594482 3층은 진입 통과 표가 없고,
  ses-42-1795744707 3층은 전체 후보에서는 탈락했지만 취출 방향에 3표가 남았다.
- **치킨너겟:** 후보 누락 한 건 외에도 ses-60에서 6표, ses-45 3층에서 4표처럼
  약한 후보로 남는 경우가 있다. 핫도그와의 선택 경합도 있어 후보 누락률만으로
  전체 비전 문제를 평가할 수 없다.
- **매운오리:** 후보 누락과 별도로 ses-36·37·41처럼 실제로 꺼내지 않은 상품이
  강한 후보로 남는 문제도 있다. 이는 위 누락 순위에 포함하지 않았다. 프레임별
  정답 라벨이 없으므로 해당 bbox의 오검출 여부나 오검출률은 산출하지 않았다.

대패오리 6건, 핫도그 10건, 삼계탕 6건, 오리지널 16건에서는 후보 누락이 없었다.
이는 후보 확보 지표가 0건 누락이라는 뜻이며, 상품 혼동·반납·수량·무게 문제가 없다는 뜻은
아니다. 특히 삼계탕 ses-33·37은 후보가 있었으므로 이 누락 순위로 모델 문제를 주장하지 않는다.

## 4. 자료와 한계

- [상품별 집계와 정답 단위 목록](docs/vision_product_audit_20261130.json)
- [117건별 후보·득표·탈락 사유](docs/vision_product_cases_20261130.csv)

각 파일의 상품 번호는 1~12로 통일했다(구 92~103은 −91). 총계·중복 정답 단위·CSV 행 수를
검증했다. 세션별로 저장 당시 모델·환경변수·코드가 섞여 있고, 최신 모델로 영상을 다시
추론한 실험은 아니다. 같은 층의 여러 취출 트리거를 묶었으므로 한 번의 성공 관측이
다른 구간의 누락을 가릴 수도 있다. 상품별 표본 수가 다르고 구간·bbox별 정답 라벨이 없어,
이 값을 모델 단독 정확도·오검출률·재현율로 사용하지 않는다. 이번 작업은 분석 자료 추가이며
생산 판정 코드나 원본 YAML은 변경하지 않았다.

<a id="freezer-review-20261130-ses2"></a>

# 2026-11-30 검토: ses-2-1796016056, 대패오리 누락

사용자 정답은 대패오리불고기(3)와 육즙고기교자(6) 각 한 개다. 최종 결과는
육즙교자 한 개뿐이다. 대패오리는 비전에서 누락된 것이 아니라, 후보로 남았는데도
최초 상품·개수 판정에서 선택되지 않았다. 이번 세션은 앞의 상품별 50세션 집계 이후
추가된 자료로, 기존 CSV·JSON 순위의 분모에는 추가하지 않았다.

## 1. 저장 기록으로 확인한 과정

| 항목 | 1층 | 3층 |
|---|---|---|
| 층 무게 감소 | 756.25g | 372.5g |
| 채널 변화 | −750g, −6.25g | −372.5g |
| 안정 끝점 변화 | −750g, −5g | −370g |
| 전체 영상 후보 | 대패오리 51표, 육즙교자 29표 | 대패오리 51표, 육즙교자 29표 |
| 취출 방향 후보 | 대패오리 13표, 육즙교자 9표 | 대패오리 13표, 육즙교자 9표 |
| 최초 판정 | 육즙교자 2개 COMPLETE | 육즙교자 1개 COMPLETE |
| 최종 청구 | 없음, 756.2g 미설명 review | 육즙교자 1개, 재생 결과 review |

두 영상에 두 상품 후보가 함께 남았다. 이 사실만으로 각 상품을 어느 층에서 꺼냈는지
영상만으로 확정하지는 않는다. 1층은 작은 두 번째 채널이 판정에서 제외됐고,
−750g인 상품 채널을 전체 영상 후보와 비교해 육즙교자 두 개로 판정했다.
`vision_top_not_billed:class3`도 양쪽 트리거에 기록됐다.

그 뒤 교차존 정산은 육즙교자 청구가 두 층에 겹친 것을 비교했다. 3층은
372.5−370=2.5g 차이지만 1층은 756.25−740=16.25g 차이다. 1층 청구는
`cross_zone_residual_loser_suppressed:class6`으로 제거됐다. 이 패스는 개수당 가산을
빼고 기본 15g만 비교하므로, 상품 채널 판정의 10g 차이·두 개 허용오차 20g과
판정 조건이 다르다. 최종 청구 한 개는 이 처리 순서와 로그가 일치한다.

## 2. 등록무게 720g 기준으로 재현되는 최초 오판정

이번 OPEN 로그에는 상품 12개가 매핑됐다는 내용만 있고 전체 상품별 등록무게·재고는
없다. YAML에는 실제 청구된 육즙교자의 등록무게 370g만 있다. 따라서 대패오리는
기존 fixture의 720g, 재고는 재생용 12개로 가정했으며 실제 장비 값의 확인이 필요하다.

- 대패오리 한 개: 상품 채널 750g과 등록 720g의 차이 **30g > 허용 15g**, 적합 실패.
- 육즙교자 두 개: 370×2=740g, 차이 **10g ≤ 두 개 허용 20g**, 적합 통과.
- 교자 29표는 최다 51표의 50%인 25.5표 이상이므로 차순위 후보의 판정 자격도 있다.
- 현재 `FreezerVisionFirstStrategy.solve()`는 무게 적합 후보를 먼저 찾고, 그 후보가
  있으면 최다 상품을 근접 밴드 PARTIAL로 보존하는 단계 전에 COMPLETE를 반환한다.
  이 때문에 영상 1위 대패오리보다 무게가 맞는 교자 두 개가 먼저 선택된다.

현재 코드로 저장 판정의 CLOSE 재생과 상품 채널의 라우터 재판정을 각각 수행해,
위 가정에서 최종 육즙교자 한 개 및 저장된 notes 전체를 재현했다. 비교 실험에서
대패 등록무게를 750g으로만 바꾸면 대패 한 개와 교자 한 개가 남는다. 이는
원인 구분용 가정 실험이며, 실측 확인 없이 등록무게를 750g으로 바꾸라는 뜻은 아니다.
재고 0 등 실제 OPEN 자격 조건도 아카이브만으로 배제할 수 없다.

## 3. 수정 검토 범위

모델이 대패오리를 후보로 제공하지 못한 사례로 분류하지 않는다. 먼저 실제 등록무게와
완제품 실측, 해당 로드셀의 측정값을 대조해야 한다. 로직 측면에서는 **최다 득표·취출
방향 근거가 있는 상품이 무게에서 어긋났을 때, 차순위 상품의 여러 개 청구로 확정하는
경로**를 검토할 근거가 있다. 단순히 교차존 삭제만 해제하면 교자 세 개가 청구되어
정답이 되지 않으며, 취출 방향에도 교자가 9표 있어 기존 다개 청구 차단 조건도 맞지 않는다.

이번 작업은 원인 검토와 재현이다. 생산 코드·장비 설정·원본 YAML은 변경하지 않았다.

## 4. 비전을 우선할 경우의 처리 방향과 가정 재생

사용자 질문은 "비전을 중심으로 하면?"이다. 두 층 모두 대패오리가 전체 51표·취출
방향 13표로 1위이므로, 득표 1위만 고르면 3층 교자까지 대패로 바뀐다. 비전이 상품
종류를 지지하고, 층별 무게가 수량을 검증하거나 크게 맞지 않는 가설을 배제하는 역할은
함께 필요하다.

- 1층 상품 채널은 750g이다. 기존 대패 등록무게 720g 가정에서 한 개와 30g 차이로,
  기본 허용 15g은 넘지만 기존 근접 판정 범위(기본 허용의 두 배, 30g)에는 든다.
  이런 경우에는 무게가 더 잘 맞는 교자 두 개로 확정하기 전에, 영상이 더 지지하는
  **대패 한 개 가설을 PARTIAL로 보존**하는 방향을 검토한다. 무게 검증을 통과한
  COMPLETE로 올리거나 기본 허용오차를 넓히는 것은 아니다.
- 3층은 372.5g이므로 대패 한 개 720g과는 크게 다르고, 교자 한 개 370g과는 2.5g
  차이다. 영상에도 교자 후보·취출 방향 근거가 있어 교자 한 개 판정은 유지한다.

프로덕션 코드를 바꾸지 않고, 메모리에서 저장된 1층 최초 판정만 대패 한 개 PARTIAL로
대체한 뒤 현재 정산기를 재생했다. 기존 상품 목록·재고 가정은 앞 절과 같다. 최종 결과는
**1층 대패 한 개 PARTIAL, 3층 교자 한 개 review**였다. 1층은
`freezer_close_gate_failed:zone1:keep_incremental`로 보존됐고, 교자 두 개로 바뀌거나
청구가 삭제되지 않았다. 조합 재계산을 켠 경우와 끈 경우 모두 같은 상품·수량이었다.

이는 이번 자료에서 초기 정체성을 보존했을 때의 정산 동작을 확인한 가정 실험이다.
새 우선순위 규칙을 구현하거나 다른 세션의 회귀를 검증한 결과는 아니다. 적용하려면
근접 범위·다개 대안·취출 방향 근거의 조건을 구체화하고, 실제 동일 상품 두 개 취출과
영상 1위가 손에 든 다른 층 상품인 기존 사례를 함께 검증해야 한다.

## 5. 기존 이슈를 함께 고려한 추천

추천은 전역 득표·무게 규칙을 완화하는 대신, **교차존 중복 청구를 제거하는 기존 경로에서
비전 우세 단일 상품을 제한적으로 PARTIAL로 보존하는 것**이다. 먼저 실제 OPEN의
대패 등록무게·재고를 확인해야 한다. 이번 기록에는 그 값이 없어, 아래 판단도 기존
720g 등록무게와 재고가 있다는 가정에 따른다.

| 선택 | 기존 이슈와의 관계 |
|---|---|
| 전체 영상 득표 1위 고정 | 이번 3층도 대패가 1위다. 다른 층 상품이 함께 보이는 기존 문제를 해결하지 못한다. |
| 기본 허용오차를 15g에서 30g으로 확대 | 현재는 부적합한 다른 상품·수량 가설도 COMPLETE가 될 수 있다. 근접 PARTIAL 보존과 다르다. |
| 교차존 청구 제거를 해제 | 이번에는 최초 교자 2개와 다른 층 교자 1개, 총 세 개의 오판정이 남는다. |
| 비전 우세 단일 가설을 조건부 보존 | 기본 게이트·다개 청구·반납 규칙을 유지하면서 이번 충돌을 좁게 다룰 수 있다. 추천 방향이다. |

보존 조건의 초안은 다음과 같다. 클래스 번호나 특정 상품 이름으로 분기하지 않는다.

1. 기존 교차존 비교에서 다른 층에 같은 청구 상품의 무게로 확인된 COMPLETE가 있어,
   현재 층의 중복 다개 청구를 제거하려는 상황이다.
2. 현재 층은 안정된 큰 음수 채널 하나와 저무게 채널뿐이다. 두 상품 채널·반납·혼합
   이동으로 해석해야 하는 경우에는 적용하지 않는다.
3. 대안 상품은 재고 등 기존 자격을 만족하고, 전체 영상과 취출 방향에서 모두 단독
   최다 득표다. 기존 들고 온 상품 판정과 충돌하는 경우는 보존 근거로 삼지 않는다.
4. 그 대안 한 개의 무게가 기본 게이트 밖이지만 **기존 근접 밴드 안**에 있다.
   무게가 크게 맞지 않는 상품이나 영상에 없는 상품을 추가하지 않는다.
5. 이 조건을 만족하면 다른 상품 다개 청구 대신 대안 한 개를 PARTIAL로 남긴다.
   이후 반납·전량 상쇄는 그대로 적용하고, CLOSE가 다시 다개 청구로 되돌리는지도
   회귀에서 확인한다. 기존 PARTIAL은 청구에 포함되므로, "PARTIAL 보존"은 미청구가 아니다.

공통 라우터에서 근접 판정을 모든 적합 후보보다 먼저 반환하게 바꾸는 것보다,
교차존 정산의 해당 삭제 경로를 보완하는 편이 영향을 제한한다. 실제 동일 상품 두 개
취출은 이 조건만으로 한 개로 줄이지 않고, ses-51 반납·ses-60 채널 보호·ses-33/41
근거 부족 다개 청구 제거는 유지하는 범위로 설계한다. 청양 후보가 없는 사례나 여러
상품이 같은 무게대에서 혼동된 사례는 이 보완으로 정답을 만들어낼 수 없다.

로컬 YAML 53개·209트리거의 저장 판정을 조건 대조했다. 영상 1위와 다른 SKU가 두 개
이상 청구된 기록은 6트리거, 그중 기존 단위무게로 계산한 영상 1위 가설이 근접 밴드에
든 것은 2트리거였다. 단일 큰 채널·안정·취출 방향 단독 1위·한 개 가설·head 0·반납
후보 없음까지 만족한 것은 이번 ses-2의 1층뿐이었다. 다른 근접 사례인
ses-7-1795593955 1층은 +50g와 −568.3g 두 큰 채널이어서 제외됐다.
이는 실제 OPEN 값 일부를 기존 상품 목록으로 보완한 **조건 스크리닝**이다. 추천한
교차존 보존 규칙을 구현하거나, 모든 세션을 새 규칙으로 재판정해 무회귀를 확인한
결과는 아니다. 앞 절의 최종 상품·수량 확인은 1층 초기 판정을 바꾼 가정 재생이다.

<a id="freezer-fixes-20261130-afternoon"></a>

# 2026-11-30 오후 냉동 분석·수정: ses-5·10·13

대상은 15:42~15:58 로그와 ses-5-1796020952, ses-10-1796021249,
ses-13-1796021889 YAML이다. 사용자 정답은 각각 94+93, 95×1+98×2,
100×3+95×1이다. 이 절은 새 자료를 보고 **실제로 코드에 반영한 결과**다.
앞 절에서 제안했던 교차존 삭제 직전의 좁은 보완만으로는, 다개 무게 편차와 같은 무게대
두 상품이 공유 영상에 함께 잡히는 문제를 다루지 못해 범위를 보완했다.

## 1. 결과와 남은 문제

| 세션 | 저장된 최종 청구 | 수정 후 저장 데이터 재정산 | 사용자 정답과의 관계 |
|---|---|---|---|
| ses-5 | 없음 | 없음, 1층 1787.5g review | 미해결. 두 종류 후보는 있지만 무게·상품별 개수 배정 근거가 맞지 않음 |
| ses-10 | 용가리 1개 | **핫도그 1개 + 용가리 2개** | 상품·개수 일치. 보정한 두 층은 PARTIAL |
| ses-13 | 삼계탕 1개 + 닭발 9개 + 핫도그 1개 | **삼계탕 3개 + 핫도그 1개** | 상품·개수 일치. 삼계탕 층은 PARTIAL |
| 앞서 본 ses-2-1796016056 | 육즙교자 1개 | **대패오리 1개 + 육즙교자 1개** | 기존 대패 720g 등록무게 가정에서 일치. 대패 층은 PARTIAL |

이는 영상 재추론이나 장비 재시험이 아니라 저장된 후보·방향·채널·트리거 판정의 재정산이다.
PARTIAL도 현재 결제 품목에 포함된다. 실제 장비에는 수정 코드 적용 후 재시험이 필요하다.

## 2. ses-13: 삼계탕을 닭발 아홉 개로 바꾼 경로

첫 5층 취출은 −1780g이고 삼계탕 80표, 닭발 17표였다. 삼계탕은 취출 방향에도 4표가
있다. 삼계탕 두 개의 등록무게 1830g과는 50g 차이인데 기존 두 개 게이트는 20g이었다.
반면 닭발 아홉 개는 1800g으로 20g 차이여서 `freezer_vision_first_unique_refit`이
이 후보를 선택했다. 닭발도 취출 방향 5표가 있어 11-30 오전의 "방향 근거 없는 다개
청구 제거" 조건으로는 막지 못했다. 방향에 표가 있다는 사실은 아홉 개 취출의 증거가 아니다.

뒤에 같은 층에서 −930g이 더 빠져 삼계탕 한 개가 정상 판정됐다. 기존 CLOSE는 두 종류가
청구된 층을 재계산하지 않아, 삼계탕 1+닭발 9가 그대로 남았다.

이제 안정된 단일 상품 채널, 전체 영상 단독 1위, 취출 방향 3표 이상, carried-in 아님,
재고·기존 `combo_min_conf` 조건을 확인한다. 다른 SKU 한 종류의 다개 청구보다 더 적은
개수의 영상 1위 상품이 **개당 기존 근접 폭(기본 30g)의 합계** 안이면 그 상품·개수로
PARTIAL 보존한다. 여기서는 삼계탕 두 개가 50g 차이로 60g 안이다.

이 새 보존 폭은 `2×count_gate×n`이며, 기존 근접 판정의 `2×(gate+slack×(n−1))`와
다르다. 복수 포장의 개당 편차를 누적해 **PARTIAL 보존에만** 쓴다. COMPLETE 게이트를
전역으로 넓히거나 다른 후보의 무게 적합 자격을 늘리지 않는다. 원래 같은 상품 두 개를
선택한 경우는 이 규칙으로 한 개로 줄이지 않는다.

보정 뒤 기존 삼계탕 한 개와 합쳐 세 개가 남으며, 마지막 CLOSE가 다시 닭발 조합을
만들지 않도록 보정 층을 보호한다. 반납·전량 상쇄는 앞 단계에서 계속 적용된다.

## 3. ses-10: 핫도그가 용가리가 되고 용가리는 빠진 경로

- 4층 −465g: 용가리 30표, 핫도그 25표. 두 상품 모두 기본 무게 게이트를 통과하고
  전체 득표로 용가리 한 개가 됐다. 취출 방향은 핫도그 10표, 용가리 8표였으며
  관측 순서는 핫도그 → 용가리다.
- 5층 −942.5g: 상품 채널은 −975g, 작은 다른 채널은 +32.5g이다. 용가리 두 개 920g과
  상품 채널이 55g 어긋나 기존 게이트를 못 넘었다. 닭발 다섯 개 1000g은 25g 차이로
  선택됐고, 최종 정산의 기존 근거 부족 다개 청구 제거가 닭발을 뺐다. 용가리는 복구되지 않았다.

첫 보존 규칙으로 5층은 영상 1위·취출 근거가 있는 용가리 두 개 PARTIAL이 된다.
55g 차이는 두 개의 개당 근접 폭 합계 60g 안이다. 단, 이것만 고치면 4층까지 용가리가
되어 사용자 정답과 다르다.

추가로 두 영상이 같은 두 SKU의 `take_order`를 기록했고 무게 하강도 서로 분리된
순서인지 확인한다. 4층 실제 하강 구간은 1796021256.615~1257.494,
5층의 첫 하강은 1796021258.215부터다. 두 상품의 등록무게는 475g/460g으로 같은
게이트 안이고, 핫도그 한 개는 앞 4층 채널 −465g을 기본 게이트로 설명한다.
뒤 층에 복원한 다개 용가리가 있고 앞 층도 용가리 한 개로 청구된 이 유일한 대응에 한해,
앞 층을 먼저 관측된 핫도그 한 개 PARTIAL로 바꾼다.

순서가 없거나 시점별로 다르거나, 무게 하강 구간이 겹치거나, 가능한 대응이 여럿이면
이 보정은 하지 않는다. 프레임 번호를 로드셀 시각으로 환산한 것이 아니며, 박스 수·표 수를
상품 개수로 세지도 않는다. 원래 트리거 판정은 잠정 기록으로 남고 최종 정산 입력만 고친다.

## 4. ses-5가 아직 미해결인 이유

영상은 매운오리 74표와 대패오리 22표를 후보로 제공했다. 두 채널 −1395g과 −392.5g은
각각 영상 1위 매운오리 한 개 PARTIAL이 됐고, 같은 정체성의 PARTIAL끼리 중복되는 것을
막는 기존 멀티 트레이 가드가 둘 다 제외했다. 같은 한 상품만 보였을 때의 보완도 대패오리
후보가 있어 적용되지 않았다. 최종 방향 후보에는 매운오리만 있지만 원시 클래스 트랙에는
대패오리의 취출 방향 이동도 보인다. 튜브 구간의 종류 우세·경계 조건을 통과한 최종 방향
후보와 원시 클래스 트랙은 같은 지표가 아니다.

기존 등록무게 750+720=1470g 기준이면 층 감소 1787.5g과 **317.5g 차이**다.
두 트레이 모두 상품이 놓였다고 해도 각 채널이 그 두 단품 무게를 설명하지 못한다.
또 ch0 시작 세 샘플 폭이 25g으로 안정 기준 10g을 넘었다. 이것은 시작 측정의 불안정
증거지만, 25g 흔들림만으로 317.5g 차이를 설명할 수 있다는 뜻은 아니다.

사용자가 알려준 정답은 두 상품 각 한 개지만, 이 모양에 항상 두 후보를 한 개씩 청구하면
모델의 종류 혼동이나 한 상품이 두 트레이에 걸친 경우도 두 상품으로 바뀔 수 있다.
이번 코드에서는 이 자료를 자동 정답 처리하지 않았다. 실제 OPEN의 각 등록무게·재고와
두 완제품의 외부 저울 무게, 한 개씩 손 접촉 없이 꺼낼 때 채널·층 전체 감소를 대조해야 한다.

## 5. 진단 자료 보강

후속 YAML의 트리거 trace에 다음을 저장한다.

- `active_products`: 판정 당시 상품별 등록무게·재고·class 매핑. 미청구 상품의 실제
  등록무게를 과거 fixture로 추정하던 한계를 없앤다.
- `loadcell_samples`: 입력 그대로의 시각·채널 값. 무게 분석기 재실행에 쓴다.
- `channel_weight_events`: 채널 번호가 붙은 변화량·세그먼트. 기존 평탄한 세그먼트만으로
  어느 트레이의 변화인지 잃던 부분을 보존한다.
- 시작 무게가 불안정하면 `freezer_weight_baseline_unstable:chN`, 두 트레이 PARTIAL의
  정체성 충돌로 모두 제외되면 `freezer_multi_tray_identity_collision`을 기록한다.

이는 다음 실행부터의 기록이다. 이미 받은 YAML에 누락된 원본 샘플·OPEN 값을 만들어
넣지 않았다. bbox·모델 confidence 컷이나 상품 class를 바꾸는 새 필터도 추가하지 않았다.

## 6. 변경과 검증

- `ledger/freezer_vision_identity.py` 신규, `ledger/settler.py` 연결: 정체성·수량 보존과
  공유 관측 순서의 유일 대응, 두 트레이 충돌의 층 합산 복구, 마지막 재solve 보호.
  클래스 번호·상품 이름 하드코딩 없음.
- `service/pipeline.py`, `ledger/archive.py`: 원본 입력·상품 스냅샷 및 진단 기록.
- `tests/test_freezer_sessions_20261130.py` **64건**과 fixture 추가. 저장 4세션,
  원본 불변·보고 무게 보존, 수량·재고·안정·방향·carried·근접 경계, 정상 같은 상품 두 개,
  공유 순서·하강 겹침·모호한 대응 거부, 전량 반납 상쇄, 미해결 ses-5, 층 합산의
  유일 조합·같은 SKU 대안·안정 끝점 누락·다른 층 변화·혼합 이동 가드,
  합산 복구 뒤 같은 층 반납·추가 취출·재취출을 검증한다.
- 전체 **928 passed, 25 skipped (953 collected)**. 변경 Python 파일 Ruff 통과.
- 같은 상품 목록·기본 프로파일·교차존 설정으로 로컬 **56세션**을 변경 전후 재정산했다.
  청구 또는 층 상태가 바뀐 것은 위 ses-2·10·13 세 세션뿐이고 **나머지 53세션은 동일**하다.
  ses-51·60과 기존 다개 청구 차단 결과도 유지됐다.
- 재생에서 미청구 상품은 이전 상품 목록으로 보완했고 재고는 12개 가정이다. 새 세 자료의
  용가리 460g·삼계탕 915g·핫도그 475g·닭발 200g은 같은 날 받은 YAML의 청구 항목과
  일치한다. 대패·매운오리의 실제 OPEN 값은 아직 확인하지 못했다.
- 장비 영상 재추론·실기 재시험·배포는 하지 않았다. 저장 자료에서 고친 두 건과
  여전히 측정·배정 확인이 필요한 한 건을 구분한다.

## 7. ses-5 후속: 트레이 배정이 안 되면 층 합산으로 확인

기존 중복 가드를 단순히 없애면 같은 상품이 두 트레이에 걸쳐 잡힌 경우 두 번 청구할
수 있다. 대신 두 트레이 정체성 PARTIAL이 충돌해 모두 비청구가 된 이벤트에 한해,
트레이별 상품 배정을 생략하고 층 전체 후보·무게로 다시 확인하는 경로를 추가했다.

한 층만 크게 변했고, 두 채널이 모두 유의하게 감소했으며 안정 끝점·층 합계가 서로
맞아야 한다. 상품 크기의 반납 상승이 섞이면 적용하지 않는다. 전체 영상 3표 이상
후보는 정확히 두 종류이고, 두 후보 모두 기존 confidence 하한·재고·들고 온 상품
조건을 통과해야 한다. 적어도 한 후보에는 최종 취출 방향 3표 이상이 있어야 한다.
세 번째 후보를 숨기거나 후보 수를 물건 개수로 세지 않는다.

이 조건에서 각 후보의 수량을 0개부터 재고까지 비교한다. 즉 매운오리+대패뿐 아니라
매운오리만 두 개·대패만 두 개인 대안도 함께 확인한다. 기존 개수 게이트 안에서
**두 종류를 포함하는 조합이 하나뿐일 때만** PARTIAL로 복구한다. 한 종류만 맞거나
여러 조합이 맞거나 아무 조합도 맞지 않으면 비청구와 review를 유지한다.

기존 등록무게 750g/720g을 쓴 가상 측정 예시는 다음과 같다. 아래 1470g·1455g은
실제 ses-5의 측정값을 보정한 것이 아니라 새 경로를 검증하기 위한 조건이다.

| 층 감소량 | 가능한 조합 | 처리 |
|---|---|---|
| 1470g | 매운오리 1+대패 1만 게이트 통과 | 두 종류 PARTIAL 복구 |
| 1455g | 매운오리 1+대패 1, 대패 2 모두 통과 | 모호하므로 복구하지 않음 |
| 실제 1787.5g | 두 후보의 수량 조합 중 통과 없음 | 복구하지 않음 |

실제 ses-5는 `stable_channel_deltas`도 비어 있어 첫 안정 채널 조건부터 통과하지
못한다. `freezer_multi_tray_unresolved:stable_channel_evidence_missing` 사유를
남기며 **사용자가 알려준 두 상품 각 한 개로 자동 처리하지 않는다**. 실제 OPEN의
등록무게와 포장째 외부 저울 값, 손을 뗀 단품 취출 감소량을 확인해야 이 사례까지
해결할 수 있다. 시작 세 샘플의 25g 폭만으로 합계 317.5g 차이를 설명할 수는 없다.

이 경로의 조건·모호성·가상 복구 15건을 추가했고, 저장 56세션의 청구·층 상태 변화는
기존 보완의 ses-2·10·13 세 건으로 유지됐다. 실제 ses-5의 청구 결과는 여전히 빈 값이다.

## 8. 합산 복구가 기존 로직에 미칠 영향과 검증 한계

새 `recover_unassigned_trays()`만 켠 결과와 끈 결과를 같은 저장 56세션에서 비교했다.
청구·층 상태 차이는 0건이었다. **새 경로가 성공적으로 복구한 실기 세션도 0건**이다.
따라서 앞 절의 전체 보완 전후 비교나 이번 비교를 새 합산 복구의 실기 정답률·안전성
입증으로 해석할 수 없다. 기존 상품 목록·재고 가정을 사용한 저장 판정 재생이다.

기존 청구가 있는 이벤트에는 적용하지 않고, 여러 층이 크게 변했거나 두 음수 채널의
안정 근거가 부족하거나 반납 상승이 섞인 경우에도 적용하지 않는다. 기본 개수 게이트와
반납 코드는 바꾸지 않았다. 합산 복구 후 같은 층에서 매운오리 반납·대패 반납·전량 반납·
추가 취출·반납 후 재취출이 이어지는 가상 시나리오 5건을 추가했다. 다섯 경우 모두
예상 잔여 수량과 일치하고 원본 이벤트도 유지됐다.

남는 위험은 후보·무게의 입력 오류다. 예를 들어 실제 매운오리 두 개가 1500g이지만
측정 감소가 1470g이고 대패도 잘못 인식됐다면, 750g+720g 조합만 기존 게이트를 통과해
두 종류로 복구될 수 있다. 이는 가능한 실패를 설명하는 가상 상황이며 관측된 실기
사고가 아니다. **주어진 후보·등록무게에서 해가 하나라는 사실은 실제 두 종류 취출의
증명이 아니다.** 등록무게 오류, 누락된 실제 상품 후보, 가림에 따른 종류 혼동이 있으면
오청구가 가능하다. 현재 코드는 두 종류 모두에 취출 방향 근거를 요구하지도 않는다.

또 보존 범위는 복구 이벤트 하나가 아니라 층 전체의 마지막 재solve다. 반납·net 보정은
앞에서 실행되지만, 여러 동작이 이어지는 모든 패턴을 검증한 것은 아니다. 이번 5건에서
충돌은 발견되지 않았고 더 복잡한 실기 동작의 안전성은 아직 확인하지 못했다.

현재 로컬 코드는 조건을 만족하면 PARTIAL을 실제 청구에 포함하는 구조이며 별도
진단 전용 모드가 아니다. 장비 배포는 하지 않았다. 새 합산 복구를 실기에서 검증할 때는
정확한 등록무게·외부 저울 값과 함께 정상 복구 및 같은 상품 반복 취출의 결과를 확인해야 한다.

---

<a id="freezer-repeat-20261130"></a>

# 2026-11-30 동일 테스트 재시험 — ses-1·2·3 (16:56~17:02)

대상은 ses-1-1796025362, ses-2-1796025631, ses-3-1796025715와 16:56~17:02 로그다.
사용자의 “동일 테스트”를 직전 ses-5·10·13과 순서대로 대응했다. 정답은 매운오리·대패
각 1개, 핫도그 1개·용가리 2개, 삼계탕 3개·핫도그 1개다. 기준 코드는 `10cd60e`다.

이번 자료에는 앞서 보강한 `active_products`, `loadcell_samples`, `channel_weight_events`가
실제로 저장돼 있다. 따라서 단순히 이전 코드가 적용되지 않은 문제로 설명할 수 없다.
해당 상품 스냅샷과 저장 비전 후보·방향을 사용해, 수정 전 로컬 코드에서도 세 오답을
재현했다. 이전 수정이 특정 판정 상태에 의존했고, 올바른 PARTIAL의 마감 교체까지
다루지 못한 로직 결함이다.

## 1. 이전 테스트와 이번 테스트의 차이

| 같은 취출 동작 | 직전 자료의 실패 경로 | 이번 자료의 실패 경로 | 이번 수정 후 재생 |
|---|---|---|---|
| 매운오리 1+대패 1 | ses-5: 두 큰 음수 채널이 각각 매운오리 PARTIAL → 충돌로 모두 제외. 합계 1787.5g | ses-1: 큰 음수 채널 하나 −1475g. 세그먼트 재시도에서 매운오리 2개 COMPLETE → 대패 후보 기각 유지 | 매운오리 1+대패 1, PARTIAL |
| 핫도그 1+용가리 2 | ses-10: 앞 층 용가리 1, 뒤 층 닭발 5 → 뒤 청구 제거. 이전 보완은 뒤 용가리 복원 뒤 앞 핫도그 연결 | ses-2: 앞 층 용가리 1, 뒤 층 핫도그 2로 서로 뒤바뀜. 이전 보완의 선행 조건 불충족 | 핫도그 1+용가리 2, 두 층 PARTIAL |
| 삼계탕 3+핫도그 1 | ses-13: 첫 삼계탕 2개가 닭발 9개, 다음 삼계탕 1개 정상. 이전 보완은 첫 두 개 복원 | ses-3: 트리거가 이미 삼계탕 3개를 맞힘. CLOSE가 오리로스 4+닭발 3으로 교체 | 삼계탕 3+핫도그 1, 삼계탕 층 PARTIAL |

직전 자료를 수정 후 재정산한 결과와 이번 기기에서 나온 결과는 구분한다. 직전 ses-10·13은
이전 코드로 저장 후보 재생에서 정답과 일치했지만, 같은 동작의 영상 득표·무게·트리거 병합
모양이 바뀌면 기존 조건에서 빠졌다. 저장한 사례를 통과한 것으로 동작 전체가 해결됐다고
판단할 수 없었고, 이번에는 다른 실패 경로까지 같은 계약으로 다룬다.

## 2. ses-1: 안정 채널보다 세그먼트 재시도 결과를 우선한 문제

실제 등록값은 매운오리 750g·대패 720g이다. 전체 영상은 대패 56표·매운오리 27표·
핫도그 23표였고, 최종 취출 방향에는 매운오리 15표·대패 12표가 있다. 핫도그는 반납
방향 후보 9표다. 후보마다 물건 하나를 의미하지 않으며, 이 방향 근거를 종류 연결에 쓴다.

큰 채널의 분석 변화와 안정 끝점 차는 둘 다 −1475g, 작은 다른 채널은 −10g이다.
매운오리 2개(1500g)는 상품 채널과 25g 차이로 두 개의 기본 게이트 20g을 실패한다.
하지만 세그먼트 합 `+25−1515=−1490g`으로 재시도하면 10g 차이라 COMPLETE가 된다.
CLOSE는 층 전체 1485g에서도 이 두 개가 15g 차이로 맞는다고 보고, 영상 1위 대패를
`rejected_by_judgment`로 제외했다. 실제로는 안정 상품 채널 1475g에서 매운오리+대패
1470g이 5g 차이로 유일하게 맞는다.

이제 `recover_take_supported_combo()`가 한 층의 안정 상품 채널에서 기존 한 SKU ×N이
맞지 않는 경우를 확인한다. 두 후보 모두 전체 영상 자격과 취출 방향 3표 이상이 있어야
하며, 같은 SKU 여러 개를 포함해 수량 조합을 비교한다. 분석 채널·안정 끝점 어느 쪽에서든
다른 해가 있으면 복구하지 않는다. 두 종류 조합 하나가 양쪽을 모두 설명할 때 PARTIAL로
보존한다. 세그먼트 재시도 COMPLETE라는 상태만으로 맞는 대안을 기각하지 않는다.

이전 두 트레이 비청구 복구와 적용 상황이 다르다. 이전 ses-5의 1787.5g 기록은 여전히
맞는 수량 조합과 안정 채널 기록이 없어 미해결이다. 이번 실제 등록값으로도 두 상품
합계는 1470g이며, 이전 감소량을 임의로 고쳐 정답으로 만들지는 않았다.

## 3. ses-2: 앞뒤 상품 배정이 뒤집혔는데 복구 진입 조건에서 탈락

4층 상품 채널 −445g에서 핫도그 475g은 30g 차이, 용가리 460g은 15g 차이다.
영상은 핫도그 56표·용가리 11표였지만 기본 무게 게이트 때문에 용가리 1개가 됐다.
5층 상품 채널 −956.7g에서는 핫도그 2개 950g이 잘 맞아 핫도그 2개가 됐다.
용가리 2개 920g은 36.7g 차이로 기본 두 개 게이트를 넘었다.

두 층 모두 최종 취출 후보가 핫도그 18표·용가리 5표이고 `take_order=[95,98]`이다.
4층 하강은 1796025637.927~5638.806, 5층은 5639.528~5643.608로 앞뒤가 분리된다.
이전 `resolve_shared_take_order()`는 뒤 층이 먼저 `freezer_vision_count_preserved`가 된
경우만 보았다. 이번에는 뒤 층 영상 1위와 원 청구가 모두 핫도그여서 그 복원이 없었고,
앞뒤 종류 연결도 실행되지 않았다.

이제 특정 전략 이름에 의존하지 않고, 두 영상의 같은 두 종류 취출 순서와 두 층의
분리된 하강을 함께 확인한다. 전체·방향 후보 자격, 같은 무게대, 안정 채널을 확인하고
앞 한 개·뒤 다개 가설을 각각 기존 개당 근접 폭 `2×gate×n`으로 검증한다. 핫도그 한 개는
30g 이내, 용가리 두 개는 60g 이내다. 뒤 수량은 기존 청구 개수와 같아야 하며, 앞뒤
원 청구 종류도 이 두 종류 안이어야 한다. 유일한 대응이면 두 층의 종류를 함께 PARTIAL
보정한다. 방향 후보가 세 종류이거나 순서가 불일치하거나 하강이 겹치면 적용하지 않는다.

같은 층의 다른 유의한 동작이 이 구간 이전/도중에 있으면 연결하지 않는다. 이후 반납은
기존 시간순 반납 정산에 넘긴다. 프레임 번호를 로드셀 시각으로 환산하거나 취출 표 수를
개수로 센 것은 아니다.

## 4. ses-3: 이미 맞힌 삼계탕 세 개를 CLOSE가 다른 일곱 개로 교체

5층은 삼계탕 29표로 전체 1위이고 최종 취출 방향도 삼계탕 8표 하나뿐이다. 트리거는
삼계탕 3개 PARTIAL이었다. 안정 상품 채널 2705g과 등록 합계 2745g은 40g 차이이며,
기존 세 개 near-gate 폭 50g을 통과한다.

CLOSE는 층 전체 2710g과 2745g의 차이 35g이 기본 세 개 게이트 25g을 넘자 조합을
다시 찾았다. 오리로스 4개·닭발 3개는 2700g으로 10g 차이여서 삼계탕을 대체했다.
이 두 후보는 전체 영상에는 각각 7표·10표가 있지만 최종 취출 후보에는 없었다.
이전 보호는 이미 다른 SKU 다개로 틀린 판정을 복원할 때만 붙어 있어, 원래 맞힌
삼계탕 3개에는 적용되지 않았다.

이제 `channel_supported_partial()`이 해당 층의 유일한 near-gate 청구를 마감에서
확인한다. 전체 영상 단독 1위·취출 방향 후보도 해당 상품 하나·안정 상품 채널·기존
near-gate 폭으로 수량이 확인되면 그 청구를 유지한다. 기본 게이트를 전역으로 넓히지
않으며, 다른 취출·반납이 있는 층은 이 검사로 보호하지 않는다. 반납 정산은 앞 단계에서
계속 적용된다.

## 5. 검증과 범위

- 새 fixture는 **이번 실제 OPEN 상품·재고·원본 로드셀**과 저장 후보를 사용한다.
  이전 목록에서 빠진 상품 무게를 추정하던 방식과 다르다. class는 기존 테스트처럼 1~12로
  정규화했고, 사용자 정답은 기대 결과에만 넣어 판정 입력과 분리했다.
- 수정 전 세 오답을 저장 판정 CLOSE 재생과 원본 로드셀 BOCPD→트리거→CLOSE 재생
  양쪽에서 재현했다. 수정 후 **6개 재생 모두 정답 상품·수량과 일치**한다.
  전체/방향 비전 후보는 저장값을 주입한다. 실제 AVI의 모델 재추론은 아니다.
- 같은 상품 여러 개가 실제로 맞는 경우·모호 조합·한 종류만 취출 방향에 있는 경우·
  안정 끝점 충돌·다른 층 변화, 순서 누락/불일치·무게 근접 폭 초과·세 번째 취출 후보,
  근거 없는 PARTIAL 유지 금지, 단품/전량 반납 6가지를 포함해 새 테스트 **29건**이다.
  전량 반납은 등록 합계가 아니라 해당 취출 채널 실측을 돌려놓는 가정으로 검증했다.
- 전체 **957 passed, 25 skipped (982 collected)**. 변경 Python 파일 Ruff와 diff 공백 검사 통과.
- 동일한 이전 상품 목록·기본 설정으로 저장 **59세션**을 수정 전후 비교했다. 청구·층 상태가
  바뀐 것은 이번 세 건뿐이고 기존 **56세션은 동일**하다. 이 광범위 비교는 과거 자료의
  미청구 상품 목록·재고 가정 한계를 그대로 가지며, 이번 세 건의 실제 스냅샷 재생과 구분한다.
- 코드에서 상품 이름·class·세션 번호를 분기 조건으로 쓰지 않는다. bbox·confidence
  필터를 추가하거나 무게 원본을 수정하지 않았다. PARTIAL도 청구 품목에 포함된다.
- 실제 장비에 이번 변경을 배포하거나 영상을 새로 추론한 결과는 아니다. 후보 오인식과
  무게 오차가 동시에 생길 때 정답을 보장하지 않으며, 이전 ses-5의 불일치도 남아 있다.

---

<a id="freezer-review-20261201"></a>

# 2026-12-01 단순 취출 재검토 — ses-7·10·11

**1~7번은 코드 수정 전 검토 기록이다. 이후 실제 반영한 범위와 검증은 8번에 있다.**
기준 코드는 `9cce95e`다. 사용자가 이번 요청에서는 “냉장 테스트”라고 표현했지만,
저장된 전략·방향 증거·정산 노트는 냉동 경로다. 아래 분석은 실제 실행된 냉동 로직을
대상으로 하며, 물리 장비 종류나 냉장 설정을 바꾼 것은 아니다.

자료는 ses-7-1796083290, ses-10-1796083545, ses-11-1796083645 YAML과 첨부 로그다.
09:01로 시작하는 로그 두 개는 내용이 완전히 같은 ses-7 기록이다. ses-10은 처음에는
YAML과 로컬 재생으로 확인했고, 이후 추가 전달된 09:05:45 시작 실행 로그도 대조했다.
ses-10·ses-11 로그의 최초 판정과 CLOSE 결과는 각 YAML과 일치한다.
구조화한 수치·트레이별 재생·실험 결과는 [검토 데이터](docs/freezer_review_20261201.json)에 남겼다.

## 1. 이번 세 건은 전체 무게보다 후보 손실과 트레이 배정이 먼저 문제다

| 세션 | 사용자 정답 | 실제 결과 | 정답 상품의 등록무게 합 | 세션 전체 실측 감소 | 차이 |
|---|---|---|---:|---:|---:|
| ses-7 | 삼계탕 1 + 용가리 1 | 무청구 | 1375g | 1385g | +10g |
| ses-10 | 핫도그 1 + 오리로스 1 + 삼계탕 1 | 핫도그 2 + 삼계탕 1 | 1915g | 1907.5g | −7.5g |
| ses-11 | 간장 1 + 치킨너겟 1 + 청양 1 + 오리지널 1 | 청양 2 | 2280g | 2293.75g | +13.75g |

ses-7의 상품 취출 층은 1375g으로 정답 합과 정확히 같고, 다른 층의 작은 10g 변화가
전체 합에 추가된다. 이 비교는 사용자 정답을 기준으로 한 사후 점검이지 무게만으로
정답을 찾아냈다는 뜻이 아니다. 다만 이번 세 건을 “전체 무게가 크게 틀려서 불가피한 오답”으로
설명할 수는 없다. 개별 채널 무게를 상품 종류에 너무 강하게 연결하고, 영상 후보의 짧은
관측을 잃어버린 것이 확인된 실패 경로다. 채널 편차가 실제 하중 분산·접촉·측정 문제 중
무엇 때문인지는 이 자료만으로 확정하지 않는다.

## 2. ses-7: 두 종류를 봤지만 양쪽 트레이에 용가리를 반복 배정해 둘 다 제거

5층 채널은 −400g, −975g이다. 등록값은 용가리 460g, 삼계탕 915g이다.
각 채널을 한 상품에 대응하면 각각 60g씩 어긋나지만, 두 채널 합계는 정확히 맞는다.
전체 비전 최종 후보에는 용가리 4표·삼계탕 4표가 모두 있고, 동률에서 결합 confidence가
높은 용가리가 앞선다. 같은 후보 풀을 각 트레이에 적용한 로컬 재생은 다음과 같다.

```text
−400g → 용가리 1 PARTIAL
−975g → 용가리 1 PARTIAL
동일 종류 PARTIAL 충돌 → 두 개 모두 제외 → NO_DETECTION
```

기존 `recover_unassigned_trays()`도 해결하지 못한다. 기록된 +235g 세그먼트가
혼합 동작 가드에 걸린다. 이를 통과시켜도 삼계탕 결합 confidence 0.687이 복구 전용
0.8 기준에 못 미치고, 최종 취출 방향 후보가 비어 있다. 전체 비전에서는 이미 통과한
삼계탕을 CLOSE 복구에서 더 강한 기준으로 다시 제외하는 구조다.

최종 방향 후보가 비었다고 bbox가 안 움직였던 것은 아니다. top의 클래스별 이동 진단에는
삼계탕 68~79프레임, 용가리 129~139프레임의 취출 방향 구간이 있다. 하지만 방향 후보
생성은 confidence 통과 관측만으로 궤적을 다시 만든다. 저장된 삼계탕 4개 top 관측의
중심 이동은 약 8.5px로 20px 기준보다 작다. 용가리 top 관측은 약 21px 이동하지만
설정된 300px 경계를 넘지 않았고, side는 통과 관측이 1개뿐이다. 이동 진단과 최종
방향 후보가 서로 다른 관측·조건을 사용해, 유효한 전체 후보가 취출 증거를 잃었다.

또한 기존 복구 가드를 모두 느슨하게 해도 **무게 해가 유일하지 않다**. 1375g에 대해
삼계탕 1+용가리 1은 1375g, 용가리 3은 1380g이며 둘 다 기존 수량 게이트를 통과한다.
따라서 합산 무게만 맞추거나 허용오차만 넓히는 수정으로 해결됐다고 할 수 없다.
서로 다른 취출 구간에서 관측된 종류를 먼저 보존해야 한다.

## 3. ses-10: 오리로스는 잡혔고 방향 후보에도 있는데 판정 입력에서 사라졌다

4층 전체 비전 집계는 핫도그 70표, 삼계탕 22표, 오리로스 6표다.
오리로스는 결합 confidence 0.912이고, side 개별 검출도 최대 약 0.945다.
그런데 전체 영상 득표 상대 기준(`rejected_by=share`)에서 제외돼 판정 후보에는
핫도그·삼계탕만 전달됐다. 같은 기록의 **최종 취출 방향 후보에는 오리로스 4표가 있다.**
현재 `JudgmentContext`의 상품 선택 입력은 전체 후보여서 이 방향 근거를 사용하지 못한다.

4층 두 채널의 감소는 477.5g·510g이다. 핫도그 등록값 475g은 첫 채널과 2.5g,
오리로스 525g은 둘째 채널과 15g 차이다. 올바른 후보가 있으면 현재 무게 기준으로도 맞는다.
하지만 첫 채널은 핫도그 COMPLETE, 둘째는 핫도그 PARTIAL이 된다. 후보 소진 재시도에도
오리로스가 없어서 개선되지 않고, 중복 PARTIAL은 제외된다. 이후 `recover_partial_count()`가
남은 핫도그 1개를 층 전체 987.5g에 맞춰 **2개로 늘린다**. 핫도그 두 개 950g과의 37.5g
차이를 수량 복구의 50g 허용폭이 받아들였다. 원래 미확정이었던 둘째 채널을 첫 상품의
추가 한 개로 바꾼 것이다.

추가 실행 로그에서도 이 순서가 확인된다. 09:06:08.214의 4층 트리거 완료는
핫도그 **1개 PARTIAL**, 09:06:14.421의 FINALIZED에는
`zone4:freezer_partial_count_from_weight:class4:count=2:zone_delta=-987.5g`가 기록됐다.
이어 09:06:14.422의 CLOSE 결과가 핫도그 **2개**다. 모델이 처음부터 핫도그 2개를
확정한 것이 아니라 후단 수량 보정이 증가시킨 것이다. 로그의 5층 runner-up에 나타나는
오리로스 6표와 4층의 후보 탈락은 구분하며, 4층 `share` 탈락·취출 4표는 YAML로 확인했다.

원인 확인용 임시 재생에서는 무게를 수정하지 않고, “취출 방향 3표 이상이며 전체 영상에서
share만으로 탈락한 기존 후보”를 판정 풀에 함께 전달했다. 이 기록에서는 오리로스 6표가
복원됐고, 원본 로드셀→트리거→CLOSE 결과가 **핫도그 1+오리로스 1+삼계탕 1**로 바뀌었다.
이는 후보 전달 결함을 확인하는 실험이며, 이 규칙을 전 세션에 적용해 검증했거나 배포한 것은 아니다.

## 4. ses-11: 간장도 충돌로 사라지고, 치킨너겟·오리지널은 후보 확정 전에 탈락

1층 채널은 −835g·−401.25g, 합계 −1236.25g이다. 간장 720g+치킨너겟 500g과
합계 차이는 16.25g이다. 전체 최종 후보에는 간장 58표, 매운오리 29표, 핫도그 11표,
청양 8표만 남았다. 치킨너겟 없이 같은 풀을 양쪽 채널에 적용해 간장 1 PARTIAL이
두 번 나오고, ses-7과 같은 중복 제거로 1층 청구가 모두 사라졌다.

2층 채널은 −527.5g·−530g이다. 청양과 오리지널의 등록무게가 **둘 다 530g**이므로
무게로 둘을 구별할 수 없다. 오리지널이 후보에서 빠진 상태에서 청양이 각 채널에
한 번씩 COMPLETE로 배정돼 청양 2개가 된다. 이는 CLOSE가 뒤늦게 바꾼 것이 아니라
트리거부터 잘못 배정된 결과다.

| 실제 상품 | confidence 기준 통과 후 유효표 | 최종 후보 탈락 사유 | 확인된 원래 검출 |
|---|---:|---|---|
| 치킨너겟(8) | 1표 | `ratio` | side 1프레임, 개별 confidence 약 0.712 |
| 오리지널(11) | 2표 | `share` | top 2프레임, 개별 confidence 약 0.861·0.890 |

둘 다 이동 진단에는 더 긴 관측과 취출 방향 구간이 있다. 따라서 “모델에 전혀 안 나왔다”는
설명은 틀리다. 반대로 이동 진단의 모든 관측이 충분한 분류 confidence를 가졌다고 말할 수도 없다.
현재 저장 `frame_detections`는 공간 필터·confidence 기준 통과분만 포함하며, 탈락한 관측의
개별 confidence/bbox 전체는 없다. confidence를 낮췄을 때 어떤 후보가 추가될지는 지금의
저장 후보 재생만으로 검증할 수 없다. 이 자료에서 네 상품을 안정적으로 구분했다고 단정하지 않는다.

## 5. 이전 수정이 계속 다른 사례에서 빠지는 이유

이전 수정은 이미 확정된 전체·방향 후보를 이용하는 CLOSE 보완이었다. 단일 큰 채널,
후보 두 종류, 특정 PARTIAL 상태, 두 층의 앞 한 개·뒤 다개 등 조건이 맞을 때 복구한다.
이번에는 후보 생성 단계에서 종류가 없어지거나, 두 큰 채널의 개별 무게가 어긋나거나,
같은 무게의 두 상품을 모두 COMPLETE로 중복 배정한다. 후단 보완에 들어오기 전의 문제다.

기존 재생 테스트는 `_run_vision`을 저장된 최종 후보로 대체했다. 그 테스트로 정산 변경과
원본 로드셀 처리는 확인했지만, confidence→방향→득표 점유율에서 실제 상품이 탈락하는
경로까지 검증한 것은 아니다. 과거 테스트 통과를 “비슷한 행동 전체 해결”로 해석할 수 없다.

## 6. 공통 수정 방향 — 상품 종류는 취출 구간, 무게는 수량·합계 검증

1. **후보를 취출 구간별로 만들고 끝까지 전달한다.** 전체 영상에서 오래 보인 상품과
   짧게 꺼낸 상품을 득표 점유율로 직접 경쟁시키지 않는다. 이동한 bbox의 구간별로 종류
   후보와 지지 관측을 남기고, 후보 탈락 사유·카메라·구간을 트리거와 CLOSE가 함께 사용한다.
   ses-10처럼 기존 취출 방향을 통과한 후보가 전체 점유율 때문에 유실되는 전달 경로를 먼저 고친다.

2. **궤적과 종류의 confidence를 따로 다룬다.** 낮은 confidence 관측은 이동 연결에 쓸 수
   있어도 그 라벨을 자동 청구하지 않는다. 같은 구간의 확실한 분류 관측과 이동 연속성을
   함께 평가한다. 취출 방향 이동과 경계 통과도 구분해 보관한다. 경계를 못 봤다는 이유로
   이동 근거 전체를 없애지 않되, 이동만으로 물건이 실제 장비 밖으로 나갔다고 단정하지 않는다.

3. **여러 트레이의 배정을 한꺼번에 검토한다.** 각 트레이에 같은 영상 1위를 독립적으로
   반복 배정한 후 지우는 흐름을 바꾼다. 취출 구간에서 확보한 종류를 함께 놓고 개수 가설을
   비교하며, 개별 채널이 맞지 않아도 층 합계가 맞으면 그 근거를 사용한다. 채널 하나를
   무조건 물건 하나로 보지 않는다. 상품 종류는 보이지만 개수나 층 배정이 불분명한 상태도
   보존해, 근거 없는 같은 상품 추가나 전체 삭제로 바꾸지 않는다.

4. **수량 보정·CLOSE·반납이 같은 근거를 사용한다.** 미확정인 다른 취출 구간이나 다른 종류
   후보가 남아 있으면 층 전체 무게를 남은 한 SKU의 추가 수량으로 흡수하지 않는다.
   CLOSE는 무게 잔차를 줄이려고 종류를 교체하지 않는다. 이후 반납은 앞서 만든 취출 이력과
   연결하고, 잠깐 반대 방향으로 움직이거나 양수 무게 세그먼트가 있었다는 이유만으로 반납
   확정/취출 전체 제외를 하지 않는다. 실제 안정 무게 증가와 반납 방향·이력 대응을 함께 본다.

“비전 우선”은 전체 득표 1위가 모든 물건을 대표한다는 뜻이 아니다. bbox·트랙·프레임 수를
상품 개수로 바로 세는 것도 아니다. 같은 물건의 여러 라벨·두 카메라 중복·겹친 영상·
들고 이동한 상품을 별도 구매로 늘리지 않으면서 **서로 다른 동작의 종류 근거를 보존**하는 것이 목표다.
냉동의 이 공통 경로를 바꾸되, 냉장처럼 무게 식별력이 있는 프로파일에 일괄 적용하지 않는다.

검증에는 이번 단순 취출뿐 아니라 같은 상품 2·3개, 같은 무게의 다른 상품, 한 상품이 두 트레이에
걸친 경우, 짧은 취출, 들고 다음 층으로 이동, 일부·전량 반납, 취출+반납 혼합, 중복·순서 역전
트리거를 포함해야 한다. 원본 로드셀과 저장 후보 재생에 더해 **후보 생성 전 관측부터의 재생**이
필요하다. 원본 영상 또는 충분한 프레임 관측이 없는 기록은 그 부분의 검증 한계를 표시한다.

## 7. 이번 검토에서 실제 확인한 범위

- 실제 OPEN 상품 스냅샷·저장 판정을 사용한 CLOSE 재생 3건과 원본 로드셀 BOCPD→트리거→
  CLOSE 재생 3건에서 현재 세 오답을 모두 재현했다. 기존 이벤트는 변경되지 않았고,
  원본 재생의 delta와 `freezer_movement`도 저장값과 일치했다.
- ses-10 후보 전달 실험 1건에서 무게 변경 없이 정답과 일치했다. ses-7은 기본 수량 게이트에
  두 무게 해가 있음을 별도로 확인했다. 사용자 정답은 결과 비교에만 사용했다.
- 비전 모델을 다시 실행하지 않았다. 라이브 설정 전체가 아카이브에 있지 않아 재생은 저장
  비전 후보와 현재 기본 판정·정산 설정을 사용했다. 세 오답 재현은 확인했지만 설정 전체의
  동일성을 주장하지 않는다.
- 이번 작업의 저장 변경은 검토 문서와 JSON이다. 판정 로직 수정·장비 배포·새 개선의
  회귀 검증 완료를 의미하지 않는다.

## 8. 코드 반영 — 취출 후보 전달·트레이 공동 배정·반납 연결

사용자의 후속 요청에 따라 위 검토 중 확인 가능한 공통 경로를 코드에 반영했다.
상품 번호·이름·세션 ID를 분기 조건으로 사용하지 않는다. 냉동 음수 취출에 적용하며
냉장 판정, 원본 로드셀 값, 모델 confidence 진입 기준은 변경하지 않았다.

### 바뀐 처리

1. **취출 구간을 별도로 보존한다.** `TakeWindow`에는 카메라·종류·시작/종료 프레임·
   이동 관측 수·confidence 통과 표 수가 들어간다. 원래 트랙의 전체 관측으로 방향 이동을
   확인하고, 그 구간에 기존 confidence 기준을 통과한 서로 다른 프레임이 2개 이상 있어야
   종류 근거로 쓴다. 정지·held 트랙은 제외한다. 취출 이동 구간은 경계 통과 여부와 별도로
   보관하지만 기존 반납 `action_frames()`의 경계·방향 조건은 유지한다.

2. **전체 영상 점유율 때문에 떨어진 취출 후보를 전달한다.** 위 구간 또는 기존 취출 방향
   3표 이상이 뒷받침하면 `share`로만 탈락한 후보를 판정 풀에 복원한다. 후보의 원래 득표·
   결합 confidence·head 정보는 유지한다. `ratio`, `no_motion`, `conf_floor` 탈락을
   이 경로로 통과시키지 않는다. `share`가 먼저 기록돼 숨겨진 결합 confidence 하한도
   다시 확인한다. ses-10 오리로스와 ses-11 오리지널의 후보 유실을 이 경로에서 보완한다.

3. **안정된 음수 채널들을 함께 검토한다.** `resolve_take_windows()`는 기존 혼합 취출·반납
   분해 뒤에 실행한다. 두 개 이상 음수 채널이 있고 시작/끝 안정값과 분석값이 일치해야 한다.
   종류마다 같은 카메라 안에서 서로 겹치지 않는 이동 구간이 있어야 별개 종류 근거로 쓴다.
   채널별 가능한 수량 배정 중 이 근거를 더 많이 설명하는 배정을 우선하되, 같은 수준의
   답이 둘 이상이면 바꾸지 않는다. 개별 채널이 맞지 않을 때는 구간으로 확보한 모든 종류를
   포함하는 층 합계 수량 조합을 확인한다. 무게를 맞추려고 일부 후보를 숨기지 않는다.
   두 측정 기준 모두 기존 `15+5×(n−1)` 개수 게이트를 사용하고 재고·탐색 상한을 지킨다.
   프레임/트랙/채널 수를 상품 개수로 직접 바꾸지 않는다. 변경 결과는 PARTIAL이다.

4. **두 트레이의 충돌로 전부 지워진 경우 확인된 한 종류를 남긴다.** 공동 배정도 불명확하면
   해당 층의 첫 큰 동작에 한해, 전체 영상 단독 1위이면서 새 취출 구간에서 3표 이상 확인된
   종류를 1개만 보존한다(`freezer_take_identity_minimum`). 설명되지 않은 감소는
   `freezer_unbilled_weight_drop` 노트와 PARTIAL 상태로 남긴다. 앞선 같은 층의 취출·반납이
   있으면 들고 있던 상품을 다시 청구할 가능성이 있어 이 복원을 하지 않는다. ses-11 간장은
   복원하지만, 치킨너겟 1표를 수량 맞추기용으로 추가하지 않는다.

5. **후단 수량 복구가 미확정 트레이 무게를 흡수하지 않게 한다.** 둘 이상의 음수 채널에
   다른 종류의 취출 후보가 남아 있으면, 남은 한 SKU를 층 전체 무게로 늘리는
   `recover_partial_count()`를 막는다. 위 최소 1개 보존도 추가 수량으로 늘리지 않는다.
   공동 배정 결과는 반납·순무게 처리를 거친 후 마지막 CLOSE 종류 교체에서 보존한다.

6. **같은 층의 한 묶음 전량 반납도 연결한다.** 단품·다른 층 반납은 기존 매칭을 계속 쓴다.
   여러 종류를 한꺼번에 돌려놓아 종류 선택이 모호한 경우, 새 취출 구간이 저장된 한 묶음만
   있었고 중간의 큰 동작이나 일부 차감이 없으며, 알려진 종류가 모두 반납 영상에 보이고,
   취출·반납 각각 분석값과 안정된 시작/끝 차이가 기존 25g 범위에서 일치하고,
   두 동작끼리도 분석값과 안정값 각각 총량 복원을 확인하면 묶음 전체를 차감한다.
   다른 층, 여러 취출 묶음, 일부 종류 미관측, 불안정 기준점, 부분 반납에는 적용하지 않는다.
   반납 안정값 누락·비정상 값·분석값과의 불일치도 이 보완 경로에서는 제외한다.
   예를 들어 ses-7의 두 상품을 함께 원래 층에 돌려놓는 1375g 반납도 새 청구가 남지 않는다.

새 구간은 `freezer_movement.take_windows`로 저널/YAML에 함께 저장한다. 예전 파일에 필드가
없으면 빈 구간으로 읽어 기존 처리를 유지한다. 이전 YAML 재생에서 새 구간을 복원한 것과
실제 장비에서 새 코드를 실행한 것은 구분한다.

### 저장 자료 재생 결과와 남은 문제

| 세션 | 수정 전 | 수정 후 | 판정 범위 |
|---|---|---|---|
| ses-7 | 무청구 | 삼계탕 1 + 용가리 1 | 사용자 정답 일치, 상품 층 PARTIAL |
| ses-10 | 핫도그 2 + 삼계탕 1 | 핫도그 1 + 오리로스 1 + 삼계탕 1 | 사용자 정답 일치, 기존 경쟁 후보로 층 상태 review |
| ses-11 | 청양 2 | 간장 1 + 청양 1 + 오리지널 1 | 치킨너겟 누락은 남음. 두 층 PARTIAL, 1층 미설명 감소 약 516.25g |

ses-11을 해결 완료로 보지 않는다. 치킨너겟은 기존 confidence 기준 통과 관측이 1회뿐이고
후보 탈락 사유도 `ratio`다. 이번 변경은 그 기준을 낮추지 않는다. 낮은 confidence의 개별
관측 원문이 저장돼 있지 않아, 추가로 완화했을 때 다른 상품 오검출이 얼마나 들어오는지도
이 자료로 검증할 수 없다. 추가 모델/관측 검증 없이 정답 라벨을 판정 입력에 넣지 않았다.

### 다른 로직과의 충돌 검증

- 새 fixture는 실제 상품·재고 스냅샷, 원본 로드셀, confidence 통과 관측, 이동 구간 진단이다.
  원본 비전의 득표·탈락 사유를 재집계로 확인하고 새 후보 전달과 BOCPD→트리거→CLOSE를
  재생했다. 저신뢰 bbox 전체와 영상이 없으므로 모델/트랙 재추론 검증은 아니다.
- 같은 상품 반복 취출, 다른 종류의 동일 무게, 구간 중첩/카메라 불일치, stock=0, 모호 배정,
  반대 부호 채널, 불안정 끝점, 이전 반납 이력, 냉장 프로파일, 단품의 같은 층/다른 층 반납,
  전량 묶음 반납, 기존 저널 왕복과 원본 이벤트 불변을 검증했다.
- 묶음 반납의 추가 경계 검증에서 반납 안정값이 달라도 전체 차감되는 문제를 재현해
  수정했다. 반환 안정값 누락·비정상·불일치, 양쪽 안정값 간 불일치 및 ses-7 기반 CLOSE
  재현 5건을 추가했다. 정상 묶음 반납 테스트에도 양쪽 채널 안정값을 명시했다.
- 새 테스트 **68건**, 전체 **1025 passed, 25 skipped**. 변경 Python 파일 Ruff와
  `git diff --check`를 통과했다. 테스트의 반납 장면은 실측 취출 뒤 합성한 조건이며
  실제 반납 영상을 재추론한 결과와 구분한다.
- 실제 상품 스냅샷이 있는 **13세션**에서 저장 비전 자격·이동 진단을 사용해 원본 로드셀부터
  수정 전후 비교했다. 상품·층 상태가 바뀐 것은 이번 세 세션이고 나머지 **10세션은 동일**했다.
  비교 중 앞선 양수 동작의 후보를 재청구할 가능성을 발견해, 최소 한 개 복원에 앞선 같은 층
  동작을 확인하는 가드를 추가했다. 다른 세션 정답이 모두 확인됐다는 의미는 아니다.
- 별도로 저장된 판정만 CLOSE에 넣은 **69세션** 비교에서는 기존 결과 **68세션이 동일**했다.
  새 구간을 재구성하지 않는 이 비교에서는 ses-10의 잘못된 핫도그 수량 증가만 차단된다.
  오래된 상품 스냅샷이 없는 자료는 기존 비교용 상품 목록을 썼으므로 위 13세션 검증과 구분한다.
- 실제 장비 배포와 영상 모델 재추론은 하지 않았다. 구간이 잘못 연결되거나 모델이 같은 물건을
  다른 종류로 바꾸어 관측하면 오판정이 남을 수 있다. 새 방식의 실기 성능을 아직 확인하지 않았다.

<a id="freezer-simultaneous-20261201"></a>

# 2026-12-01 동시 취출 7세션 — 하중 연결·동시 종류·반납 보완

기준은 `7331cb6`이다. 사용자 제공 YAML 7개와 09:25~09:36 실행 로그를 대조했다.
ses-18의 삼계탕 `(90`은 클래스 9로 해석했다. 상품 이름이 기존 카탈로그와 다른 경우에는
사용자가 명시한 클래스 번호를 정답 기준으로 썼다. 정답 라벨은 테스트 평가에만 사용하며
판정 입력이나 상품별 예외에는 넣지 않았다.

이번 로그의 해당 트리거는 모두 `accepted=True`다. 확인된 실패는 후보 선택·수량 확대·
중복 제거·반납 연결에서 발생했다. 문 닫힘 이후의 지연 트리거 처리 코드는 이번에 변경하지 않았다.

## 1. 결과 — 전체 해결로 표시하지 않는다

아래는 저장된 confidence 통과 bbox, 당시 투표 자격, 이동 진단과 원본 로드셀을 사용한
재생 결과다. 실제 영상 모델 재추론이나 장비 재시험 결과가 아니다.

| 세션 | 사용자 정답 | YAML의 기존 청구 | 추가 수정 후 | 남은 문제 |
|---|---|---|---|---|
| 18 | 핫도그4×1 + 삼계탕9×1 | 핫도그4×1 | **4×1 + 9×1** | 상품·수량 일치, 삼계탕 층 PARTIAL |
| 19 | 대패3×2 + 오리지널11×2 | 매운오리2×2 | **2×2 + 11×2** | 오리지널 삭제는 해결. 3→2 종류 혼동은 남음 |
| 20 | 치킨너겟8×2 + 닭발12×2 | 1층 12×6 + 3층 12×2 | **12×2** | 잘못된 추가 6개 제거. 8×2 누락, 1층 미설명 감소 1000g review |
| 21 | 땡초5×2 + 오리로스1×2 | 육즙6×2 | **6×2 + 1×2** | 오리로스 복원. 5→6 종류 혼동은 남음 |
| 22 | 청양10×1 + 육즙6×2 + 오리지널11×1 | 용가리7×1 + 땡초5×2 + 11×1 | **10×1 + 5×2 + 11×1** | 청양 복원. 6→5 종류 혼동은 남음 |
| 25 | 대패3×2 취출 후 4층 전량 반납 | 매운오리2×2 | **청구 없음** | 취출3×2와 반납이 실제로 연결됨 |
| 26 | 대패3×2 + 핫도그4×2 | 청구 없음 | **3×2 + 4×2** | 상품·수량 일치, PARTIAL |

ses-19의 기존 출력은 첨부 YAML 기준 클래스 **2**다. ses-20은 추가된 6개 외에 3층 2개도
있어 세션 합계는 **8개**였다. ses-22는 청양뿐 아니라 만두도 사용자 정답 6과 달리 5로
청구됐다. 표는 이 차이를 숨기지 않고 기록한다.

## 2. 실제로 바꾼 공통 처리

### 동시 취출도 별개의 종류 근거로 사용

앞선 `TakeWindow` 공동 배정은 서로 다른 종류의 이동 구간이 시간상 분리돼 있어야 했다.
함께 꺼내면 두 구간이 겹치므로 이 조건만으로는 종류를 복원할 수 없었다.

`TakePair`를 추가했다. 같은 카메라의 같은 프레임에서 두 종류가 각자의 취출 구간 안에 있고,
기존 confidence 진입 기준을 통과한 박스가 서로 분리돼 있는 상태를 2프레임 이상 확인한다.
겹친 박스의 다른 라벨, 다른 카메라의 같은 장면, 한 프레임 관측은 이 증거가 아니다.
작은 박스 면적의 10%를 넘게 겹치는 쌍은 제외한다. 프레임 수를 상품 개수로 사용하지 않는다.
새 증거는 `freezer_movement.take_pairs`로 저널·YAML에 저장하며 구 파일은 빈 값으로 읽는다.

### 취출 직전의 작은 하중과 뒤이은 감소를 함께 확인

`freezer_episode.fold_initial_load()`는 첫 취출 전 같은 층의 작은 양수 변화가 있고,
반납 방향 근거가 없으며 바로 뒤의 안정된 감소와 같은 영상 창에 있을 때만 연결한다.
관측 상품 반 개 미만이어야 하고, 앞선 다른 취출이 있으면 적용하지 않는다.
상품 크기의 양수 변화에는 공유된 영상 근거를 요구한다. 저무게 선행 변화와 이어진 층간
전량 반납은 같은 비전 정체성과 실제 순변화까지 맞는지 확인한다.

- **ses-25:** `+30 −1490 = −1460g`. 정산용 취출 무게에서 대패 720g×2와의 차이가
  20g이 되어 기존 개수 게이트를 통과한다. 비전 1위 대패 22표를 유지하고, 4층 +1460g의
  대패 반납과 2개를 연결한다. 단순히 취출 청구를 지워서 0개로 만든 결과가 아니다.
- **ses-26:** `+125 −2550 = −2425g`. 서로 떨어진 대패·핫도그 박스가 top 7프레임,
  side 5프레임에서 함께 관측됐다. 두 종류를 모두 포함하는 수량 가설 중
  `720×2 + 475×2 = 2390g`이 기존 near 폭 안에서 유일하다. 차이 35g,
  4개 near 폭 `2×(15+5×3)=60g`이므로 COMPLETE가 아닌 PARTIAL로 보존한다.

원본 이벤트는 수정하지 않는다. 정산용 복사본에서 양수와 음수의 합계를 보존하며,
초기 안정값이 없었던 경우 보정 후 안정값을 임의로 만들어 넣지 않는다.

### 확인된 후보가 중복 제거와 수량 보정 사이에서 사라지지 않도록 연결

- **ses-18:** 삼계탕은 side 2회 관측과 이동 구간이 있지만 전체 득표 2/37로 탈락했다.
  이전 수정의 후보 복원 뒤에도 낮은 결합 confidence와 타 층 핫도그 중복 제거로 비청구가
  됐다. 이미 4층에서 무게가 확인된 핫도그 관측을 다시 쓰지 않고, 남은 취출 후보와
  5층 감소 890g을 검증한다. 삼계탕 915g×1만 near 폭 30g 안이므로 PARTIAL로 복원한다.
  전역 confidence 진입 컷을 낮춘 것이 아니라 이동·타 층 배정·순감소 근거를 추가한 복구다.
- **ses-19:** 오리지널 2개는 트리거에서 COMPLETE였다. 기존 수량 억제가 경계 통과 기반
  취출 후보에 없다는 이유로 삭제했다. 이제 반복 관측된 `TakeWindow`도 취출 종류 근거로
  인정하므로 확인된 오리지널을 지우지 않는다.
- **ses-20:** 3층에서 닭발 2개를 이미 확인한 같은 영상이 1층에도 있었다. 기존 중복 억제는
  두 청구의 개수가 같을 때만 작동해 1층 닭발 6개를 놓쳤다. 새 이동 근거가 있는 near-gate
  다개 청구는 개수가 달라도 확인한다. 기본 무게 게이트에 맞는 실제 별도 취출은 유지한다.
- **ses-21:** 같은 층의 `−80 −970 = −1050g`을 하나의 연속 감소로 검증한다.
  다른 층에 이미 배정한 같은 만두 관측을 재사용하지 않고, 남은 취출 근거의 유일한 수량인
  오리로스 525g×2를 복원한다. 다음 반납을 연결할 때도 이 합산 취출 이력을 사용한다.

`recover_unbilled_take()`는 최대 3종·12개·4096개 가설로 탐색을 제한하고, 같은 수준에서
여러 답이 가능하면 바꾸지 않는다. 수량은 기존 near 게이트로 검증한다. 복구는 PARTIAL이고
반납 차감은 계속 허용하며, 마지막 CLOSE 재판정이 다시 다른 종류로 바꾸지 않도록 보존한다.

### 반납으로 확정할 근거가 없는 양수 채널의 하중 해소

ses-22는 첫 2층 트리거가 `−540 +672.5g`으로 나뉘었다. −540g의 오리지널 1개는 확인됐지만,
+672.5g은 명시적 반납 방향이 없고 초기 안정값도 없으며, 앞선 취출의 반납으로 설명되지
않았다. 뒤의 −1200g을 따로 판정하면서 용가리 1개가 붙었다.

`fold_unmatched_tray_load()`는 같은 트리거의 확인된 취출을 유지한 채,
이 양수와 다음 같은 층 감소를 `+672.5 −1200 = −527.5g`으로 검증한다. 앞 영상 후보를
재사용하지 않고 새로 확보된 후보 중 기본 개수 게이트에 유일하게 맞는 청양 530g×1을
PARTIAL로 남긴다. 이것은 접촉 하중 가설을 조건부로 적용한 것이며 물리적 원인을 확정한
것은 아니다. 앞선 다른 취출, 가능한 반납 무게, 반납 방향, 안정된 양수 기준점, 모호 후보,
불안정한 다음 감소에는 적용하지 않는다. 원본 층 순무게도 바뀌지 않는다.

### 복구된 취출의 반납 유지

복구된 각 상품의 같은 층·다른 층 반납을 검증했다. ses-26처럼 초기 하중을 연결한 두 종류의
묶음은 같은 층 전량 반납에서, 검증된 등록 합계와 반납 분석값·안정값 모두 기존 25g 안인지
확인한다. 이 경로는 동시 관측으로 두 종류를 확인한 `freezer_episode_take`에 한정하며,
중간 동작·일부 차감·일부 종류 미관측·반납 끝점 불일치에서는 전체 묶음을 지우지 않는다.

## 3. 저장 자료만으로 해결하지 못한 종류

- **ses-19 대패3:** confidence 진입 통과 관측 1회가 `no_motion`으로 탈락했다.
  반면 매운오리2는 13표로 최종 후보였다. 현재 자료로 2를 3으로 바꾸면 상품별 정답 예외가 된다.
- **ses-20 치킨너겟8:** confidence 진입 통과 관측은 0회다. 원래 이동 진단에는 side
  2관측짜리 트랙이 있지만, 방향 구간을 만들기 위한 3관측에 못 미치고 개별 confidence도
  저장돼 있지 않다. 남은 1000g이 등록값 500g×2와 같다는 이유만으로 8을 새 청구에 넣지 않았다.
- **ses-21 땡초5 / 육즙6:** 두 종류가 모두 후보지만 전체 관측은 6이 31표, 5가 21표다.
  이동 구간도 겹치고 반복된 독립 박스 쌍은 없다. 등록 무게도 둘 다 370g이라 5×2, 6×2,
  5×1+6×1을 무게로 구별할 수 없다.
- **ses-22 육즙6 / 땡초5:** 5가 24표, 6이 16표이며 같은 무게다. 이 기록은 ses-21과
  반대로 6이 정답이므로 한쪽 이름이나 첫/마지막 후보를 일괄 우선하는 규칙으로 해결하지 않는다.

이 네 종류 문제는 기존 비전 출력의 후보 부족·분류 혼동에 대한 추가 검증이 필요하다.
저장되지 않은 낮은 confidence 관측까지 복원했다고 주장하지 않는다. 실제 영상으로
분류·관측 유지·confidence 진입 기준을 확인해야 하며, 이번 코드에서 전역 컷을 내리지 않았다.

## 4. 검증 범위

- 신규 **55개 테스트**: 실측 재생 7개, 복구 상품의 같은 층/다른 층 반납 12개,
  동시 묶음 반납·반납 끝점 충돌 1개, 동시 bbox·초기 하중·진짜 반납·동일 무게 모호성·
  다른 층 중복/실제 별도 취출 등 경계 35개. 원본 이벤트 불변과 저널 왕복도 확인했다.
- 전체 **1080 passed, 25 skipped**, 변경 Python 파일 Ruff와 `git diff --check` 통과.
- 실제 상품 스냅샷이 있는 13세션을 원본 로드셀부터 재생했다. 이번 7세션이 바뀌었고
  기존 12-01 ses-7·10·11과 11-30 재시험 ses-1·2·3의 상품·층 상태는 모두 유지됐다.
- 저장 판정만 CLOSE에 넣은 69세션에서는 ses-22·25만 바뀌고 나머지 67세션은 같았다.
  새 이동·동시 박스 근거가 없는 옛 파일의 재생은 새 비전 후보 전달까지 검증하지 않는다.
  오래된 상품 스냅샷이 없는 자료의 카탈로그 폴백 한계도 앞선 검증과 같다.
- fixture는 `tests/fixtures/freezer_simultaneous_20261201.json`이다. 영상 모델과 원시 트랙의
  투표 귀속을 재추론한 것은 아니므로 당시 투표 자격을 고정하고 저장된 이동 구간을 재구성했다.
  반납의 추가 경계 테스트는 합성 입력이다. 장비 배포·실제 영상 재시험은 하지 않았다.
- 추가 GPU 추론이나 마감 대기 시간을 넣지 않았다. 로컬에서 각 세션 CLOSE를 20회씩
  실행한 중앙값은 약 0.15~0.35ms였다. 영상 디코드·모델 추론·동시 박스 추출 시간을 제외한
  정산만의 참고값이며 Jetson 실시간 성능을 측정한 값은 아니다.

<a id="freezer-conflict-check-20261201"></a>

## 5. 기존 로직과의 충돌 검증 및 추가 보완

검토 대상은 동시 취출 개선 커밋 `b67bc5b`, 개선 전 비교 기준은 `7331cb6`이다.
기존 전체 테스트는 1080개가 통과했지만 합성 경계 사례에서 아래 세 결함을 재현했다.
사용자가 보낸 7세션에서 새로 발생했다고 주장하는 것이 아니라, 같은 코드가 다른 동작에서
잘못 작동할 수 있음을 검증한 결과다. 수정은 `freezer_episode.py` 안에서 보정 적용 조건을
강화하는 범위로 한정했다.

1. **반납·불일치 이벤트의 무게가 다른 상품 수량으로 넘어감.** `recover_unbilled_take()`가
   반납 후보나 채널/안정값 불일치가 있는 감소에서 후보 수집만 건너뛰고, 최종 무게 합계에는
   그 감소를 포함했다. 예를 들어 유효 후보가 있는 −80g과 부적격 −880g을 합쳐 480g 상품
   2개로 복원할 수 있었다. 이제 합산할 큰 감소가 하나라도 부적격이면 해당 묶음 복원을
   적용하지 않는다. 의미 있는 양수 채널, 비정상·부분 안정값도 제외한다. 안정값 미기록과
   기록된 안정값의 오류를 구분하므로, 초기 하중 보정으로 안정값을 비운 정상 경로는 유지된다.
2. **트레이 하중 보정의 채널 합계 확인 누락.** `fold_unmatched_tray_load()`가 이벤트 순변화와
   안정값은 확인하면서, 채널 변화가 순변화와 다른 경우도 보정했다. 이제 양수 하중과 뒤의
   감소 양쪽 모두 유한한 채널값과 이벤트 순변화의 일치를 확인한다. NaN·무한대·부호 충돌도
   보정 대상에서 제외하며 기존 이벤트를 그대로 남긴다.
3. **중간 타 층 반납보다 앞선 취출이 뒤로 이동함.** `취출 → 다른 층 반납 → 같은 층 재취출`을
   한 묶음으로 합치면 첫 취출 이력이 마지막 시각으로 옮겨졌다. 반납 처리 시점에는 앞선
   취출이 사라져 2개를 청구하고 반납을 미해결로 남기는 사례를 재현했다. 이제 중간 타 층의
   의미 있는 증가·명시적 반납·혼합 반납 방향이 있으면 묶지 않고 기존 시간순서를 보존한다.
   이는 해당 입력을 모두 정답으로 복구하는 새 규칙이 아니라, 새 합산으로 반납 처리를
   훼손하지 않도록 기존 처리에 남기는 제한이다. 모든 취출 뒤에 오는 반납은 계속 허용한다.

검증 결과:

- 추가 경계 테스트 **21개**, 전체 **1101 passed, 25 skipped**. 변경 Python 파일 Ruff와
  `git diff --check` 통과. 같은 층/다른 층 반납, 동시 묶음 반납, 실제 별도 취출, 냉장 가드,
  원본 이벤트 불변과 무게 합계 보존을 포함한 기존 테스트도 통과했다.
- 보완 직전 `b67bc5b`와 보완 후를 비교하면 실제 스냅샷 **13세션**과 저장 판정 CLOSE
  **69세션** 모두 상품·수량·층 상태·진단 notes가 같다. 위 세 경계 보호가 기존 7세션의
  개선 결과를 되돌리지 않았다. 두 재생 집합에는 겹치는 세션이 있어 82개 독립 세션은 아니다.
- `7331cb6` 소스를 임시 디렉터리에 별도 추출해 재실행했다. 실제 스냅샷 13세션 중 이번
  7세션만 상품·상태가 바뀌고 이전 6세션은 유지됐다. 저장 판정 CLOSE 69세션은 ses-22·25만
  바뀌고 나머지 67세션은 유지됐다. 과거 카탈로그 폴백과 저장된 후보/이동 진단을 사용하는
  재생 한계는 앞 절과 동일하다.
- 원본 영상 모델 재추론, 장비 배포·실기 재시험은 하지 않았다. 건너뛴 테스트를 통과로
  계산하지 않는다. 7세션 중 **3세션 정답 일치·4세션 종류/관측 문제 잔존**도 그대로다.


<a id="freezer-shared-policy-20261201"></a>

## 6. 공통 정책과 취출 구간 정렬

앞선 설계 점검에서 확인한 설정 유실(1번)과 첫 반납 이후 복구 중단/층 전체 보호(2번)를
수정했다. 3번의 PARTIAL 하한 차이는 ses-18을 다시 누락시키는 방향으로 바꾸지 않고,
이동 관측과 유일한 수량 해를 검증한 복구의 명시적인 정책으로 정리했다.

### 적용한 변경

1. **트리거와 CLOSE가 같은 운영 판정 설정을 사용한다.** `ModelService`가 만든 하나의
   `JudgmentRouter`를 두 경로에 전달한다. 초기 하중 보정, 고스트·교차층 보정, 중복 후보를
   뺀 재판정, 혼합 취출/반납 분해도 이 라우터를 사용한다. 예를 들어 450g A와 900g B가
   관측된 900g 취출에서 `COUNT_OCCAM=False`가 A 2개를 선택했다면, CLOSE만 기본값으로
   돌아 B 1개를 고르지 않는다. 기본값 True에서는 기존 B 1개 선택을 유지한다.
   수량 가산과 근접 밴드도 `COUNT_UNIT_SLACK`·`NEAR_FACTOR`를 공유한다. 기존의 안정성
   기준·반납 25g 허용오차와 목적이 다른 배수까지 일괄 변경하지 않는다.
2. **첫 반납 이후에도 미청구 취출을 검사한다.** 이전에는 층별 이벤트를 첫 양수 앞까지만
   보았으므로 `A 취출 → A 반납 → B 취출 누락`에서 B를 복구할 수 없었다. 이제 같은 층
   증가, 다른 층 반납 가능 동작, 기존 청구, 분리된 영상 창을 경계로 각 미청구 구간을
   따로 검사한다. 같은 층/다른 층 반납 이후도 동일한 영상·채널·안정성·유일 수량 조건을
   적용한다. 중간 반납 앞의 취출 시각을 뒤로 옮기지 않고, 반복 취출·반납은 시간순 차감한다.
3. **보호한 앞선 이력이 뒤의 독립 취출을 잠그지 않는다.** 앞선 보정/반납 결과는 유지하고,
   해당 보정과 세션의 마지막 반납 가능 동작이 끝난 뒤의 독립 취출만 별도 장바구니와
   무게 합계로 마지막 재검증을 받는다. `A 2개 취출 → 1개 반납 → B 2개 취출을 1개로 판정`
   한 경우 A 1개는 유지하면서 B만 2개로 확인할 수 있다. 같은 SKU여도 두 부분의 수량을
   분리한다. 앞선 후보/반납 무게를 재사용하지 않으며, 시간·양수 채널이 겹치거나 합산
   재고 한도를 넘으면 이 재검증을 적용하지 않는다. 반납이 끼어 있는 임의의 과거 구간까지
   모두 다시 푸는 변경은 아니다.
4. **ses-18 삼계탕 복구를 유지한다.** `.1507`은 카메라 결합·PARTIAL 감쇠 후 결과 점수다.
   진입 bbox confidence 컷을 통과한 관측과 이동 구간, 다른 층의 관측 배정, 유일한 수량 해를
   검사한 `freezer_episode_take`에 `.18` 최종 점수 하한을 추가하지 않는다. 기존 near-gate/
   identity 폴백의 하한은 유지하며, 복구 결과는 PARTIAL이다. bbox 컷이나 전체 판정 하한을
   낮춘 변경이 아니다. `docs/03-judgment-and-settlement.md` §1·§6, 설정 레퍼런스,
   judgment/ledger README와 코드 주석에 적용 범위를 맞췄다.

### 검증과 남은 범위

- 새 공통 정책·구간 테스트 34개. 비기본 `COUNT_OCCAM`·`NEAR_FACTOR`·`COUNT_UNIT_SLACK`,
  낮은 합성 점수 복구, 같은 층/다른 층 반납 뒤 취출, 반복 취출/반납, 이전 청구/분리 창 뒤
  복구, 보호 이후의 수량 재검증, 과거 미해결 반납이 미래 취출을 차감하지 않는지 확인했다.
  반납과 겹친 취출 무게 구간, 시간·채널·재고 충돌, 근거 없음·복수 해 거부, 변경된 near 밴드로 복구한 묶음의 전량 반납도
  포함한다. ses-18의 삼계탕 `.1507`/PARTIAL 결과를 실제 세션 테스트에 명시했다.
- 앞 절의 중간 타 층 반납 테스트 3개는 이제 복구 전부 포기 대신 앞뒤 취출을 각 시점에
  독립 복구하는 결과를 검사한다. 잘못된 합산으로 반납을 건너뛰지 않는 요구는 유지한다.
- 전체 **1135 passed, 25 skipped**, 변경 Python 파일 Ruff와 `git diff --check` 통과.
- 직전 충돌 보완 결과와 비교한 실제 스냅샷/로드셀 재생 **13세션**은 상품·수량·층 상태·
  notes가 모두 유지된다. 저장 판정 CLOSE **69세션**도 상품·수량·층 상태는 모두 유지되고,
  ses-20-1796084905와 ses-3-1795594851 두 건에 후속 독립 취출 재검증 notes만 추가됐다.
  이 두 집합에는 겹치는 세션이 있다. 구 카탈로그 폴백/저장된 투표 자격을 사용하는 한계는
  앞 절과 같으며, 원본 영상 모델·트랙의 재추론 결과가 아니다.
- 기존 7세션 중 **3세션 정답 일치·4세션 관측/종류 구분 문제 잔존**은 그대로다. 이번 변경이
  남은 네 세션의 상품 구분까지 해결한 것은 아니다. 추가 GPU 추론·마감 대기 시간은 넣지
  않았고, 장비 배포·실기 재시험은 하지 않았다.


<a id="freezer-channel-load-20261201"></a>

# 2026-12-01 오후 ses-8·9 — 물리 채널 연속성 보정

아래는 첫 수정 당시 기록이다. 후속 ses-4에서 드러난 샘플 공백·보조 채널·다른 층 초기
하중 조건은 [추가 수정](#freezer-channel-load-repeat-20261201)에서 보완했다.

사용자 확인 기준은 10/11번 중 합계 2개, 5/6번 중 합계 2개다. 같은 무게 상품의
종류 구분은 이번 성공 조건에서 제외하지만, 코드에서 클래스 번호를 합치거나 치환하지 않는다.

## 원인과 실제 재생 결과

| 세션 | 기존 결과 | 수정 후 저장 자료 재생 | 연결 근거 |
|---|---|---|---|
| ses-8-1796099803 | 5×3 + 6×2 | 11×2 + 5×2 | 2층 ch0 −512.5g, ch1 +230g → −755g. 연결 후 ch1 −525g, 층 합계 −1037.5g |
| ses-9-1796099932 | 10×1 | 10×2 + 5×2 | 2층 +120−1180=−1060g, 3층 +55−795=−740g |

두 세션 모두 트리거는 `accepted=True`였고, 정산 전에 처리가 끝났다. 모델 후보/로드셀을
재생해 같은 실패를 재현했다. ses-8은 +230g을 반납 후보로 분리한 채 −755g에 만두 두 개를
붙였고, 교차층 보정·기각 후보 보호가 후속 닭가슴살 후보 복구를 막았다. ses-9는 초기
하중 연결의 후보 집계점수 일치 조건과 시간 조건 때문에 순감소를 사용하지 못했다.
조건을 무조건 우회한 실험은 원인 확인용이었으며, 그 우회를 운영 코드에 넣지 않았다.

## 적용 내용과 반납 보호

- 파이프라인은 분석기의 물리 채널 번호와 변화량, 시작/종료 3샘플의 중앙값·폭·시각을
  `freezer_movement.channel_weights`에 남긴다. 비활성 채널도 변화량 0으로 구분한다.
  저널과 YAML에도 같은 근거가 보존된다. 후보 집계점수나 카메라 프레임 번호를 물리
  채널의 연속성 대신 사용하지 않는다.
- 정산 첫 단계 `fold_channel_load()`는 앞 종료와 뒤 시작의 **안정 샘플 시각이 겹치고**
  같은 채널의 무게가 안정성 기준 안에서 이어질 때만 연결한다. 앞선 큰 동작이 없고,
  바로 다음 같은 층 감소인 첫 하중 구간에 한정한다. 양수와 음수가 섞인 첫 트리거도
  검토하되 이미 무게로 확인된 첫 취출의 상품은 후속 영상으로 바꾸지 않는다.
- 반납 방향 근거, 이전 취출(다른 층/미청구 포함), 중간 반납 가능 동작이 있으면 연결하지
  않는다. 등록 상품 한 개 또는 여러 개의 반납 무게에 25g 이내로 맞는 증가량도 제외한다.
  증가량 합은 재판정 상품 반 개 미만이어야 한다. 크기만 보고 반납/흔들림을 단정하지 않는다.
- 같은 운영 라우터로 연결한 구간만 재판정한다. 선택된 한 종류에 실제 취출 구간 관측이
  있고, 채널별 수량 합과 층 합계가 기존 near 게이트를 만족할 때 적용한다. 배열 순서로
  다른 트레이를 연결하거나, 다품종을 임의의 한 종류 수량으로 채우지 않는다.
- 원본 트리거는 불변이며 정산 복사본의 층별 무게 합계도 유지한다. 성공한 구간은
  `freezer_channel_load_adjusted` PARTIAL, 근거는 `freezer_channel_load_folded` 노트로 남긴다.
  기존 교차층 중복·반납 검증과 보호 이후의 독립 취출 재판정은 계속 적용된다.

## 검증과 적용 범위

- 새 테스트 **52개**, 전체 **1187 passed, 25 skipped**. 실제 두 세션의 원시 로드셀을
  분석기→파이프라인→정산으로 재생했고, 검출 후보와 이동 근거는 저장된 값을 사용했다.
  채널 번호 교차/중복, 안정값 충돌, 비연속 샘플, 반납 방향, 중간 같은 층/다른 층 증가,
  이전 미청구 취출, 반납에 맞는 증가량, 기존 확정 취출 보호, 운영 near 설정을 검사했다.
- 보정한 두 종류 각각 1개/2개를 같은 층·다른 층에 반납하는 16가지 조합과, 반납 이후
  별도 취출의 수량 재검증을 확인했다. 원본 불변, 층 무게 보존, 정산 멱등도 확인했다.
- 실제 스냅샷·로드셀 **15세션** 재생에서 이번 2세션만 바뀌고 기존 13세션은 상품·수량·
  층 상태·notes가 유지됐다. 저장 판정 CLOSE 재생은 기존 **69세션** 모두 유지됐다.
  구 기록에는 새 채널 근거가 없어 새 경로가 적용되지 않으며, 이를 실제 재생 개선과
  혼동하지 않는다. 두 재생 집합에는 중복 세션이 있다. 과거 카탈로그 폴백 등 기존 한계도 같다.
- 변경 Python 파일 Ruff와 `git diff --check` 통과. 추가 GPU 추론·마감 대기는 없다.
  로컬 CLOSE만 200회 측정한 중앙값은 ses-8 약 0.29ms, ses-9 약 0.27ms였다.
  원본 영상 모델 재추론이나 Jetson 장비 성능 측정은 아니며, 배포·실기 재시험은 미실시다.
- 테스트/fixture는 요청한 `.gitignore` 정책에 따라 로컬에만 남는다. 앞선 다른 세션의
  관측 부족·종류 혼동까지 해결한 변경은 아니다. 안정 채널 근거가 없거나 반납 가능성이
  남는 경우는 기존 경로를 유지한다.


<a id="freezer-channel-load-repeat-20261201"></a>

# 2026-12-01 14:43 ses-4 — 초기 하중 공동 검증과 보조 채널 처리

자료: `ses-4-1796103797.yaml`, 첨부 로그
`fdba59d0-4fb3-43e4-8cc6-73b93857f9e2/붙여넣은 텍스트.txt`.
앞선 동일 시험의 기준인 닭가슴살(10/11) 합계 2개, 만두(5/6) 합계 2개로 검증했다.

## 확인된 실패 원인

이전 수정은 장비에 반영돼 있었다. YAML에 새 `channel_weights`가 저장돼 있고, 모든
트리거가 `accepted=True`로 끝난 뒤 정산됐다. 이번 오류는 후보 전달 누락이나 세션 충돌이
아니라, **첫 하중과 실제 감소를 연결하는 조건을 너무 좁게 만든 문제**였다.

| 층 | 처음 증가 → 뒤 감소 | 합계 | 기존 판단 | 수정 후 재생 |
|---|---|---|---|---|
| 2층 | +92.5 → −1160g | −1067.5g | 육즙(6) 3개 | 청양(10) 2개, 등록 합계 1060g |
| 3층 | +145 → −872.5g | −727.5g | 육즙(6) 1개 + 오리지널(11) 1개 | 육즙(6) 2개, 등록 합계 740g |

1층 순변화는 −3.3g이고 상품을 배정하지 않는다. 2·3층 취출 영상에는 6·10·11 후보가
존재했다. 2층의 하중 +92.5g을 분리한 채 −1160g만 판정해 만두 3개를 선택했고,
3층도 처음 증가를 분리해 만두 1개와 닭가슴살 1개를 선택했다. 이후 보호 로직이 이
잘못된 구간 판단을 유지했다. 보정이 안 된 이유는 다음 세 가지였다.

- **다른 층의 초기 증가가 서로를 막았다.** 3층 +145g이 2층 +92.5g보다 먼저 기록돼,
  기존 코드는 반납 가능 동작이 이미 있다고 보고 2층 연결을 포기했다.
- **작은 보조 채널도 상품 하나의 동작처럼 처리했다.** 3층 첫 변화는 ch0 +192.5g,
  ch1 −47.5g, 합계 +145g이다. +192.5g만 보면 200g 상품 반납 허용오차에 들어가고
  만두 반 개(185g)도 넘었다. 다음 구간의 보조 채널 +22.5g 역시 연결을 막았다.
  두 구간을 합친 보조 채널 −25g도 독립 상품 개수로 설명하려다 실패했다.
- **샘플 시간이 반드시 겹쳐야 했다.** 2층 앞 종료와 뒤 시작은 같은 안정값 95g으로
  이어지지만 수집 구간 사이에 약 2.48초 공백이 있었다. 기존 조건은 이를 허용하지 않았다.

## 바꾼 처리

- 각 층의 초기 하중 연결을 먼저 검증한 뒤, **서로 연결에 성공한 초기 하중끼리만 함께
  적용**한다. 한 층의 검증이 실패하거나 실제 반납 가능 동작이 끼면, 이를 가로질러야 하는
  다른 층의 보정도 철회한다. 발생 순서만으로 정상 초기 하중을 반납으로 고정하지 않는다.
- 냉동 최소 변화량 50g보다 작은 보조 채널은 별도 상품 개수로 세지 않는다. 단, 측정
  무게를 버리지는 않는다. 3층은 −702.5g과 −25g을 모두 유지해 합계 −727.5g을 검증한다.
  첫 구간에 의미 있는 음수 채널이 없으면 순증가량 +145g으로 하중 크기를 검사한다.
  큰 음수 채널이 있는 혼합 취출은 양수 채널을 별도 검사하는 기존 보호를 유지한다.
- 샘플이 겹치거나, 같은 물리 채널의 안정값이 이어지고 공백이 기존 `replay_s` 이내면
  연결한다. 기본 상한은 4초이며 **4초를 기다린다는 뜻이 아니다**. 이미 받은 데이터의
  시각 차이를 비교한다. 안정값 불일치·불안정 샘플·공백 초과는 거절한다.
- 연결 뒤에는 운영 중인 판단 라우터로 다시 판정한다. 취출 구간에서 확인된 후보,
  채널별 수량, 층 전체 무게가 모두 검증돼야 한다. 세션 번호·상품 번호·2개 수량을
  코드에 고정하지 않았다. 10/11 또는 5/6 클래스를 강제로 합치거나 바꾸지도 않았다.
- 연결을 검토하다 거절하면 `freezer_channel_load_rejected`에 채널 연속성, 반납 경계,
  취출 근거, 수량 게이트 등 이유를 남긴다. 다음 실패에서 보정이 안 된 지점을 확인할 수 있다.

명시적인 반납 방향, 앞선 미청구 취출까지 포함한 취출 이력, 등록 상품 반납에 맞는 증가량,
이미 검증된 첫 취출은 계속 보호한다. 보정된 상품의 후속 부분·전량 반납도 기존 원장으로
차감한다. 냉장 프로파일과 채널 근거가 없는 구 저널에는 이 보정을 적용하지 않는다.

## 검증 결과와 한계

- 이번 ses-4는 **육즙 4개 + 오리지널 1개 → 청양 2개 + 육즙 2개**로 복구됐다.
  저장 이벤트 CLOSE 재생과 원시 로드셀→분석기→파이프라인→정산 재생이 같은 결과다.
  상품 후보와 이동 근거는 저장된 값을 사용했으며 원본 영상 모델을 다시 돌린 결과는 아니다.
- 이전 ses-8은 `11×2 + 5×2`, ses-9는 `10×2 + 5×2`를 유지했다.
  실제 상품 스냅샷·로드셀 **16세션** 중 이번 ses-4만 상품·수량·층 상태가 바뀌었다.
  기존 15세션 중 3세션에는 연결 거절 사유만 추가됐다.
- 저장 판정 CLOSE **72세션** 중 이번 ses-4만 바뀌고 나머지 71세션의 결과와 notes는
  같았다. 두 재생 집합은 중복되며, 과거 카탈로그 폴백·저장된 근거만 재생하는 제한이 있다.
- 관련 테스트 **92 passed**(기존 52개에 40개 추가), 전체 **1227 passed, 25 skipped**.
  층별 발생 순서, 각 상품 1·2·3개의 9조합, 공백 상한과 설정값, 보조 채널 50g 경계,
  연결 실패 시 공동 철회, 실제 반납 경계, 보정 후 같은 층·다른 층 부분/전량 반납을 검증했다.
  원본 이벤트 불변·층별 무게 합 보존·정산 재호출 동일 결과도 확인했다.
- 로컬 CLOSE 200회 중앙값은 ses-8 0.283ms, ses-9 0.261ms, ses-4 0.303ms였다.
  새 대기나 GPU 추론은 추가하지 않았다. 장비 추론/통신 시간을 포함한 성능 수치는 아니다.
  이번 코드 변경의 장비 배포·실기 재시험은 아직 하지 않았다.
- 이번 자료에서는 복구됐지만, 연결할 안정 채널 근거가 없거나 반납과 구분되지 않으면
  기존 경로를 유지한다. 앞선 다른 세션의 관측 부족·모델 종류 혼동을 해결했다는 뜻은 아니다.
  테스트와 JSON fixture는 기존 `.gitignore` 요청에 따라 로컬에 남는다.


<a id="freezer-full-return-20261201"></a>

# 2026-12-01 15:12~15:17 — 같은 층 전량 반납과 영점 시점 분석

자료는 `ses-4-1796105520.yaml`, `ses-5-1796105585.yaml`, `ses-6-1796105641.yaml`,
`ses-7-1796105810.yaml`, 모델 로그 `412edf7f-5727-4b49-9d9a-64b57d2c7b92`,
IO 로그 `a69febda-fcaf-4d10-a1e0-20829c11d516`다. 사용자 정답은 각 세션에서
용가리·너겟·닭발·오리로스를 하나씩 꺼낸 뒤 전량 반납, 따라서 모두 결제 0개다.

## 자료에 기록된 실제 실패

사용자 설명의 청구 상품명과 일부 차이가 있다. YAML과 모델 CLOSE 로그의 실제 청구는
ses-4 **너겟(8) 1개**, ses-5 **삼계탕(9) 1개**, ses-7 **오리로스(1) 1개**다.
이는 전량 반납 전에 이미 무게에 맞춘 취출 종류가 잘못 배정된 사례도 포함한다.

| 세션 | 원본 층 변화량 | 기존 처리의 문제 | 이번 수정 후 재생 |
|---|---|---|---|
| ses-4 | 5층 −485 +475 = −10g | 취출 청구는 8, 반납 방향 후보는 7. `no_prior_take` 후 잘못된 청구 보호 | 0개 |
| ses-5 | 1층 −464.2 +441.7 = −22.5g | 첫 채널 +423.3/−887.5g을 별도 반납/취출로 분해. −887.5g에 붙인 삼계탕을 +441.7g으로 차감하지 못함 | 0개 |
| ses-6 | 3층 기록 0 +200 = +200g | 앞 취출과 반납 시작이 한 수집 구간에 섞임. 불안정 +200과 안정 −200을 합친 0g으로 비전 스킵 | 기존 0개·review 유지, 정상 반납으로 확정하지 않음 |
| ses-7 | 4층 −330 +330 = 0g | 첫 트리거 안에 −530g 취출과 +200g 반납 시작이 함께 있음. 반납을 +200/+330으로 따로 비교하며 차감 실패 | 0개 |

ses-4는 ch0에서 빠진 뒤 ch1에 올라오고, ses-7도 오른쪽에서 빠진 뒤 왼쪽으로 +200,
+330g이 올라온다. 같은 층의 다른 트레이 반납이다. 트레이별 무게가 처음 값으로 각각
돌아오는 조건으로는 처리할 수 없고, 안정된 **층 전체 하중**의 복원을 봐야 한다.
ses-5의 +423/−887g은 층 합계로 −464g이다. 이를 서로 독립인 상품 반납/취출로
분리한 판단에 고정되면 나중에 전체가 돌아와도 결제가 남는다.

## 적용한 공통 처리

`freezer_round_trip.py`의 `fold_same_floor_round_trips()`를 기존 초기 하중·교차층
보정·트레이 분해 **앞**에 연결했다. 기존 취출 판정기를 바꾸지 않고, 같은 층에서 완결된
취출·반납 구간인지 원래 측정 자료로 먼저 확인한다.

1. 같은 층에 앞선 미해결 동작이 없는 취출과 뒤따른 반납을 검토한다. 해당 층의 안정된
   물리 채널 집합이 같고, 앞 종료와 뒤 시작값이 이어져야 한다. 샘플은 겹치거나 기존
   `replay_s`(기본 4초) 안의 공백이어야 한다. 영점이 바뀌거나 샘플이 불안정하면 제외한다.
2. 취출 구간 3표·3관측 이상의 신규 후보와 반납 방향 3표 이상 후보가 겹쳐야 한다.
   다른 상품만 보인 반납, 다른 상품의 새 취출 근거, 반납 구간의 큰 음수 채널은 제외한다.
   별개 두 종류의 취출이 확인됐거나 여러 종류가 청구됐으면 모두 반납 영상에 있어야 한다.
3. 분석 변화량 합, 안정 변화량 합, 실제 처음/마지막 중앙값의 층 합계가 **각각 25g 이내**로
   복원돼야 한다. 측정 방법 사이의 차이도 공통 count gate 이내여야 한다. 총무게만
   비슷하다고 취소하지 않는다. 같은 층 안의 트레이 이동은 허용하고 다른 층 반납은 기존
   매칭에 맡긴다. 중간에 다른 층의 의미 있는 움직임이 있으면 새 경로를 적용하지 않는다.
4. 확인된 구간의 정산 복사본에서만 상품을 비우고, 부호 있는 합산 잔차를 마지막 이벤트에
   남긴다. 원본 이벤트·판정·보고 무게는 불변이다. `freezer_same_floor_round_trip` 노트와
   review 상태를 남기고, 그 뒤 별도 취출과 반납은 기존 원장으로 처리한다.

여러 번 나눠 반납하더라도 합계가 완전히 복원된 때에만 적용한다. 일부만 돌아온 경우는
기존 반납 수량 매칭을 유지한다. 상품 번호나 수량 1개에 고정한 처리가 아니다.
이 변경은 **취출 종류를 다시 맞히는 기능이 아니다**. ses-5의 방향 공통 후보는 실제
너겟이 아닌 4번이며, 복구 근거는 해당 층의 독립된 동작·영상 연결·안정 하중의 전량 복원이다.
단일 구간의 분류 오류나 영상에 함께 찍힌 다른 상품을 모두 해결했다고 보지 않는다.

## ses-6과 calibration은 별도 원인

아래는 전량 반납 보정 당시의 진단과 미적용 범위다. 이후 ses-6의 모델 측 처리는
[반납 대기 중 취출 보존](#pending-return-20261201)으로 수정했다. calibration은 별도 미변경이다.

- 원시 3층 값은 `[0, 0] → [0, −200] → [200, −200]`이다. −200g 취출은 여러 샘플로
  안정됐지만, 첫 트리거의 마지막 샘플에 +200g 반납이 시작됐다. 분석기는
  `needs_return_stabilization`, 합계 0g, `stabilized=False`를 반환했다. 이때 segments가
  비어서 pipeline은 `low_weight_skip`으로 비전도 실행하지 않았다. 뒤 트리거에 +200g만
  따로 기록되므로 최종 원장에는 취출 이력이 없어 `no_prior_take`가 남는다.
- 이번 수정은 이 불안정 자료를 정상 취출/반납으로 임의 복원하지 않는다. 결제 0개는
  유지하지만 **정상 반납 매칭 성공과는 다르다**. 이 경우의 개선에는 이미 안정된 음수
  채널과 아직 진행 중인 양수 채널을 별도로 보존하고, 겹친 수집 구간에서 같은 +200g을
  두 번 반영하지 않는 측정 처리가 필요하다. 기존 취출 결과를 보존하는 이번 반납 변경과
  분리해 남겨 둔다.
- 시간 순서: 녹화 중지 15:14:14.631, 로드셀 구독 중지 15:14:24.642,
  모델 정산 15:14:24.704/응답 24.823, 첫 영점 요청 24.838이다. 관측된 취출 누락은
  첫 영점 요청보다 먼저 발생했다. 이 로그는 세션 도중 영점이 취출을 지웠다는 근거가 아니다.
- 첫 영점 성공 응답 25.166 뒤 조회 25.635에도 약 +195/−200g이 남았다.
  두 번째 요청은 25.641(첫 요청부터 약 0.8초), 응답 25.792이며 26.438 조회에도
  약 +195/+200g이 남았다. 15:15:00.386 조회에서는 큰 잔여값이 사라졌다.
  그 사이 언제 영점이 실제 완료됐는지는 주어진 로그만으로 확정할 수 없다.
- 로컬 Edge `server/routes/RestAPI/LoadcellZeroset.js:140`은 calibrate 응답 직후 한 번
  조회하고 실패하면 즉시 다시 calibrate한다. 주석은 명령 자체가 약 3~4초 걸린다고
  가정하지만 이번 응답은 약 0.33초/0.15초였다. 코드의 실제 영점 허용값은 ±5g이며,
  상단 주석의 ±15g과도 다르다. IO `src/services/io_board/commands.py:158`도 명령 응답
  뒤 캐시 초기화 후 완료 로그를 남기며 실제 영점 확인은 하지 않는다.
- 따라서 calibration 후 새 측정값이 안정적으로 영점에 도달하는지를 제한된 시간 동안
  확인하고, 그 확인이 끝나기 전에 재영점하지 않도록 완료 확인을 보완할 필요가 있다.
  이는 이번 모델의 청구 잔존을 해결한 코드와 다른 수정이다. 외부 Edge/IO 저장소는
  읽기만 했으며 이번 작업에서 변경하지 않았다. 실제 장치 완료 신호/소요 시간은 추가
  확인이 필요하고, 임의의 고정 10초 대기는 추가하지 않았다.

## 검증

- 새 회귀 **51개**, 전체 **1278 passed, 25 skipped**. 실제 4세션의 원시 로드셀 재생과
  저장 이벤트 CLOSE 재생을 모두 검사했다. 영상 추론은 재실행하지 않고 저장된 후보와
  이동 근거를 사용했다. ses-6의 원래 비청구·review도 보존한다.
- 부분 반납, 다른 상품 반납, 다른 층 이동, 중간 취출/반납/오류, 영점 불연속, 불안정 끝점,
  채널 누락·중복, 수집 공백, 냉장 프로파일, 반납 후 독립 취출과 재반납을 검사했다.
  1·2·3개 전량 반납, 나눠서 전량 반납, 두 번의 독립 왕복, 25g 허용오차 경계도 통과했다.
- 실제 상품 스냅샷·로드셀 **20세션**, 저장 판정 CLOSE **76세션** 중 ses-4·5·7의
  청구 잔존 3건만 바뀌었다. 나머지는 상품·수량·층 상태·notes가 모두 유지됐다.
  이전 취출 ses-8 `11×2 + 5×2`, ses-9 `10×2 + 5×2`, 14:43 ses-4 `10×2 + 6×2`도 유지됐다.
  두 재생 집합은 중복되고 과거 카탈로그 폴백 등 기존 재생 한계가 있다.
- 기존 취출 라우터·트레이 판정·반납 매칭의 조건은 유지했다. 기존 채널 검증 함수에
  반납 방향 관측도 검증할 수 있는 옵션만 추가했으며 기본 취출 연결에서는 기존처럼
  반납 방향을 차단한다. 추가 대기·GPU 추론이 없다. 테스트/fixture는 기존 gitignore 정책에
  따라 로컬에 남긴다. 이번 변경은 로컬 수정·재생 검증이며 장비 배포·실기 재시험은 미실시다.

<a id="pending-return-20261201"></a>

# 2026-12-01 — 반납 대기 중 취출 보존과 겹친 관측 정산

사용자 요청: ses-6만의 예외로 처리하지 않고, 기존 취출과 전량 반납을 유지하면서
안정된 취출까지 사라지는 공통 처리 문제를 수정한다. Edge/IO 영점 제어는 이번 범위에 없다.

## 원인과 변경

기존 분석기는 한 채널의 양수 변화가 안정화 대기 상태이면 모든 채널의 events/segments를
비웠다. ses-6은 안정된 −200g 취출과 마지막 한 샘플의 불안정한 +200g을 합친 0g만
전달했고, pipeline은 저무게로 비전까지 건너뛰었다. 다음 창의 +200g은 별도 반납으로
남아 층 합계가 +200g이 됐다. 당시 결제 0개는 정상 반납 매칭 성공이 아니었다.

1. BOCPD와 plateau 모두 확인된 채널의 events/segments를 보존한다. 정산 delta에는
   확인된 채널만 합산하고 불안정한 양수 채널은 pending_returns에 따로 남긴다.
   관측 합계 observed_delta_weight에는 대기량도 포함하므로 원래 측정값을 감사할 수 있다.
2. ses-6의 첫 트리거는 이제 정산 −200g, 대기 +200g, 관측 합계 0g이다. 취출 무게가
   살아 있으므로 비전 실행과 기존 취출 라우터가 동작한다. 반납만 대기 중인 클립도
   기존 최소 무게 기준 이상이면 비전 증거를 수집하되 그 증가를 미리 차감하지 않는다.
3. CLOSE 첫 단계 pending_weights.py는 같은 세션·층·채널의 실제 공유 샘플 시각/값과
   변화 구간/변화량을 비교한다. 긴 다음 창에 이미 계산한 취출/반납이 반복되면 같은
   앞부분만 한 번 계산하고, 뒤에 추가로 발생한 취출은 보존한다. 바뀐 취출량은 저장된
   비전 후보와 기존 라우터로 재판정한다. 상품 번호별 예외는 없다.
4. 다음 창에 +200g이 있으면 그때 한 번 반영한다. 다음 창이 이미 반납 후 기준값에서
   시작해 delta가 0이면, 앞 창의 단일 증가·공유 원시 샘플·후속 안정 지속을 모두 확인한
   경우만 증가분을 복원한다. 안정화 시간은 당시 분석기의 설정을 보존해 사용한다.
   실제 공유 관측이 없거나 값/채널/세션이 다르면 추정하지 않는다.
5. 끝까지 반납을 확인하지 못하면 이미 확인된 취출은 유지하고 pending_return_unresolved와
   review를 남긴다. 시간 경과나 합계 0만으로 반납을 확정하지 않는다. 고정 대기·추가
   타이머는 없고 도착한 자료만 처리한다. 전량 반납 보정과 기존 수량/상품 판단은 그 뒤에 있다.

## 기록과 호환

loadcell_evidence에 확인 채널, 대기 채널, 관측 합계, 원시 샘플, 안정화 시간 설정을
저널/YAML로 저장한다. 보고용 층 weight_delta는 대기 제외·겹친 관측 1회를 반영한
측정 합계다. 원본 트리거와 그 관측 값은 불변이며 보정 사유는 notes에 남는다.
필드가 없는 과거 저장 이벤트는 추정 복구하지 않고 기존 CLOSE 결과를 유지한다.
공용 샘플/채널 타입은 core로 이동했으며 기존 ingest import 경로는 그대로 사용할 수 있다.

## 검증 결과와 한계

- 원시 로드셀과 저장 비전 후보 재생 20세션: 이번 변경 직전의 전량 반납 보정 코드와
  비교해 ses-6만 달라졌다. 3층 측정 합계가 +200g에서 0g으로 바뀌고, 취출 이력이
  사라진 미해결 반납 대신 −200g 미청구 취출과 +200g 반납이 연결된다. 3층은 review다.
  다른 층까지 미해결 반납 때문에 review가 전파되던 현상도 사라진다.
- ses-4/5/7의 전량 반납 0개와 기존 취출 ses-8, ses-9, 14:43 ses-4 결과를 포함하여
  나머지 19세션의 상품·수량·층 상태·notes가 그대로다. 과거 저장 판정 CLOSE 76세션도
  변경 전후 동일하다. 두 집합은 중복되며 96개의 독립 실기 테스트라는 의미는 아니다.
- ses-6의 첫 클립은 당시 비전을 건너뛰어 저장 후보가 없다. 재생에서는 후보를 임의로
  만들지 않았다. 이번 결과는 무게 처리·반납 연결 복구를 검증한 것이며 해당 영상의
  닭발 분류 성공을 검증한 것은 아니다. 상품 후보가 있는 경우는 별도 합성 회귀로 검증했다.
- 새 회귀 47개: 200/500/1000g, 여러 개 취출/일부 반납, 두 분석기·냉장/냉동 프로파일,
  확인되지 않은 반납/접촉 후 복원, 긴 중복 창과 추가 취출, 반납 후 기준값에서 시작한 창,
  다른 층/세션·샘플 충돌·안정 시간 미달, 독립 후속 취출, JSON/YAML/저널 호환을 검사한다.
  전체 **1325 passed, 25 skipped**, 변경 코드 Ruff 및 `git diff --check` 통과.
  테스트 파일은 기존 요청대로 gitignore 대상이다.
- 로컬 코드 수정과 재생 검증이며 장비 배포·실기 재시험은 아직 하지 않았다.

<a id="freezer-partial-return-20261201"></a>

# 2026-12-01 — 부분 반납 5세션

사용자 제공 YAML 5개와 15:18~15:41 모델 로그를 검토했다. 기존 취출과 전량 반납을
유지하면서, 여러 상품 취출 후 일부 상품을 반납하는 경우를 보완했다. 이번 변경은
기존 ledger 모듈 5개에 한정한다. API·영점 제어·대기 시간·저장 형식 변경은 없다.

## 결과: 원시 로드셀 + 저장된 비전 증거 재생

각 상품은 1개씩이다. YOLO를 다시 실행한 결과가 아니며 실제 장비 재시험은 남아 있다.

| 세션 | 기존 결과 | 수정 후 잔여 상품 | 사용자 정답과 비교 |
|---|---|---|---|
| ses-8-1796105905 | 핫도그(4), 용가리(7) | 닭가슴살 오리지널(11), 용가리(7) | 일치. 너겟 반납 출발 이력 교정 |
| ses-11-1796106467 | 너겟(8) | 대패(3), 핫도그(4) | 일치. 병합 트리거의 너겟 반납 차감 |
| ses-13-1796106942 | 삼계탕(9) | 땡초(5), 삼계탕(9) | 일치. 취출 묶음 복구 후 닭발 반납 |
| ses-15-1796107117 | 대패(3) 2개, 너겟(8) | 대패(3), 너겟(8) | **미해결**. 반납 1개 차감은 복구됐으나 남아야 할 매운오리(2)가 대패로 남음 |
| ses-16-1796107215 | 너겟(8), 오리로스(1) | 매운오리(2), 오리로스(1) | 일치. 청양 왕복 구간만 상쇄하고 별도 트레이 취출 유지 |

## 원인과 실제 변경

1. **잘못된 취출 이력 때문에 다른 상품을 반납 처리했다.** ses-8의 첫 취출은 전체
   순변화 −440g에 맞춰 핫도그가 됐다. 실제 너겟 후보는 115표였고, 작은 선행 증가 뒤
   하강은 −515g, 후속 반납은 +505g이었다. 단독 우세·신규 취출 근거·실제 하강·후속
   반납 후보와 무게를 함께 확인할 때만 1개 종류를 교정한다. 취출 이력의 측정 후보에도
   이 하강을 넣되, 안정 끝점이 없는 1개 취출이고 기존 개수 게이트를 통과해야 한다.
   올바른 너겟 이력을 차감하면 기존 CLOSE 판정이 남은 닭가슴살(11)을 복구한다.
2. **취출과 반납이 한 트리거에 합쳐졌다.** ses-11의 4층 순변화 −465g 안에 두 취출과
   너겟 반납 +500g이 들어 있었다. 물리 채널별 마지막 하강 뒤 증가를 분리하고,
   반납 직전 두 채널의 감소 −460/−505g에 종류·수량을 유일하게 배정한다. 정산 복사본에서
   취출 −965g과 반납 +500g으로 나누며 총합은 같다. 앞선 1층은 상품 채널과 작은
   보조 채널의 동일 PARTIAL 충돌로 비어 있었다. 상품 크기 채널이 하나이고, 층 합계
   −695g이 취출 방향 후보 대패의 유일한 근접 개수에 맞는 경우만 복구한다.
3. **틀린 다개 청구를 지운 뒤 실제 취출 종류까지 빠졌다.** ses-13의 3층 −578g은
   닭발 3개로 판정됐다가 취출 근거 부족으로 제거됐다. 후속 +200g 반납에서 닭발을
   확인하고, 앞 취출 영상에도 닭발이 있으며 새 취출 방향·구간이 지지하는 땡초를 함께
   검증하면 땡초 1 + 닭발 1만 원래 감소량을 설명한다. 이력을 만든 뒤 기존 반납 매칭으로
   닭발 1개를 차감한다. 이미 취출 근거가 있는 다개 청구는 재분해하지 않는다.
4. **반납 방향 1위의 무게가 틀리면 다른 층의 관측 후보를 더 확인하지 않았다.** ses-15는
   반납 방향 후보가 너겟이었지만 +745g은 너겟 취출 약 495g과 맞지 않았다. 전체 영상에
   보인 대패가 남은 취출 실측과 유일하게 맞으면 층이 달라도 연결한다. 실패한 방향 SKU를
   다른 측정 기준으로 재사용하지 않으며, 다른 SKU/수량/조합도 맞으면 차감하지 않는다.
5. **하나의 왕복 중 다른 트레이 취출이 끼면 전량 복원 검증이 막혔다.** ses-16은 2층
   +222.5 → −1275 → (다른 트레이 −745) → +1049.6g이다. 왕복 세 구간 합 −2.9g,
   실제 처음/끝에서 중간 취출을 제외한 변화 −5g을 확인했다. 원시 수집 구간의 공유 시각과
   모든 채널 값이 일치하고, 왕복의 큰 채널과 중간 취출의 큰 채널이 분리돼야 한다.
   왕복만 상쇄하고 −745g의 독립 취출을 남긴다. 이미 들고 있던 후보에 붙은 이 취출은
   새 구간·유일한 근접 무게가 지지한 매운오리로 교정한다. 이후 독립 행동은 별도로 처리한다.

왕복 검증의 시작은 원시 2샘플, 끝은 3샘플의 흔들림 폭을 확인한다. 열림 직후 초기
평탄부가 짧아 기존 3샘플 시작 안정값을 만들지 못한 경우에도 공유 원시 관측과 실제
처음/끝 합계가 있어야 하며, 이런 보정은 review로 남긴다. 대기 중 반납, 샘플 충돌·단절,
동일 채널의 추가 취출, 설명되지 않는 중간 취출, 서로 다른 세션은 보정하지 않는다.

## ses-15를 해결 완료로 볼 수 없는 이유

취출 기록은 대패 2개로 보존돼 있다. 매운오리와 대패의 후보가 모두 있지만, 1층 side
프레임 210에서 두 박스는 각각 `[17.4,381.9,159.8,480.0]`,
`[17.6,381.9,160.4,480.0]`으로 거의 겹친다. 별개 두 포장을 확인한 관측으로 볼 수 없다.
현재 자료로 반납 1개는 차감해도 나머지를 매운오리로 바꿀 충분한 독립 근거는 부족하다.
정답에 맞추기 위해 2/3을 같은 상품으로 합치거나 특정 SKU 예외를 넣지 않았다.

## 검증

- 원시 분석과 저장 비전 후보 재생 **25세션**: 이번 5세션이 개선됐고, 기존 **20세션의
  상품·수량·층 상태·notes·측정 합계는 변경 전과 동일**하다. 기존 취출 2+2, 전량 반납,
  ses-6 대기 채널 처리도 포함한다.
- 과거 저장 판정만 CLOSE 재생 **81세션**: 신규 5세션 외 기존 **76세션 결과 동일**.
  원시 채널별 분석 증거가 없는 과거 이벤트는 병합 트리거 분리와 트레이 왕복 보정을
  적용하지 않는다. 따라서 그 경로의 ses-11/16은 원시 재생과 결과가 다르다.
- 전체 **1417 passed, 25 skipped**. 신규 92개 회귀는 25세션 정·역순 재생, 다개/일부
  반납, 후속 독립 취출, 원시 샘플 충돌/단절·대기·불안정·오류, 관측 부족, 후보 모호성,
  냉장 제외, 원본 불변과 무게 합 보존을 검증한다. 변경 코드 Ruff, `git diff --check` 통과.
- 검증 중 기존 청양 2개 취출 후 1개 반납이 청양·오리지널로 재분해되는 충돌을 발견했다.
  기존 다개 보존의 취출 구간 **2표 기준**을 새 복구에서도 존중하도록 고쳐 기존 테스트를
  유지했다. 반납 복구가 이미 검증된 취출 종류를 되돌리지 않도록 한 수정이다.
- 테스트와 fixture는 기존 gitignore 정책에 따라 로컬에만 남는다. 코드 배포와 실제 영상
  재추론·장비 재시험은 하지 않았다. 추가 고정 대기나 GPU 추론도 없다.

<a id="inference-latency-20261201"></a>

# 2026-12-01 — 추론 지연 분석과 판정 보존 최적화

## 관측

15:18 ses-8 장비 로그에서 상품 영상 트리거 4건은 각각 11.62·12.70·12.47·11.02초,
YOLO 대상 프레임은 각각 379·416·404·357장이었다. 같은 세션에서 저무게 스킵은
YOLO 0회, 0.00초로 기록됐다. 세션 중 영상 처리가 직렬로 이어졌고 CLOSE는 남은
트리거 처리를 기다렸다. 이것만으로 영상 단계 내부의 정확한 병목 비율을 단정하진 않는다.

개발 Mac에서 저장 후보·원시 로드셀 기반 25세션의 CLOSE 750회 재생은 중앙값 0.29ms,
95백분위 0.46ms였다. 모델과 영상 디코딩을 실행하지 않은 수치이므로 Jetson 추론
시간과 직접 비교하거나 장비 처리 시간을 보장하는 근거로 사용하지 않는다.

## 변경

- Ultralytics 결과의 박스 좌표·클래스·confidence를 GPU에서 박스별 scalar로 여러 번
  가져오던 대신 `Boxes.data` 전체를 한 번 CPU로 전송해 동일한 순서와 값으로 변환한다.
  일반 6열과 추적 ID가 있는 7열을 지원하고 기존 Boxes 프로토콜만 있는 경우 폴백한다.
  프레임 선택, 모델, confidence, 좌표, 비전 투표, 무게·반납 판단은 바꾸지 않는다.
  전체 지연 개선량은 해당 장비에서 측정해야 한다.
- 트리거 완료 로그와 YAML `trace.timing_ms`에 `loadcell`, `vision`, `detector`를 남긴다.
  `vision`은 디코딩·프레임 선별·detector·필터·투표·방향 근거를 포함하며,
  `detector`는 그 안에서 YOLO 호출과 결과 변환에 걸린 시간이다. 둘을 더하면 중복된다.
  기존 `processing_time_ms`는 전체 트리거 처리 시간이다. CLOSE의 정산 시간과 아카이브
  저장 시간도 각각 로그에 기록한다. 큐 대기는 트리거 처리 시간에 포함되지 않는다.
- 속도 검증을 위해 `scripts/benchmark_yolo_transfer.py`를 추가했다. 같은 AVI 프레임의
  동일한 YOLO 결과를 기존 scalar 방식과 개선 방식으로 읽고 값/순서가 하나라도 다르면
  실패한다. GPU 동기화 후 변환 시간을 번갈아 측정하며, 전체 트리거 시간은 측정하지 않는다.
  실행 예: `python scripts/benchmark_yolo_transfer.py --engine models/model.engine --video top.avi`.
  실제 엔진 경로·카메라 크롭(`--crop left` 또는 `center`)과 필요 시 `--classes`를 맞춘다.

프레임 간격 증가·모션 게이트 강화는 놓치는 관측과 투표가 바뀔 수 있어 적용하지 않았다.
기존 배치/텐서 입력/프리페치 옵션은 별도 장비·동일 AVI 결과 검증이 필요하며 기본 설정은
변경하지 않았다. 모델·CUDA·AVI가 없는 개발 환경이라 GPU 시간 단축과 실제 영상 정답은
아직 검증하지 못했다.

## 검증

일괄 전송 테스트는 좌표·confidence·class·hand·순서, 6/7열, 빈 결과 및 기존 형식과
CPU 전송 1회를 확인한다. 25세션 로컬 재생의 상품·수량·상태·노트·무게는 변경 전과 같다.
해당 재생은 저장된 비전 후보를 사용하므로 YOLO 비트 동등성을 대신 증명하지 않는다.
테스트/fixture는 기존 gitignore 정책에 따라 로컬에 남는다.
