# 논리 컴포넌트 (Logical Components) — U2 collection

- 근거: [nfr-design-patterns.md](nfr-design-patterns.md) (KNP-01 ~ 14), [components.md](../../../inception/application-design/components.md) (C6 · C14 · P1), [core logical-components](../../core/nfr-design/logical-components.md) (LC-01 · 03 · 07 · 08 · 10)
- 외부 인프라 컴포넌트 없음. 앱 밖에 있는 것은 Edge 프로세스 1개 (앱이 띄우거나 붙음). 새 테이블 없음 (스냅샷 · 작업은 U1 테이블)
- `KLC-nn` = U2 논리 컴포넌트

## 1. 목록

| ID | 논리 컴포넌트 | 책임 | 패턴 | 위치 (예정) |
| --- | --- | --- | --- | --- |
| KLC-01 | BrowserLauncher | 포트 확인 → 붙기 또는 Edge 실행 (`build_launch_args`), 실행 파일 찾기, 방금 띄웠는지 기억 (시작 탭 고르기용). 닫지 않음 (변경 2026-11-27) | KNP-01, KNP-02, KNP-09 | `collection/adapters/browser.py` |
| KLC-02 | PlaywrightBrokerSession (C14, P1 구현) | `connect_over_cdp`, 앱 탭 고르기, 로그인 표시 확인, 계좌잔고 이동 → 탭 → 계좌 고르기 → 조회, 표 3개 꺼내 `RawTables` 로, 창 닫힘 알림, 연결 끊기 | KNP-03, KNP-04, KNP-08, KNP-10 | `collection/adapters/samsung.py` |
| KLC-03 | SafeActions | `safe_click` · `safe_select` · `safe_goto` · 확인 창 닫기 · frame 호스트 검사 — 화면을 바꾸는 호출이 있는 유일한 곳 | KNP-07 | `collection/adapters/safe_actions.py` |
| KLC-04 | Selectors (SelectorConfig) | 주소 · 선택자 · 표 머리 글자 · 금지 글자 · 누르기 허용 목록 | KNP-11 | `collection/adapters/selectors.py` |
| KLC-05 | 도메인: 표 해석 · 변환 · 검증 | `RawTables` · `RawBalance` · `RawProduct` · `CollectFailure`, `parse_balance`, 종류 판정, `to_snapshot_input`, 합계 확인, 금지 글자 판정 · `account_type_of` · 로그용 열 이름 가림 (순수 함수) | KNP-06, KNP-08, KNP-10, KNP-12 | `collection/domain/` (models · parser · convert) |
| KLC-06 | CollectionService (C6) | `start_collection` · `confirm_login` · 작업 본문 `run_collection` (F2 8단계), 실패 → `JobFailed`, 실패 · 성공 로그, 저장 (U1 스냅샷 입력 서비스) | KNP-04, KNP-05, KNP-06, KNP-12 | `collection/services/collection.py` |
| KLC-07 | LoginSignals | 작업 ID → 신호 (`asyncio.Event`), 켜기 · 기다리기 · 지우기 | KNP-05 | `collection/services/login_signal.py` |
| KLC-08 | CollectionWeb (C13 의 U2 부분) | `POST /collect` · `POST /collect/{job}/logged-in`, COLLECT 작업 상태 템플릿, 수집 버튼 켜기 (`collect_enabled`), 성공 알림 (`/?collected=`) | KNP-14 | `collection/web/` |
| KLC-09 | 설치 | `app.py` 에서 U2 조립 (설정 → Launcher → 세션 공장 → 서비스 → 화면) (종료 훅 없음 — 변경 2026-11-27) | KNP-02 | `app.py`, `collection/__init__.py` |
| KLC-10 | U2 TestSupport | 견본 HTML 6개 · 견본 → `RawTables` 도우미 (`html.parser`), `FakeBrokerSession` · 가짜 Launcher, 코드 검사 테스트 (금지 함수 · 선택자 한 곳 · 계층) | KNP-07, KNP-11, KNP-13 | `tests/collection/`, `tests/fakes/` |

## 2. 연결

```mermaid
flowchart TD
    W["KLC-08 CollectionWeb<br/>/collect · /collect/{job}/logged-in"]
    S["KLC-06 CollectionService (C6)"]
    LS["KLC-07 LoginSignals"]
    J["U1 LC-07 JobRunner (COLLECT, 420초)"]
    P1["P1 BrokerageCollectorPort"]
    BS["KLC-02 PlaywrightBrokerSession"]
    BL["KLC-01 BrowserLauncher"]
    SA["KLC-03 SafeActions"]
    SE["KLC-04 Selectors"]
    D["KLC-05 도메인 (해석 · 변환 · 검증)"]
    SI["U1 스냅샷 입력 서비스 (검증 + 저장)"]
    ST["U1 LC-01 Settings"]
    LG["U1 LC-08 Logging"]
    E(["Edge (별도 프로세스, 127.0.0.1:9334)"])

    W --> S
    W --> LS
    S --> J
    S --> LS
    S -->|"open_login · read_dc_balance"| P1
    P1 -.구현.-> BS
    BS --> BL
    BS --> SA
    BS --> SE
    SA --> SE
    BL --> E
    BS -->|"CDP"| E
    S --> D
    S --> SI
    S --> LG
    BL --> ST
```

- 글로 풀면: 화면이 서비스에 수집 시작 · 로그인 완료를 알림. 서비스는 U1 JobRunner 에 작업을 올리고, 작업 안에서 P1 (브라우저 세션) 으로 화면 글자를 받아 도메인 순수 함수로 해석 · 변환 · 검증한 뒤 U1 스냅샷 입력 서비스로 저장. Playwright 를 아는 것은 KLC-01 ~ 03 뿐이고, 삼성증권 주소 · 선택자를 아는 것은 KLC-04 뿐

## 3. P1 포트 서명 (고칠 내용 — 코드는 Code Generation)

`core/ports/external.py` 의 지금 서명은 FD 결정 전 것이라 다음으로 고침.

| 지금 | 고침 | 이유 |
| --- | --- | --- |
| `BrokerageCollectorPort.open_login() -> BrokerSession` | 그대로. 실패: `BrowserUnavailableError(reason)` (`NO_BROWSER` · `BROWSER_START_FAILED`) | KNP-01 |
| `BrokerSession.wait_logged_in(timeout_s) -> bool` | **`is_logged_in() -> bool`** (로그인 표시 확인만) + **`wait_closed() -> None`** (창 · 연결이 닫히면 끝남) | 로그인 완료는 사용자가 앱 버튼으로 알림 (FD Q2 B), 기다림은 서비스 (KNP-05) |
| `read_dc_balance() -> Any` | `read_dc_balance() -> RawTables` (실패: `ReadFailureError(field, selector, found_headers)`, 계좌 0개 · 2개 이상은 `RawTables.account_labels` 로 서비스가 판단) | KNP-10, KNP-12 |
| `read_dc_tradable() -> list[str]` | **없앰** | 매수 가능 목록은 읽지 않음 (FD Q8 A, BR-SAVE-05) |
| `close()` | `close()` = Playwright 연결만 끊음 (창은 그대로) | KNP-02 |

- `RawTables` 는 포트가 주고받는 값이라 `core/ports/external.py` 에 둠 (도메인 · 어댑터 둘 다 import 가능)
- 계좌 고르기: 세션이 계좌유형 목록을 읽어 "퇴직연금(DC)" 가 정확히 1개일 때만 고르고 조회. 0개 · 2개 이상이면 고르지 않고 목록만 돌려줌 → 서비스가 `NO_DC_ACCOUNT` · `MULTIPLE_DC_ACCOUNTS`

## 4. 실패 원인 ↔ 생기는 곳

| 원인 | 생기는 곳 | 작업 상태 |
| --- | --- | --- |
| `NO_BROWSER` · `BROWSER_START_FAILED` | KLC-01 | FAILED |
| `LOGIN_TIMEOUT` · `BROWSER_CLOSED` | KLC-06 (KNP-05) | FAILED (문구 "로그인이 완료되지 않아 수집을 취소했습니다") |
| `NOT_LOGGED_IN` | KLC-06 — 실패가 아니라 진행 문구, 다시 기다림 | RUNNING |
| `NO_DC_ACCOUNT` · `MULTIPLE_DC_ACCOUNTS` | KLC-06 | FAILED |
| `READ_FAILED` | KLC-02 · 03 (화면), KLC-05 (해석) | FAILED |
| `UNKNOWN_PRODUCT` · `TOTAL_MISMATCH` | KLC-05 | FAILED |
| `INVALID` | U1 입력 검증 | FAILED |
| `TIMEOUT` · `CANCELLED` | U1 LC-07 | FAILED · CANCELLED |

- FD 의 실패 원인 9종에 브라우저 실행 실패 2종 (`NO_BROWSER` · `BROWSER_START_FAILED`) 을 더함 (KNFR-USA-03)

## 5. U1 · 문서에 더하는 것

| 대상 | 변경 |
| --- | --- |
| U1 `core/adapters/settings` | `PM_BROWSER_DEBUG_PORT` (기본 9334) · `PM_BROWSER_PATH` 추가 (`PM_LOGIN_TIMEOUT_S` · `PM_COLLECT_TIMEOUT_S` 는 있음) |
| U1 `core/ports/external.py` | 3절 서명 |
| U1 현황 · 직접 입력 화면 | `collect_enabled` 켜기, 성공 알림 자리 |
| U1 작업 상태 조각 | COLLECT 작업은 U2 템플릿 |
| `app.py` | U2 조립 |
| `pyproject.toml` | `playwright` 추가 (브라우저 내려받기 없음) |
| README | 수집 사용법, 디버깅 포트 안내 · "사용이 끝나면 창을 닫으세요", 포트 · 경로 설정 |
| 테스트 계층 검사 | U2 도메인 = Playwright · 웹 · DB · selectors import 없음. Playwright import 는 `collection/adapters/samsung.py` 한 곳 (safe_actions 는 넘겨받은 객체만, browser 는 표준 라이브러리만 — Code Generation 에서 확인) |
