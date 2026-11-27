# NFR 설계 패턴 (NFR Design Patterns) — U2 collection

- 근거: [collection-nfr-design-plan.md](../../plans/collection-nfr-design-plan.md) 답변 (Q1 A · Q2 A · Q3 A · Q4 B) · 2절 (질문 없이 정한 것), [nfr-requirements.md](../nfr-requirements/nfr-requirements.md) (KNFR 21개), [tech-stack-decisions.md](../nfr-requirements/tech-stack-decisions.md), [collection functional-design](../functional-design/)
- 패턴 ID `KNP-nn`. 구현 위치는 [logical-components.md](logical-components.md) 의 `KLC-nn`
- 큐 · 캐시 · 서킷 브레이커 같은 인프라 패턴 없음 (로컬 단일 사용자, 수집은 하루 몇 번 · 한 번에 하나). 확장 패턴도 두지 않음 (보유 50개 이하)

## 1. 브라우저 프로세스

### KNP-01 띄우거나 붙기 (Q1 A)
- 순서: ① `http://127.0.0.1:<포트>/json/version` 을 2초 제한으로 확인 → 응답이 있으면 **그 브라우저에 붙음** (누가 띄웠는지 묻지 않음) ② 없으면 Edge 를 실행하고 포트가 응답할 때까지 0.5초 간격으로 최대 20초 기다림 → 붙음
- 포트 = `PM_BROWSER_DEBUG_PORT`, 기본 **9334** (화면 탐색 도구 9333 과 겹치지 않게)
- 실행 파일: `PM_BROWSER_PATH` → Edge 기본 경로 2곳 → Chrome 기본 경로 2곳. 없으면 `NO_BROWSER` ("Edge 를 찾지 못했습니다 — 직접 입력 · CSV 를 쓰세요")
- 실행 인자 (순수 함수 `build_launch_args` 가 만듦, 테스트 대상): `--remote-debugging-port=<포트>` · `--remote-debugging-address=127.0.0.1` · `--user-data-dir=<data>/browser-profile` · `--no-first-run` · `--no-default-browser-check` · 시작 주소. 자동화 표시 인자는 넣지 않음
- 앱과 떨어진 프로세스로 실행 (앱이 죽어도 창은 남음 → 다음 실행 때 ① 로 다시 씀)
- 20초 안에 포트가 응답하지 않으면 `BROWSER_START_FAILED`
- 대응: KNFR-SEC-04, KNFR-USA-03, BR-LOGIN-01 · 02 · 06 · KLC-01

### KNP-02 앱은 브라우저를 닫지 않음 (변경 2026-11-27)
- 수집이 끝나면 (성공 · 실패 · 취소) Playwright 연결만 끊음 — 창 · 로그인 상태는 그대로 (BR-LOGIN-06)
- **앱을 끝내도 수집용 Edge 창을 닫지 않음.** 닫는 것은 사용자뿐. 다음 수집 · 다음 실행 때 포트에 떠 있으면 KNP-01 ① 로 그 창에 붙어 다시 씀
- 처음 설계는 "앱 종료 훅에서 이번 실행에서 직접 띄운 창만 CDP 로 닫음" 이었으나 사용자 요청으로 뺌 (닫기 함수 · 종료 훅 · "내가 띄움" 기억 삭제)
- 앱 화면에 닫기 버튼은 두지 않음 (Q4 B). README 와 성공 알림에 "사용이 끝나면 브라우저 창을 닫으세요" 문구
- 따라오는 것: 로그인된 창과 디버깅 포트 (127.0.0.1) 가 앱이 꺼진 뒤에도 사용자가 닫을 때까지 열려 있음 → README 에 안내 (KNFR-SEC-04)
- 대응: KNFR-SEC-04, BR-LOGIN-06 · KLC-01

### KNP-03 탭 1개만 (변경 2026-11-27)
- 붙은 뒤 고르는 순서: ① 앱이 기억해 둔 탭 (이번 실행에서 쓴 탭) ② 없으면 **이미 열려 있는 삼성증권 탭** (앱을 다시 시작했거나 방금 띄운 브라우저의 시작 탭) ③ 삼성증권 탭이 하나도 없을 때만 새 탭을 열어 시작 주소로 이동
- 이미 삼성증권 화면인 탭은 시작 주소로 다시 이동하지 않음 (로그인 상태 유지). 삼성증권이 아닌 탭은 읽지도 움직이지도 않음
- 처음 설계는 "앱이 직접 연 탭만, 기억이 없으면 새 탭" 이었으나, 앱 재시작 뒤 로그인된 창을 두고 새 탭 · 창이 열려 사용자 요청으로 바꿈. 수집용 브라우저는 앱 전용 프로필이라 그 안의 삼성증권 탭은 수집용으로 봄
- 탭에 붙을 때 확인 창 처리기를 달아 항상 닫기 (KNP-07)
- 대응: BR-LOGIN-06, KNFR-SEC-03 · KLC-02

## 2. 시간 · 실패

### KNP-04 단계별 시간 제한, 다시 시도 없음 (Q2 A)
- 모든 화면 동작에 시간 제한을 직접 줌: 이동 15초, "조회" 뒤 표 표시 15초, 요소 찾기 10초 (상수 한 곳). 넘으면 그 항목 이름으로 `ReadFailureError` → `READ_FAILED`
- 자동으로 다시 시도하지 않음. 사용자가 "잔고 수집" 을 다시 누르면 KNP-01 ① 로 열려 있는 창에 붙어 바로 다시 수집
- 전체 420초는 U1 JobRunner (LC-07) 가 겁. 로그인 대기 300초는 KNP-05
- 최악 시간 (로그인 뒤): 이동 15 + 탭 10 + 계좌 선택 10 + 조회 15 + 읽기 10 = 60초 → KNFR-PERF-01 안
- 대응: KNFR-PERF-01 ~ 03 · KLC-02, KLC-06

### KNP-05 로그인 신호 (작업별 메모리 신호)
- `LoginSignals`: 작업 ID → `asyncio.Event`. `POST /collect/{job}/logged-in` 이 켬 (없는 작업 · 끝난 작업이면 무시)
- 작업은 "신호 · 창 닫힘 · 남은 로그인 시간" 중 먼저 온 것을 기다림 (`asyncio.wait`, FIRST_COMPLETED)
  - 신호 → 로그인 표시 확인. 없으면 신호를 끄고 진행 문구를 "로그인이 확인되지 않았습니다…" 로 바꾼 뒤 남은 시간 안에서 다시 기다림 (BR-LOGIN-04)
  - 창 닫힘 → `BROWSER_CLOSED`, 시간 다 됨 → `LOGIN_TIMEOUT`
- 로그인 마감 시각은 작업 시작 때 한 번 정함 (다시 기다려도 늘어나지 않음). 남은 시간은 화면이 작업 시작 시각으로 계산해 표시 (KNFR-USA-01)
- 작업이 끝나면 (`finally`) 신호를 지움. DB 에는 두지 않음 — 앱이 다시 시작되면 U1 이 RUNNING 작업을 정리 (BR-JOB-04)
- 대응: KNFR-PERF-03, KNFR-USA-01, BR-LOGIN-04 · 05 · KLC-07

### KNP-06 전부 아니면 안 함
- 순서 고정: 읽기 → 해석 → 변환 → 합계 확인 → U1 입력 검증 → 저장. 저장은 맨 끝에 U1 저장소의 트랜잭션 1개 (스냅샷 + 보유 종목). 그 앞 단계는 DB 에 쓰지 않음
- 실패는 모두 `CollectFailure(원인, 문구)` 하나로 모아 U1 `JobFailed(code, message)` 로 올림 → 작업 FAILED, 화면 문구. 취소는 `CancelledError` 를 그대로 올림 (U1 이 CANCELLED 로 기록)
- 테스트: 실패 원인마다 저장소 저장 호출 0번
- 대응: KNFR-REL-01 · 02, BR-SAVE-01 ~ 03 · KLC-05, KLC-06

## 3. 보안

### KNP-07 누르기 · 이동은 검사 함수로만
- `safe_click(항목)`: 어댑터에서 `click` 을 부르는 유일한 곳. 누르기 직전에 ① 항목이 selectors 의 **누르기 허용 목록** (퇴직연금 탭 · "조회") 에 있음 ② 실제 요소의 글자에 금지 글자 (주문 · 매수 · 매도 · 매매 · 이체 · 신청 · 변경 · 해지 · 로그아웃) 가 없음. 어기면 누르지 않고 `ReadFailureError(항목)`
- 계좌 선택은 선택 칸 (`select`) 의 항목 고르기 1곳 (`safe_select`) — 고를 항목 글자에 같은 금지 글자 검사
- `safe_goto(주소)`: `goto` 를 부르는 유일한 곳. 이동 전 주소 · 이동 뒤 실제 주소의 호스트가 `samsungpop.com` 또는 그 하위인지 검사. 벗어나 있으면 읽지 않고 실패. 사이트가 불러오는 외부 자원 요청은 막지 않음
- 화면 안 frame 은 호스트가 `samsungpop.com` 인 것만 읽음 (보안 프로그램 frame 제외)
- 확인 창 (alert · confirm · prompt) 은 항상 닫기 (취소)
- 코드 검사 테스트: `collection/` 소스에 `.fill(` · `.type(` · `.press(` · `keyboard` · `cookies(` · `storage_state` · `add_cookies` · `localStorage` 가 없음, `.click(` · `.goto(` · `select_option(` 은 각 검사 함수 안에만 있음
- 대응: KNFR-SEC-01 ~ 03, BR-NAV-03 · 04, BR-LOGIN-03 · KLC-03

### KNP-08 계좌번호는 어댑터 밖으로 나가지 않음
- 계좌 선택 칸의 항목 글자는 어댑터 안에서 `account_type_of(글자)` 로 계좌유형 부분만 남김 (숫자 · `-` · `*` 덩어리 제거). 어댑터가 돌려주는 `RawTables.account_labels` 에는 계좌유형만 있음
- 고를 항목은 칸 안의 순번으로 기억 (글자 · 값을 밖에 내보내지 않음)
- 예외 · 로그 문구에는 selectors 의 항목 이름만 씀 (화면에서 읽은 글자를 넣지 않음). U1 가림 필터 (LC-08) 도 그대로 거침
- 테스트: 계좌번호 모양이 든 견본으로 수집 → 스냅샷 · 작업 결과 · 로그 · 오류 문구에 그 모양 없음
- 대응: KNFR-SEC-06, BR-CLOG-02 · KLC-02

### KNP-09 프로필은 브라우저 것
- `data/browser-profile/` 은 Edge 만 읽고 씀. 앱 코드는 폴더를 만들고 경로를 넘기기만 함. `.gitignore` (`data/`) · U1 백업 (DB 파일만) 대상 아님 — 테스트로 확인
- 대응: KNFR-SEC-05, BR-LOGIN-02 · 03 · KLC-01

## 4. 읽기 · 해석

### KNP-10 읽기와 해석 분리
- 어댑터 → `RawTables` (글자만): 표 3개 (상품 · 요약 · 현금잔고) 의 머리 줄 · 본문 줄 글자 목록 + 계좌유형 목록 + 읽은 시각. 표는 화면 안에서 스크립트 1번으로 한꺼번에 꺼냄 (칸마다 왕복하지 않음)
- 도메인 `parse_balance(RawTables, 열 이름 설정) -> RawBalance`: 머리 글자로 열 찾기 (순서 무관), 2줄 = 상품 1개, 숫자 읽기. 못 찾으면 `ReadFailure(항목 이름)`
- 도메인 `to_snapshot_input(RawBalance) -> 스냅샷 입력`: 종류 판정 · 변환 · 합계 확인
- 도메인은 Playwright · selectors 모듈을 import 하지 않음 — 열 이름 설정은 서비스가 값으로 넘김 (계층 검사 테스트)
- 대응: KNFR-REL-03, KNFR-MNT-04, KNFR-PERF-01, BR-READ-01 ~ 07 · KLC-02, KLC-05

### KNP-11 선택자 한 곳 + 형식 검사
- `collection/adapters/selectors.py` 의 `SELECTORS` (데이터클래스): 주소 2개, 로그인 표시, 탭 · 계좌 선택 · "조회", 표 3개, 열 이름, 금지 글자, 누르기 허용 목록. 항목마다 `name` (화면 문구에 쓰는 한국어) · `selector` · `description`
- 테스트: ① 빈 값 · 중복 이름 없음 ② 누르기 허용 목록의 항목 이름 · 선택자에 금지 글자 없음 ③ 주소가 `https://` + `samsungpop.com` ④ `collection/` 의 다른 파일과 다른 unit 에 `samsungpop` · 선택자 문자열 없음
- 대응: KNFR-MNT-01 · 02, US-03-AC1 · AC2 · KLC-04

### KNP-12 실패 로그 (Q3 A)
- 읽기 실패 1건 = WARNING 1줄: `수집 실패: 원인 READ_FAILED 항목 "매입원금" 선택자 "…" 찾은 열 [상품명, 수량, 매입금액, …]`. 시각은 로그 형식에 있음
- "찾은 열" = 그 표의 머리 줄 글자. 줄마다 60자까지, 숫자가 4자리 이상 이어지면 `****` 로 가림, 최대 30개. 표를 아예 못 찾았으면 "찾은 열 없음"
- 본문 줄 · 금액 · 상품명 · 계좌 글자는 넣지 않음. 다른 실패 (합계 불일치 · 알 수 없는 상품 등) 는 원인 코드만 (알 수 없는 상품의 이름 · 코드는 화면 문구에만, 로그에는 코드 모양만: 길이 · 앞 2글자)
- 성공 = INFO 1줄: `수집 완료: 상품 7 (ETF 3 채권 1 예금 2 현금성 1) 12.3초` — 금액 없음
- 대응: KNFR-MNT-03 (열 이름 추가로 고침), BR-CLOG-01 ~ 03 · KLC-06

## 5. 테스트

### KNP-13 견본 + 가짜 세션
- 견본 HTML (`tests/collection/fixtures/`): 구조만 본뜨고 값은 지어냄. 정상 1개 (7줄: ETF 3 · 채권 1 · 예금 2 · 현금성 1) + 변형 5개 (열 이름 바뀜 · 열 순서 바뀜 · 둘째 줄 빠짐 · 알 수 없는 상품 · 보유 0개). 성능용 50개는 코드로 만듦
- 견본 → `RawTables` 는 테스트 도우미 (표준 `html.parser`) 가 만듦 → 실제와 같은 `parse_balance` 에 넣음
- `FakeBrokerSession`: 정해 둔 `RawTables` · 실패 · 지연 · 창 닫힘을 돌려줌 → 서비스 흐름, 실패 원인 전부, 로그인 신호 · 취소 · 시간 초과 테스트
- Playwright 어댑터 자체는 기본 `pytest` 에서 실행하지 않음 (import 만 확인). 실제 수집은 사용자가 1회 수동 확인하고 code-summary 에 기록
- 견본 검사 테스트: fixtures 에 계좌번호 모양 · `mask.txt` 단어 없음
- 대응: KNFR-REL-03 ~ 05 · KLC-10

## 6. 사용성

### KNP-14 상태 조각 재사용
- U1 JobStatusPanel 의 조회 (1.5초) 를 그대로 쓰고 COLLECT 작업만 U2 템플릿으로 그림: 로그인 대기 (남은 시간 · 버튼 2개) → 진행 문구 → 성공 (현황으로 이동 + 한 줄 요약 + "사용이 끝나면 브라우저 창을 닫으세요") / 실패 (원인 문구 + 직접 입력 · CSV)
- 버튼은 POST (U1 OriginGuard 대상)
- 대응: KNFR-USA-01 ~ 03, BR-CUI-01 ~ 03 · KLC-08

## 7. KNFR ↔ 패턴

| KNFR | 패턴 |
| --- | --- |
| PERF-01 | KNP-04, KNP-10 |
| PERF-02 | KNP-04 |
| PERF-03 | KNP-04, KNP-05 |
| REL-01 · 02 | KNP-06 |
| REL-03 | KNP-10, KNP-13 |
| REL-04 · 05 | KNP-13 |
| SEC-01 ~ 03 | KNP-07 |
| SEC-04 | KNP-01, KNP-02 |
| SEC-05 | KNP-09 |
| SEC-06 | KNP-08 |
| MNT-01 · 02 | KNP-11 |
| MNT-03 | KNP-12 |
| MNT-04 | KNP-10 |
| USA-01 | KNP-05, KNP-14 |
| USA-02 | KNP-14 |
| USA-03 | KNP-01, KNP-14 |

### tech-stack "NFR Design 으로 넘기는 것"

| 항목 | 정한 곳 |
| --- | --- |
| 디버깅 포트 · 떠 있는 브라우저 재사용 · 앱 종료 때 닫기 | KNP-01, KNP-02 (포트 9334, 앱 종료 때 닫지 않음으로 변경) |
| 로그인 대기 신호 | KNP-05 |
| 누르기 · 주소 제한 · 확인 창 | KNP-07 |
| 화면 견본 범위 | KNP-13 |
