# 테스트 가이드

이 디렉터리는 CRK-model-HG의 판정·정산 불변식, 장치 연동 계약, 운영 진단 도구를
검증한다. 2026-11-30 기준 작업 트리에서 **982건**이 수집되고 957건 통과·25건 skip이다
(skip은 FastAPI·NumPy·ffmpeg 등 환경 의존 테스트).

## 삭제 가능성 점검 결과

현재 통째로 삭제해도 되는 테스트 파일은 없다. 각 파일은 현행 코드 경로, 외부
계약, 운영 데이터 호환성 또는 배포 스위치 중 적어도 하나를 독립적으로 보호한다.

- 2026-07-30 폐기된 무게 우도와 세션 tray memory의 전용 테스트
  `test_likelihood.py`, `test_tray_memory.py`는 구현 파일과 함께 이미 삭제됐다.
- 2026-11-25 제거된 조기 종료와 구 냉동 행동별 정산(`freezer_actions`)의 전용 테스트도
  구현과 함께 삭제됐다(`test_perception.py`의 `TestEarlyTermination`, `test_service.py`·
  `test_t2_batch.py`의 조기 종료 케이스, `test_freezer_returns.py`의 행동별 재생 케이스,
  `test_freezer_session_returns.py`의 `legacy_action` 파라미터).
- 2026-11-25 로드셀 무게 안정화 판단으로 11-18 비전 우선 설계(커밋 4390e7a·8433acf)를
  되돌리면서 `test_freezer_vision_priority.py`, `test_hand_tracker.py`와 전용 fixture
  `freezer_cross_floor_20261116_evening.json`을 함께 삭제했다.
- `test_analyze_cli.py`의 폐기 shadow 필드 입력은 폐기 기능을 테스트하는 것이
  아니다. 과거 세션 아카이브를 새 분석기가 예외 없이 읽는 하위 호환 계약이다.
- `test_perception.py`의 tube 테스트는 폐기된 tube 다수결 몰수가 아니라 현재 남은
  진단 계측(`tube_diag`)이 판정에 개입하지 않는지 확인한다.
- `test_ghost_ledger.py`의 ghost 및 held 관련 테스트는 아직 `shadow`로 운용 중인
  기능을 보호한다. 기본 비활성 또는 shadow라는 이유만으로 삭제할 수 없다.
- `test_t2_batch.py`는 기본 OFF인 성능 레버가 켜져도 판정이 변하지 않는다는
  등가성 계약을 검증한다.

테스트를 삭제하려면 대응 생산 코드·환경변수·문서가 함께 폐기됐거나, 같은 실패
모드를 더 직접적인 테스트가 완전히 대체한다는 근거가 있어야 한다. 폐기 결정과
실측 근거는 `docs/07-rejected-and-retired.md`에 먼저 남긴다.

## 실행 방법

```bash
# 현재 저장소 venv 기준 전체 테스트
.venv/bin/python -m pytest tests -q

# 파일 또는 단일 케이스
.venv/bin/python -m pytest tests/test_gateway.py -q
.venv/bin/python -m pytest \
  tests/test_gateway.py::TestEdgeWatermark::test_missing_expected_trigger_times_out_to_error -q

# 수집 목록만 확인
.venv/bin/python -m pytest tests --collect-only -q

# 정적 검사
.venv/bin/ruff check .
```

CI는 FastAPI, NumPy, ffmpeg까지 설치해 환경 의존 테스트가 빠지지 않게 실행한다.
로컬 환경에 해당 의존성이 없으면 관련 테스트만 `skip`될 수 있다.

## 공용 픽스처

`conftest.py`는 테스트용 상품 `cola`, `water`, `bar170`, `bar178`과
`VisionCandidate` 생성 헬퍼 `cand()`를 제공한다. 테스트가 특정 상품명보다 무게,
재고, class ID와 같은 계약을 드러내도록 고정된 값으로 구성돼 있다.

## 파일별 목적과 검증 범위

| 파일 | 건수 | 만들어진 이유 | 주요 검증 내용과 유지 근거 |
|---|---:|---|---|
| `test_freezer_sessions_20261130_repeat.py` | 29 | 16:56 동일 테스트 3세션의 재발 | 실제 OPEN 상품과 원본 로드셀 BOCPD→트리거→CLOSE 재생, 저장 판정 CLOSE 재생, 안정 채널의 두 취출 후보 조합·원래 같은 SKU/모호 조합 보호, 공유 영상 순서의 양쪽 층 배정, 맞힌 near-gate PARTIAL 보존, 단품·전량 반납 6가지. 영상 추론은 저장된 전체/방향 후보로 대체한다. |
| `test_freezer_sessions_20261130.py` | 64 | 11-30 대패·다개 취출·공유 영상 오판정 | 저장 4세션, 비전 우세 정체성·수량 PARTIAL 보존, 개당 근접 폭 경계·안정 채널·재고·방향·carried 조건, 같은 종류 실제 두 개, 공유 관측 순서·하강 순서·모호 대응 거부, 반납 상쇄, ses-5 미해결 명시, 두 트레이 정체성 충돌의 층 합산 유일 조합 복구·같은 SKU 대안 포함·안정 끝점/혼합/다른 층/후보 모호성 가드, 복구 후 같은 층 단품/전량 반납·추가 취출·반납 후 재취출, 시작 무게 불안정·트레이 정체성 충돌 진단. |
| `test_freezer_sessions_20261127.py` | 47 | 2026-11-27 냉동 8세션과 11-30 CLOSE 보완 세 가지 | 저장 판정 재생·원본 불변·층 무게/트리거 수 보존, 근거 없는 다개 청구의 방향·득표·개수 조건과 CLOSE 재생성 차단, 같은 층 무게 불일치 반납의 관측·유일성·25g 경계·측정 기준 재선택 금지, 상품 채널 COMPLETE 보호의 상태·채널·다른 트리거·개수 게이트·층간 반납 조건. 미해결 모델 문제는 fixture의 known_gap에 남긴다. |
| `test_adapters.py` | 4 | 도메인 서비스와 FastAPI/프레임 어댑터의 결합 경계를 검증 | 게이트용 축소 뷰와 검출용 원본 프레임 분리, OPEN→trigger→CLOSE HTTP 흐름, health 배리어, 중복 트리거 응답. FastAPI 연동 회귀를 막으므로 유지한다. |
| `test_analyze_cli.py` | 29 | 운영 아카이브를 배포 후 분석하는 `analyze-sessions`의 정본 동작을 고정 | 청구 정오, 분위수, 개당 잔차, 트랙·held·ghost 계측, X/Y축 후보·왕복 구간·경계와 미기록 구분, 단건/기간 조회, 손상 파일 오류와 구 스키마 관용 파싱. 과거 운영 데이터 호환 때문에 유지한다. |
| `test_motion_direction.py` | 32 | 동작 방향 진단과 카메라 보정 | 취출/반납·왕복·가림·흔들림, X/Y축·반전·시점별 임계·경계 여유, 투표 무영향 |
| `test_freezer_camera_views.py` | 14 | 상단 top + 경사 side의 env 배선 | 두 카메라의 ROI·방향·손 검출 실제 파이프라인 기여, 공통 ROI와 side 경계 보정, 내부 ROI off, 냉장 경로 보존, 잘못된 설정 기동 실패 |
| `test_freezer_returns.py` | 41 | 냉동 기존 무게 판정 경로 복원 | 실측 접촉 패턴과 0→+100→−370의 일반 취출, 경계 미통과·반대 방향의 상품 확인, 미검출/종류 충돌 반납의 같은 층 무게 차감, 다른 층 종류 충돌의 세션 무게 차감(E2), 저무게 스킵과 상쇄 움직임의 영상 추론(D2, 트리거 무청구), 반납 안정화, 두 분석기, 아래 원점 ROI·기록, 신규 아카이브의 무게 이벤트·방향 진단 기록(`freezer_actions` 키 미기록) |
| `test_freezer_return_matching.py` | 49 | 비전 SKU + 실측 delta의 층간 반납 | 실기4세션의 저장 판정 재정산, 등록 무게 편차, 반납 허용오차 25g 경계, 동일 무게의 다른 SKU, 미검출 대기·모호 반납의 세션 무게 차감, 안정화 대기, 같은 층 무게 차감(동일 무게 SKU·영상 불일치 거부), 청구 없이 빠진 무게의 review·50g 무시·같은 층 반납 상쇄, 최종 delta 보존, 다개·여러 출발 층·재취출·이중 차감, 신구 저널·YAML 호환 |
| `test_freezer_sessions_20261125.py` | 39 | 2026-11-25 실기 9세션과 2026-11-26 CLOSE 보완 | 저장 판정 재생(③ 근사)의 청구·review 층·핵심 note, 정답과의 차이(known_gap), 비슷한 상품도 취출이 청구에 남음(개수 복원), ses-2 1층 가상 영상 6가지에서 102 복원, 같은 상품 왕복 무청구, 반납 허용오차 상수·상품 크기 기준, 개수 복원 가드, 상품 채널 실측, 세션 무게 반납의 관측·조합 가드, 손 떼기 합산, 트레이 분리, 작은 채널 판정 제외 |
| `test_freezer_simultaneous_20261201.py` | 20 | 12-01 동시 취출·층간 반납 7세션 | 원본 로드셀·저장 투표 자격·bbox 재생, 원본 불변·저널 왕복, 복구 상품의 같은 층/다른 층 반납 12개, 동시 묶음 반납·끝점 충돌. 4세션의 잔여 비전 문제를 명시 |
| `test_freezer_episode.py` | 56 | 동시 박스·하중 연결의 경계 | 겹친 박스·카메라 중복·단일 관측 제외, 실시간 트랙 근거, 실제 별도 취출 보존, 초기 하중과 진짜 반납 구분, 불안정 기준점·동일 무게 후보·재고 없음·냉장 가드, 층 무게 합계 보존. 추가 21개: 부적격 감소의 무게 재사용 금지, 하중/감소 채널 합계 검증, 잘못된 안정값 구분, 중간 타 층 반납의 시간순서 보존 |
| `test_freezer_shared_policy.py` | 34 | 트리거·CLOSE 공통 설정과 구간별 보호 | 비기본 COUNT_OCCAM·NEAR_FACTOR·COUNT_UNIT_SLACK, 낮은 합성 점수 복구, 반납 뒤 취출·같은/다른 층 반복 반납, 기존 청구/분리 창 뒤 복구, 후속 수량만 재검증, 과거 반납의 미래 차감 금지, 시간·채널·재고 충돌, 근거 부족/복수 해 거부 |
| `test_freezer_sessions_20261126.py` | 67 | 2026-11-26 실기 15세션, 들고 온 상품 규칙, 두 트레이에 걸친 상품, 손에 든 후보를 뺀 취출 재판정, 같은 한 상품만 보인 두 트레이, 다른 층에서 트리거 중 꺼낸 상품 | 저장 판정 재생(새 번호 1~12)의 청구·review 층·핵심 note, 다른 층 취출 → 이 층 취출 + 그 상품 반납 7가지(취출→반납·반납→취출·반납 방향 없음 ±50g·실제 취출만 보임·실제 취출 미검출·누름은 반납 아님), 다른 층에서 들고 온 반납 SKU만 취출 방향에 보이면 반납 연결·취출 무청구 review, 다른 SKU도 보이면 기존 분해, 같은 층 취출 이력은 들고 온 상품으로 보지 않음, 두 트레이가 함께 빠진 무게로 판정(실제 BOCPD 파이프라인)·다른 순간이면 합치지 않음·트레이 정체성 일치 요건, 취출 이력의 하강 합 측정, 손에 든 후보에 가린 취출 재판정(실제 파이프라인)·held 판정 없으면 미동작·재판정이 COMPLETE가 아니면 기존 유지·채택 층 review, 마감 정산이 확정 취출을 약한 후보로 교체하지 않음, 두 트레이가 같은 한 상품만 보면 트레이 무게만큼 partial 청구(근접 밴드 트레이 2개 → 2개, 밴드 밖 → 1개, 실제 파이프라인)·무게가 다른 상품이 설명하는 트레이는 세지 않음(3가지)·다른 상품이 3표 이상 보이면 미동작·2표 노이즈는 무시·무게가 맞으면 기존 COMPLETE 합산·손에 든 후보·트레이가 1개 무게만큼 안 빠지면 미동작, 다른 층에서 이 트리거 중 꺼낸 상품의 무게 불일치 재청구 제거·조건 5가지(하강 시각·혼합·상품 크기 미만·출처 무게 불일치·무게 일치)·두 층에서 같은 상품 하나씩은 둘 다 청구(4가지 무게)·트리거 중 꺼낸 상품을 이 층에 나중에 반납하면 0개, 층 무게로 확인된 PARTIAL 취출도 혼합 분해 이력(다른 층 반납 매칭)·확인 안 된 PARTIAL은 제외, 근접 밴드(20g 차)로 청구된 취출도 혼합 트리거 안 반납으로 취소·밴드 밖(35g)은 제외, 다음 층으로 들려 나간 상품은 꺼낸 층에서 유령이 아님(콤보 12+8)·다른 층에서 손 없이 보이면 유령 유지, 같은 무게대 1개 청구를 들려 나간 상품으로 교체(2세션)·조건 6가지(다음 층 head·이 층 head·표 수·청구 상품도 들려 감·무게 근접 밴드·다른 층 이미 청구) |
| `test_freezer_session_returns.py` | 41 | 저장 세션 재생으로 냉동 다른 층 반납과 잘못된 상쇄를 검증 | 저장 반납의 SKU·출발 층·실측 무게 보존, 채널 반납의 단일 상품 채널 요건, 동일 무게 중복의 취출 순서 일관성, 혼합 에피소드의 독립 증거 요건과 반납 대기, 미확정·구 기록 반납이 취출을 재사용시키지 않음, refit 대안 득표 요건, 이동 증거 YAML 왕복 |
| `test_freezer_coordinates.py` | 17 | 냉동 아래 원점 좌표 계약 | top·side 아래쪽 350px와 경계 포함, 손/bbox 보존, 비대칭 Y 경계 통과, X축 보존, 렌더 중심 표시·박스 위치. 픽셀 검증 1건은 numpy 필요 |
| `test_cross_zone.py` | 28 | 다른 존 영상이 섞여 발생한 오과금을 CLOSE 2차 패스에서 교정 | 시간 앵커, 오염 창, 상호 강등·self-fit·무게 가드, PARTIAL 재판정, 오염 PARTIAL 선택 제거와 정상 동일상품 PARTIAL 보존, 저널 왕복과 무겹침 진단. 승격된 기본 ON 기제이므로 핵심 회귀 테스트다. |
| `test_frames.py` | 7 | 추론량을 줄이는 모션 게이트가 손 존재 시 증거를 버리지 않도록 검증 | 첫 프레임, 정지/움직임, 손 래치, exit 확인, keepalive, 직전 통과 프레임 기준 비교. 프레임 누락이 판정 누락으로 직결돼 유지한다. |
| `test_frames_streaming.py` | 18 | 긴 AVI의 메모리 폭증 방지와 ffmpeg 스트리밍 최적화를 검증 | hwaccel 프로브와 CPU 폴백, lazy iterator와 자원 해제, NumPy/순수 Python 차분 등가성, generator 1회 소비, 게이트 뷰 순서. `ffmpeg`/`numpy` 환경 의존이다. |
| `test_gateway.py` | 16 | OPEN/CLOSE 상태기계와 결제 확정 시점을 보호 | 인과 배리어, 큐·로드셀·seq 조건, close grace/timeout, expected trigger 워터마크, 확정 1회 전달, 새 세션 리셋, 결제 타입·confidence. 외부 결제 경계라 중복처럼 보여도 삭제하지 않는다. |
| `test_ghost_ledger.py` | 15 | 여러 존에 나타난 무게 미지지 클래스의 ghost shadow를 검증 | ghost 성립 조건, 영상/시각 기반 에피소드 병합, 표 하한, off/shadow/active 동작과 정산기 결합. 승격 대기 중인 현행 계측이므로 유지한다. |
| `test_ingest.py` | 18 | 카메라 트리거 멱등성과 로드셀 시계열 해석 계약을 검증 | TTL 중복 제거, plateau 분석, 채널별 변화·안정화, 현재 primary인 BOCPD의 급변·creep·반품·평탄 시계열. 장치 입력의 첫 도메인 경계다. |
| `test_judgment.py` | 81 | 판정 전략 우선순위와 냉장/냉동 안전 불변식을 세밀하게 고정 | strict/relaxed 탐색, 재고·품절, 전량 설명, freezer vision-first, 저신뢰 near-gate 차단·롤백, refit, segment/count 조합, PARTIAL 거부권, 실기 사고 재현 및 롤백 노브. 가장 큰 순수 도메인 회귀 스위트다. |
| `test_ledger.py` | 28 | 트리거별 판정을 세션 단위 청구로 바꾸는 정산기를 검증 | 배리어, 멱등 확정, 반품·교차존·net delta, error policy, 냉동 재해석, 비전 조합 가드, 잠정 집계의 결제 차단. 금액 확정 안전성 때문에 유지한다. |
| `test_lifecycle.py` | 33 | 장시간 운영에서 상태·파일·메모리가 무한히 자라지 않도록 검증 | 결과 deque 상한, 세션 prune, 저널 일자 회전·보존·replay, 동시 poll/drain, cabinet/profile 및 env 설정 배선. 24h soak 전 자동 방어선이다. |
| `test_ops_logging.py` | 4 | 현장 장애 분석에 필요한 CLOSE 구조화 로그를 보장 | 정상·오류 세션 로그, 재폴링 중복 억제, 존별 무게·트리거 수·notes 포함. 기능 결과가 같아도 운영 관측성이 사라지는 회귀를 막는다. |
| `test_perception.py` | 50 | 검출 결과를 판정 후보로 축약하는 지각 계층을 검증 | 투표 분모·가중 confidence, 모션 변위·held shadow, tube 진단 무개입, side hand, hand-window 분모, 측정 불가 클래스 정책. 실기 오판의 주요 원인층이다. |
| `test_product_mapping.py` | 17 | Node 상품 필드를 YOLO class ID로 안정적으로 변환 | camel/snake 별칭, 영문명 대소문자 폴백, 미매핑 `-1`, OPEN 로그와 HTTP E2E. 매핑 실패로 allowlist가 비는 사고를 방지한다. |
| `test_render_cli.py` | 12 | 저장된 bbox를 당시 영상 기하에 맞게 재현하는 `render-session`을 검증 | mp4/JPG 생성, 장치 경로 remap, 누락 자료 안내, crop 원점, 그리기 primitive, 구 `kept=false` 레코드 제외. `ffmpeg`/`numpy` 환경 의존이다. |
| `test_render_cli_failures.py` | 2 | render CLI 실패 격리 | 마무리 인코드(`sink.close`) 실패 시 해당 카메라만 건너뛰고 나머지 출력 유지, 예상 밖 예외는 sink 정리(`abort`) 후 전파. `ffmpeg`/`numpy` 없이 실행된다. |
| `test_service.py` | 49 | 7단계 파이프라인과 서비스 파사드의 통합 동작을 검증 | 멀티트레이, 전체 세션 E2E, snapshot fail-closed, 중복·저무게·예외, 허용 클래스, 필터·재시도, 저널 replay, frame detection 저장, env 배선. 계층 간 연결 회귀를 잡는다. |
| `test_session_archive.py` | 30 | 오판정 사후 재구성용 세션 아카이브를 검증 | FINALIZED/ERROR 1회 저장, 보존기간, YAML→JSON 폴백, 저널 신규·누락 필드 호환, 냉동 이동 증거의 표준 YAML 저장과 구 `!!python/tuple` 아카이브 읽기, 정답 라벨 CLI, frame detection 포함. 운영 증거 보존 계약이다. |
| `test_t2_batch.py` | 18 | Jetson 지연 개선용 마이크로배치·프리페치가 판정을 바꾸지 않도록 검증 | 배치/비배치 결과 등가성, 잔여 배치, 예외·close 전파(앞 카메라 예외 시 미소비 side 프리페처 정리), 정적 batch 엔진, stream open 시점, tensor input 및 env 배선. 기본 OFF여도 재활성화 가능한 현행 코드라 유지한다. |
| `test_wire_contract.py` | 6 | Node·카메라가 의존하는 HTTP 필드 계약을 별도 고정 | `/trigger` 성공·중복, `change_timestamps`, 비디오 파일 사전 검증, `/api/health` 필수 필드. 내부 E2E와 목적이 달라 별도 유지한다. |

## 테스트가 겹쳐 보일 때의 구분

- `test_judgment.py`는 순수 판정 함수, `test_service.py`는 파이프라인 조립,
  `test_adapters.py`와 `test_wire_contract.py`는 HTTP 변환을 각각 검증한다.
- `test_ledger.py`는 정산 규칙, `test_gateway.py`는 확정 시점과 응답 수명주기를
  검증한다.
- `test_frames.py`는 모션 게이트 규칙, `test_frames_streaming.py`는 프레임 공급과
  자원 수명주기를 검증한다.

같은 시나리오가 여러 층에 나타나더라도 실패 위치와 보호 계약이 다르므로 단순
중복으로 보지 않는다.
