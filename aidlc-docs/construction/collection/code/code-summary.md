# 코드 요약 — U2 collection

- 계획: [collection-code-generation-plan.md](../../plans/collection-code-generation-plan.md) (9 Step — Step 9 는 사용자 수동 확인)
- 결과 (2026-11-27): `ruff check` · `ruff format --check` 통과, `pytest` 전체 **568개 통과** (U2 115개 + 구조 검사 7개 추가), 커버리지 전체 95% · U2 도메인 97 ~ 100% · 서비스 99%
- 실제 Edge 검사 (`pytest -m browser`, 2개 통과): 삼성증권에 접속하지 않고, 그 주소로 가는 요청을 가로채 견본 화면을 돌려줌 → 이동 · 계좌 고르기 · "조회" · 탭 확인 · 표 읽기 · 해석 · 변환까지 실제 브라우저로 확인
- 앱 실행 확인 (임시 data 폴더 · 임시 포트): "잔고 수집" → Edge 가 앱 전용 프로필로 삼성증권 첫 화면을 엶, 디버깅 포트는 `127.0.0.1` 에만 열림, 로그인 대기 화면 (남은 시간 · 버튼 2개), 로그인하지 않고 "로그인 완료" → "로그인이 확인되지 않았습니다" 안내 후 계속 대기, 취소 → "수집을 취소했습니다" + 직접 입력 · CSV
- **Step 9 실제 수집 확인 완료 (2026-11-27)** — 아래 5절. 확인 중 4건을 고침 (프로필 경로 · 계좌 선택 칸 선택자 · "조회" 누르기 · 탭 고르기, 2절) + 변경 요청 1건 (앱 종료 때 창을 닫지 않음)

## 1. 파일

| 구분 | 파일 | 내용 |
| --- | --- | --- |
| 도메인 | `collection/domain/models.py` | `RawProduct` · `RawBalance` · `ProductType` · `ColumnNames` · `CollectedSnapshot`, `CollectFailure` (원인 → 문구) |
| | `collection/domain/parser.py` | `parse_balance` — 머리 글자로 열 찾기, 2줄 = 상품 1개, 상품명 (코드) 나누기, 숫자 · 비율 읽기, 요약 · 현금잔고 표 |
| | `collection/domain/convert.py` | `classify` (코드 모양), `to_holding` (ETF 단가 계산 · 채권 · 예금 그대로), `check_totals`, `to_snapshot` |
| | `collection/domain/text_rules.py` | 금지 글자 판정, `account_type_of` (계좌유형만), `mask_headers` (로그용 열 이름) |
| 서비스 | `collection/services/collection.py` | `CollectionService` — `start_collection` · `confirm_login` · `result_of`, 작업 본문 (열기 → 로그인 대기 → 읽기 → 해석 · 변환 → 저장), 실패 · 성공 로그 |
| | `collection/services/login_signal.py` | `LoginSignals` (작업 ID → 신호) |
| 어댑터 | `collection/adapters/selectors.py` | 삼성증권 주소 · 선택자 · 표 머리 글자 · 금지 글자 · 누르기 허용 목록 (**한 곳**) |
| | `collection/adapters/browser.py` | `find_browser` · `build_launch_args` · `BrowserLauncher` (포트 확인 → 붙기 또는 실행. 닫지 않음) |
| | `collection/adapters/safe_actions.py` | `safe_click` · `safe_select` · `safe_goto` · 확인 창 닫기 · frame 호스트 검사 |
| | `collection/adapters/samsung.py` | `PlaywrightCollector` (앱 탭 고르기) · `PlaywrightBrokerSession` (로그인 표시, 계좌잔고 읽기, 창 닫힘 알림) |
| 화면 | `collection/web/routes.py` | `POST /collect` · `POST /collect/{job}/logged-in`, `collect_view`, `install_collection` |
| | `collection/web/templates/collect_status.html` | 로그인 대기 · 진행 · 성공 · 실패 조각 (data-testid 9개) |
| U1 수정 | `core/ports/external.py` | P1 서명 (`is_logged_in` · `wait_closed` · `read_dc_balance(progress)` · `close`), `RawTable` · `RawTables`, `BrowserUnavailableError`, `ReadFailureError(found_headers)`. `read_dc_tradable` 없앰 |
| | `core/services/snapshot_input.py` | `save_collected` — U1 입력 검증 뒤 AUTO 스냅샷 1건 |
| | `core/adapters/settings.py` · `.env.example` | `PM_BROWSER_DEBUG_PORT` (9334) · `PM_BROWSER_PATH`, `browser_profile_dir` |
| | `core/domain/models.py` | `BROWSER_JOB_KINDS = {COLLECT}` (종목 목록 갱신과 동시에 실행 가능, BR-CFAIL-04) |
| | `core/web/routes.py`, `templates/holdings.html` · `manual.html` · `job_status.html` | 수집 버튼 (POST), 성공 알림 (`/?collected=`), COLLECT 작업은 U2 조각 |
| | `app.py` | U2 조립, `create_app(collector=)` (테스트용 가짜 P1) |
| | `pyproject.toml` | `playwright` 추가 (브라우저 내려받기 없음), `browser` 표시, 견본 만드는 파일의 줄 길이 예외 |
| 테스트 | `tests/collection/helpers.py` · `fixtures/*.html` (6) | 견본 만들기 (`python -m tests.collection.helpers`), 견본 → `RawTables` (`html.parser`) |
| | `tests/collection/domain/` (51) · `services/` (21) · `adapters/test_adapters.py` (29) · `web/` (10) | |
| | `tests/collection/adapters/test_browser_fixture.py` (2, `-m browser`) | 실제 Edge 로 견본 읽기 |
| | `tests/fakes/broker.py` | `FakeBrokerSession` · `FakeCollector` |
| | `tests/core/test_architecture.py` (+7) | U2 계층, Playwright import 위치, 금지 함수, 선택자 한 곳, 프로필 위치 |
| 문서 | `README.md` | 잔고 수집 사용법 · 디버깅 포트 안내 · 화면이 바뀌었을 때 |

## 2. 설계와 다르게 한 것 · 구현하며 정한 것

| 항목 | 내용 |
| --- | --- |
| 화면 순서 | FD BR-NAV-01 은 "퇴직연금 탭 → 계좌 선택 → 조회" 였으나, 실제 화면은 계좌를 조회해야 퇴직연금 탭 내용이 나오므로 **계좌 선택 → 조회 → 퇴직연금 탭 (이미 켜져 있으면 누르지 않음)** 순서 |
| 계좌 선택 칸 | 화면은 실제 선택 칸 (`select`) 을 숨기고 꾸민 목록을 보여 줌 → 숨은 선택 칸의 항목을 고르고 변경 이벤트를 보냄 (`force`). DC 계좌가 이미 골라져 있으면 고르지 않음 |
| 로그인 표시 | 삼성증권 frame 안의 "로그아웃" 링크가 있는지만 봄 (누르기 허용 목록에 없음 — 누를 수 없음) |
| 계좌잔고 주소 | 메뉴 주소 (`?MENU_CODE=…`) 로 이동. 화면 탐색 때는 메뉴를 눌러 들어갔으므로 주소로 바로 열리는지는 Step 9 에서 확인 |
| Playwright import | 설계는 어댑터 3곳이었으나 실제로는 `samsung.py` 한 곳 (`safe_actions.py` 는 넘겨받은 객체만, `browser.py` 는 표준 라이브러리만) |
| 수량 0 인 상품 | 조용히 빼지 않고 `READ_FAILED` (수량) — 빼면 합계 확인이 달라질 수 있음 |
| 현금잔고 표 | 줄은 있는데 원화 줄을 못 찾으면 0 으로 두지 않고 `READ_FAILED` (현금잔고) |
| 보유 0개 + 현금 0원 | U1 입력 검증 (빈 스냅샷, BR-IN-09) 에 걸려 `INVALID` |
| 앱 종료 때 창 닫기 (변경 2026-11-27) | 처음에는 앱 종료 훅에서 앱이 띄운 Edge 를 닫았으나, 사용자 요청으로 **닫지 않게** 바꿈. 닫기 함수 · 종료 훅 · "내가 띄움" 기억을 지움. 창은 사용자가 직접 닫고, 다음 실행 때 떠 있으면 다시 씀 (Q1 A). 그에 따라 Playwright import 는 `samsung.py` 한 곳 |
| 프로필 경로 (Step 9 중 고침) | 첫 수동 확인에서 "수집용 브라우저를 열지 못했습니다" 발생. 원인: `--user-data-dir` 에 상대 경로 (`datarowser-profile`) 를 넘기면 Edge 가 전용 프로필로 뜨지 않고 이미 떠 있는 기본 Edge 에 탭만 열어 디버깅 포트가 열리지 않음 (20초 뒤 실패). 절대 경로로 넘기도록 고침 + 테스트. 앱 실행 확인 때는 임시 폴더를 절대 경로로 줘서 드러나지 않았음 |
| 계좌 선택 칸 선택자 (Step 9 중 고침) | 로그인 · 계좌잔고 이동까지 된 뒤 "계좌 선택 항목을 읽지 못했습니다". 원인: 화면에 `id="AcctNo"` 가 3개 (숨은 입력 칸 2개 + 선택 칸) 라 첫 번째 (입력 칸) 를 집음. `selectors.py` 의 선택자를 `select#AcctNo` 로 고치고, 견본에도 같은 id 의 숨은 입력 칸 2개를 넣어 다시 생기지 않게 함 |
| "조회" 누르기 (Step 9 중 고침) | "조회 버튼 항목을 읽지 못했습니다" 2회. 화면은 열리면서 골라져 있는 계좌를 스스로 조회하는데 (약 5 ~ 6초 뒤 표가 채워짐), 불러오는 중 (약 1초 시점) 에 "조회" 를 눌러 실패. 고침: **DC 계좌가 이미 골라져 있으면 "조회" 를 누르지 않고** 표의 줄 수가 더 변하지 않을 때까지 기다림. 다른 계좌가 골라져 있을 때만 불러오기가 끝나기를 기다린 뒤 계좌 고르기 → "조회". FD BR-NAV-01 의 "조회" 누르기는 이 경우에만 해당. 정확한 실패 원인 (덮임 · 시간 초과 등) 은 재현하지 못해, 실패 로그에 단서 낱말 (`단서 COVERED` · `TIMEOUT` · `DETACHED` 등, 화면 글자 없음) 을 남기게 함 |
| 탭 고르기 (Step 9 중 고침) | 앱을 다시 시작한 뒤 수집하면, 로그인된 수집용 창이 있는데도 탭 (창) 을 새로 열었음. 원인: 앱이 연 탭을 메모리에만 기억해 재시작 뒤에는 모름 → 새 탭. 고침: 기억해 둔 탭이 없으면 **이미 열려 있는 삼성증권 탭을 그대로 씀** (수집용 브라우저는 앱 전용 프로필). 삼성증권 탭이 하나도 없을 때만 새 탭. NFR Design KNP-03 의 "사용자가 따로 연 탭은 건드리지 않음" 은 "삼성증권이 아닌 탭은 건드리지 않음" 으로 바뀜 |
| 실제 Edge 검사 | 계획에 없던 `browser` 표시 테스트 2개 추가 (기본 `pytest` 에서는 빠짐) |

## 3. AC ↔ 테스트

| AC | 테스트 |
| --- | --- |
| US-01-AC1 (브라우저 열림 · 로그인 안내) | `test_start_shows_login_wait_with_buttons_and_remaining_time`, `test_collect_button_on_holdings_and_manual_pages`, `test_spawn_when_not_running`, 앱 실행 확인 |
| US-01-AC2 (로그인 정보 미입력 · 미저장) | `test_u2_never_types_or_reads_cookies_and_changes_screen_only_in_safe_actions`, `test_browser_profile_is_outside_git_and_backup` |
| US-01-AC3 (잔고 화면 읽기) | `test_normal_page_parses_seven_products`, `test_dc_account_count`, `test_reads_fixture_like_the_html_parser_helper` (browser) — 실제 화면은 Step 9 |
| US-01-AC4 (스냅샷 1건 저장 · 현황 표시) | `test_success_saves_one_auto_snapshot`, `test_convert_follows_u1_rules`, `test_login_done_then_success_redirect_and_notice` |
| US-01-AC5 (60초, 50개) | `test_fifty_products_under_one_second`, 단계 시간 제한 합 60초 (KNP-04) — 실제 시간은 Step 9 |
| US-01-AC6 (조회 전용) | `test_safe_click_blocks_forbidden_text_even_if_selector_is_allowed`, `test_safe_click_blocks_items_outside_allow_list`, `test_safe_goto_stays_on_allowed_host`, `test_dialogs_are_dismissed_and_foreign_frames_skipped`, `test_clickable_list_is_only_search_and_tab_without_forbidden_words` |
| US-02-AC1 (항목 이름이 든 실패 문구) | `test_renamed_column_names_the_field_and_found_headers`, `test_screen_changes_fail_without_saving`, `test_failure_shows_reason_and_manual_csv_links` |
| US-02-AC2 (실패 시 저장 안 함) | `test_screen_changes_fail_without_saving`, `test_total_mismatch_and_invalid`, `test_login_timeout`, `test_cancel_and_overall_timeout` 등 실패 원인 전부 |
| US-02-AC3 (직접 입력 · CSV 버튼) | `test_failure_shows_reason_and_manual_csv_links` |
| US-02-AC4 (로그인 시간 초과 · 취소) | `test_login_timeout`, `test_window_closed_while_waiting_login`, `test_cancel_and_login_timeout_messages` |
| US-03-AC1 (선택자 한 곳) | `test_samsung_addresses_and_selectors_live_in_one_file`, `test_selector_items_are_filled_and_unique` |
| US-03-AC2 (열 순서 · 설정 검사) | `test_column_order_does_not_matter`, `test_urls_stay_on_allowed_host`, `test_fixtures_are_current_and_have_no_personal_data` |
| US-03-AC3 (실패 로그) | `test_adapter_read_failure_is_logged_with_field_selector_and_headers`, `test_parse_failure_log_has_found_headers_but_no_values`, `test_unknown_product_log_has_no_name_or_full_code`, `test_account_number_never_leaves_adapter_shape` |

## 4. 화면이 바뀌어 수집이 실패할 때

1. `data/logs/` 의 `수집 실패: 원인 READ_FAILED 항목 "…" 선택자 "…" 찾은 열 […]` 줄을 봄
2. `collection/adapters/selectors.py` 에서 그 항목의 선택자 또는 열 이름을 고침 (다른 파일은 고치지 않음)
3. `uv run pytest tests/collection` → 앱 다시 시작 → "잔고 수집"
4. 표 구조 자체가 바뀌었으면 `tests/collection/helpers.py` 의 `build_page` 를 새 구조에 맞추고 `python -m tests.collection.helpers` 로 견본을 다시 만듦

## 5. Step 9 실제 수집 수동 확인 (사용자)

| 확인 | 결과 |
| --- | --- |
| "잔고 수집" → Edge 열림 → 직접 로그인 → "로그인 완료" | 확인 (2026-11-27). 앱 재시작 뒤에는 열려 있는 로그인된 탭을 그대로 씀 |
| 계좌잔고 화면으로 이동 (메뉴 주소) | 확인 — 메뉴 주소로 바로 열림 (content frame) |
| 퇴직연금(DC) 계좌 조회 · 퇴직연금 탭 표 읽기 | 확인 — 상품 7 (ETF 3 · 채권 1 · 예금 2 · 현금성 1), 합계 확인 통과. DC 계좌가 이미 골라져 있는 경로. 다른 계좌가 골라져 있어 계좌 고르기 → "조회" 를 누르는 경로는 견본 화면으로만 확인 |
| 현황에 잔고 표시 · 합계 일치 | 확인 — 스냅샷 1건 (출처 AUTO, 종목 6개) 저장, 현황에 표시 (사용자 확인). 읽은 값의 합 = 화면 총 평가금액은 프로그램이 저장 전에 확인 |
| 로그인 완료 뒤 60초 이내 | 확인 — 작업 전체 (로그인 완료를 누르기까지의 대기 포함) 46.6초, 읽기 흐름만은 약 4초 |

- 처음 수집할 때는 앱 전용 프로필이라 삼성증권 보안 프로그램 확인 창이 뜰 수 있음. 실패하면 화면 문구와 로그 줄을 알려 주면 `selectors.py` 를 맞춤
- 금액은 이 문서에 적지 않음
