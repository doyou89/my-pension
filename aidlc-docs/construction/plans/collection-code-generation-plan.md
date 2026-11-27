# Code Generation 계획 — U2 collection

> **이 계획이 U2 collection 코드 생성의 유일한 기준 (single source of truth) 이다.** Part 2 는 아래 Step 을 순서대로만 실행하고, 끝난 Step 은 바로 `[x]` 로 표시한다.

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 프로젝트 유형 · 위치 | Greenfield, workspace 루트 `e:\pension_manager`. 다중 unit 모놀리스 → `src/pension_manager/collection/`, `tests/collection/`. U1 파일은 그 자리에서 고침 |
| 구현 스토리 | US-01 잔고 자동 수집 (AC 6), US-02 수집 실패 안내 (AC 4), US-03 선택자 관리 (AC 3) — AC 13개 |
| 설계 입력 | [functional-design](../collection/functional-design/) (BR-LOGIN · NAV · READ · SAVE · CFAIL · CLOG · CUI, F1 ~ F3, 검산 예시), [nfr-requirements](../collection/nfr-requirements/) (KNFR 21), [nfr-design](../collection/nfr-design/) (KNP-01 ~ 14, KLC-01 ~ 10, P1 서명) |
| 의존 unit | U1: `JobRunner` (COLLECT · `JobFailed`), `SnapshotInputService` (검증 + 저장), 모델 (`Holding` · `Snapshot` · `Source.AUTO` · `Kind`), 입력 검증 (BR-IN), 설정 · 로그 · 시계, 웹 골격 (`features["collect_enabled"]`, `job_status.html`, OriginGuard). U3 · U4 와 의존 없음 |
| 제공 계약 | 스냅샷 (출처 AUTO) — U1 현황 · U3 · U4 가 기존 저장소로 읽음 (새 계약 없음) |
| 소유 DB 테이블 | 없음 (스냅샷 · 작업은 U1 테이블) |
| 경계 밖 | 로그인 입력 · 주문 · 매수 가능 목록 읽기 (BR-SAVE-05), 실제 삼성증권 화면 자동 테스트 (사용자 수동 1회) |

### 화면 값이 필요한 것

- `selectors.py` 의 주소 · 선택자 · 표 머리 글자는 화면 탐색 결과 (`.lab/screen-explorer/out/` 의 계좌잔고 퇴직연금 탭 `page.json` · `text.md`) 에서 **구조 (주소, 요소 id · 이름, 표 설명, 머리 글자) 만** 읽어 채움. 금액 · 상품명 · 계좌 글자는 코드 · 견본 · 문서에 옮기지 않음
- 탐색 결과에서 확정하지 못한 선택자는 `selectors.py` 에 "수동 확인 필요" 로 표시하고 Step 9 수동 확인 때 맞춤

## 2. 코드 위치

```text
src/pension_manager/
├── app.py                                  ← 수정 (U2 조립 · 종료 훅)
├── core/
│   ├── adapters/settings.py                ← 수정 (PM_BROWSER_DEBUG_PORT · PM_BROWSER_PATH, browser_profile_dir)
│   ├── domain/models.py                    ← 수정 (BROWSER_JOB_KINDS = COLLECT 만, BR-CFAIL-04)
│   ├── ports/external.py                   ← 수정 (P1 서명, RawTables · RawTable, BrowserUnavailableError)
│   ├── services/snapshot_input.py          ← 수정 (save_collected: 검증 + AUTO 저장)
│   └── web/templates/{holdings, manual, job_status}.html  ← 수정 (수집 버튼 · 성공 알림 · COLLECT 조각 넘김)
└── collection/                             ← 새로 만듦
    ├── domain/   models.py · parser.py · convert.py · text_rules.py
    ├── services/ collection.py · login_signal.py
    ├── adapters/ selectors.py · browser.py · safe_actions.py · samsung.py
    └── web/      routes.py · templates/collect_status.html
tests/collection/  fixtures/ (견본 HTML 6개) · helpers.py · domain/ · services/ · adapters/ · web/
tests/fakes/broker.py                       ← 새로 만듦 (FakeBrokerSession · 가짜 수집기)
.env.example · README.md · pyproject.toml   ← 수정
```

## 3. 실행 Step

### Step 1 — 의존성 · 설정 · 포트 (U1 수정)
- [x] `pyproject.toml` 에 `playwright` 추가, `uv lock` · `uv sync` (브라우저 내려받기 안 함)
- [x] `settings.py`: `browser_debug_port` (기본 9334, 1024 ~ 65535) · `browser_path` (비움 = 자동 찾기) · `browser_profile_dir` (`data/browser-profile`). `.env.example` 에 2줄
- [x] `ports/external.py`: `RawTable` (머리 · 줄 글자) · `RawTables` (표 3개 · 계좌유형 목록 · 읽은 시각), `BrowserUnavailableError`, `ReadFailureError(field, selector, found_headers)`, `BrokerSession` = `is_logged_in` · `wait_closed` · `read_dc_balance` · `close` (logical-components 3절)
- [x] `models.py`: `BROWSER_JOB_KINDS = {COLLECT}` + 기존 작업 테스트 고침
- [x] `snapshot_input.py`: `save_collected(holdings, cash, taken_at)` — U1 입력 검증 (BR-IN) 통과 시 AUTO 스냅샷 1건 저장, 위반이면 저장하지 않고 위반 목록 반환 (BR-SAVE-02 · 03) + 테스트
- 스토리: US-01-AC4, US-02-AC2

### Step 2 — 도메인 (KLC-05)
- [x] `domain/models.py`: `RawProduct` · `RawBalance` · `ProductType` · `CollectFailure` (원인 11종 · 문구) · `ColumnNames` · `CollectedSnapshot`
- [x] `domain/text_rules.py`: 금지 글자 판정, `account_type_of`, 로그용 열 이름 가림 (KNP-07 · 08 · 12)
- [x] `domain/parser.py`: `parse_balance(RawTables, ColumnNames)` — 머리 글자로 열 찾기, 2줄 = 상품 1개, 상품명 (코드) 나누기, 숫자 읽기 (BR-READ-01 ~ 03)
- [x] `domain/convert.py`: 종류 판정, ETF · 채권 · 예금 · 현금성 변환, 합계 확인 (BR-READ-04 ~ 07, BR-SAVE-01)
- 스토리: US-01-AC3 · AC4, US-02-AC1, US-03-AC2

### Step 3 — 견본 · 도메인 테스트 (KLC-10)
- [x] `tests/collection/fixtures/`: 정상 1 + 변형 5 (열 이름 바뀜 · 열 순서 바뀜 · 둘째 줄 빠짐 · 알 수 없는 상품 · 보유 0개), 값은 지어냄. `helpers.py`: 견본 → `RawTables` (`html.parser`), 50개 생성기
- [x] `tests/collection/domain/`: FD 검산 예시와 같은 모양의 지어낸 값 (ETF 반올림 · 채권 · 예금 · 현금성 · 합계), 변형 견본별 실패 원인, 숫자 읽기 경계, 종류 판정 표, 금지 글자 · 계좌유형 · 열 이름 가림, 50개 1초 (KNFR-PERF-01), 견본에 계좌번호 모양 없음
- 스토리: US-01-AC3 ~ AC5, US-02-AC1, US-03-AC2

### Step 4 — 서비스 (KLC-06 · 07)
- [x] `services/login_signal.py`: `LoginSignals` (만들기 · 켜기 · 기다리기 · 지우기)
- [x] `services/collection.py`: `start_collection` · `confirm_login` · `run_collection` (F2 8단계: 열기 → 로그인 대기 (신호 · 창 닫힘 · 마감, KNP-05) → 읽기 → 해석 · 변환 · 검증 → 저장), 실패 → `JobFailed`, 실패 · 성공 로그 (KNP-12), `finally` 에서 연결 끊기 · 신호 지우기
- [x] `tests/fakes/broker.py` + `tests/collection/services/`: 성공 흐름, 실패 원인 11종마다 저장 0건, 로그인 미확인 → 다시 기다림, 로그인 시간 초과 · 창 닫힘 · 취소 · 전체 시간 초과, 계좌 0개 · 2개, 로그에 금액 · 상품명 · 계좌번호 없음 · 열 이름 있음, 수집 중 다시 누르면 같은 작업
- 스토리: US-01-AC1 · AC4 · AC5, US-02-AC1 ~ AC4, US-03-AC3

### Step 5 — 어댑터 (KLC-01 ~ 04)
- [x] `adapters/selectors.py`: `SELECTORS` (주소 · 로그인 표시 · 탭 · 계좌 선택 · 조회 · 표 3개 · 열 이름 · 금지 글자 · 누르기 허용 목록), 화면 탐색 결과의 구조 값으로 채움
- [x] `adapters/browser.py`: `find_browser` · `build_launch_args` · `BrowserLauncher` (포트 확인 → 붙기 또는 실행, 내가 띄움 기억, 닫기 — KNP-01 · 02)
- [x] `adapters/safe_actions.py`: `safe_click` · `safe_select` · `safe_goto` · 확인 창 닫기 · frame 호스트 검사 (KNP-07)
- [x] `adapters/samsung.py`: `PlaywrightCollector` · `PlaywrightBrokerSession` (앱 탭 고르기, 로그인 표시, 계좌잔고 이동 → 탭 → 계좌 → 조회, 표 꺼내기, 계좌유형만 남기기, 단계별 시간 제한 — KNP-03 · 04 · 08 · 10)
- [x] `tests/collection/adapters/`: 선택자 형식 검사 (KNP-11), 실행 인자 (127.0.0.1 · 포트 · 프로필), 실행 파일 찾기 · 없음, 포트 응답 확인 (가짜), 검사 함수 (가짜 요소: 허용 목록 밖 · 금지 글자 · 다른 호스트), 어댑터 import 확인
- 스토리: US-01-AC2 · AC3 · AC6, US-03-AC1 · AC2

### Step 6 — 화면 (KLC-08 · 09)
- [x] `web/routes.py`: `POST /collect` · `POST /collect/{job}/logged-in`, `install_collection` (템플릿 폴더, `collect_enabled`, COLLECT 결과 링크 `/?collected={id}`)
- [x] `web/templates/collect_status.html`: 로그인 대기 (남은 시간 · 버튼 2개) · 진행 · 성공 · 실패 (원인 문구 + 직접 입력 · CSV), data-testid 9개
- [x] U1 `job_status.html` (COLLECT 는 U2 조각), `holdings.html` · `manual.html` (수집 버튼 = POST, 성공 알림 + "사용이 끝나면 브라우저 창을 닫으세요"), `routes.py` 현황에 `collected` 처리
- [x] `app.py`: U2 조립, 종료 때 `BrowserLauncher.close_if_owned`
- [x] `tests/collection/web/`: 버튼 표시, 수집 시작 조각, 로그인 완료 · 취소, 남은 시간, 실패 문구 + 링크 2개, 성공 알림, Origin 없는 POST 거절, Edge 없음 문구
- 스토리: US-01-AC1 · AC4, US-02-AC1 · AC3 · AC4

### Step 7 — 구조 검사 · 문서
- [x] `tests/core/test_architecture.py`: U2 계층 (도메인 순수, Playwright import 3곳만), 금지 함수 이름 없음 · `click` · `goto` · `select_option` 은 검사 함수에만 (KNP-07), `samsungpop` · 선택자는 `selectors.py` 에만 (KNP-11), 프로필 폴더가 `.gitignore` · 백업 대상 밖 (KNP-09)
- [x] `aidlc-docs/construction/collection/code/code-summary.md` (파일 · 규칙 대응 · AC ↔ 테스트 · 수동 확인 기록 자리)
- [x] `README.md`: 잔고 수집 사용법, 디버깅 포트 안내 · 창 닫기, `PM_BROWSER_*` 설정, 화면이 바뀌었을 때 `selectors.py` 고치는 법

### Step 8 — 전체 점검
- [x] `ruff check` · `ruff format --check`, `pytest` 전체 (U1 + U2 + U3 + U4), 커버리지 (U2 도메인 · 서비스 90% 이상), 앱을 띄워 수집 버튼 → Edge 가 열리고 로그인 대기 화면이 나오는지 · 취소가 되는지 확인 (로그인은 하지 않음)

### Step 9 — 실제 수집 수동 확인 (사용자, KNFR-REL-05)
- [x] 사용자가 직접 로그인 → "로그인 완료" → 현황에 잔고가 들어오는지, 60초 이내인지 확인. 선택자가 안 맞으면 `selectors.py` 를 고치고 다시 확인. 결과를 code-summary 에 기록 (금액은 적지 않음)
- 스토리: US-01-AC3 ~ AC5 (실제 화면)

## 3-1. 실행 뒤 바뀐 것 (Step 문구는 실행 당시 기록 그대로)

- Step 5 · 6 의 "내가 띄움 기억, 닫기" · "종료 때 `BrowserLauncher.close_if_owned`": 2026-11-27 변경 요청으로 **앱은 수집용 브라우저를 닫지 않음** — 닫기 함수 · 종료 훅을 지움 (NFR Design KNP-02, code-summary 2절)
- Step 5 의 탭 고르기: 기억해 둔 탭이 없으면 열려 있는 삼성증권 탭을 그대로 씀 (KNP-03)
- Step 5 의 화면 순서: DC 계좌가 이미 골라져 있으면 "조회" 를 누르지 않음 (FD BR-NAV-01 메모)
- Step 7 의 "Playwright import 3곳만": 실제로는 `samsung.py` 한 곳

## 4. 스토리 추적

| 스토리 | AC | 구현 Step | 테스트 Step | 완료 |
| --- | --- | --- | --- | --- |
| US-01 잔고 자동 수집 | AC1 ~ AC6 | 1, 2, 4, 5, 6 | 3, 4, 5, 6, 7, 9 | [x] |
| US-02 수집 실패 안내 | AC1 ~ AC4 | 1, 2, 4, 6 | 3, 4, 6 | [x] |
| US-03 선택자 관리 | AC1 ~ AC3 | 2, 4, 5 | 3, 4, 5, 7 | [x] |

- 13 / 13 AC 가 구현 · 테스트 Step 에 배정됨. 전체 9 Step (Step 9 는 사용자 수동 확인)
- 질문 없음 (FD · NFR 단계에서 모두 정해짐)
