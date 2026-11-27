# Traceability Check 결과 — ② Construction (Construction → Operations)

- **점검 시각**: 2026-11-27T11:19:28Z
- **회차**: 2 (1회차 2026-11-27T10:52:22Z 통과 · 일관성 경고 2건 · 보완 제안 3건 → 사용자 보완 요청으로 보완한 뒤 재점검)
- **대상 결정**: 인자 `construction`
- **점검 시점 참고**: Build and Test 승인 뒤 (workflow 완료 표시 뒤) 실행. Operations 7개 stage 는 실행 계획에서 모두 SKIP
- **입력 파일**:
  - aidlc-docs/inception/requirements/requirements.md (FR 38 · NFR 13, 변경 이력 ⑦ CR-1 포함)
  - aidlc-docs/inception/user-stories/stories.md (US 17 · AC 78 — CR-1 로 US-09-AC4 ~ AC6 추가)
  - aidlc-docs/inception/application-design/unit-of-work-story-map.md, unit-of-work.md
  - aidlc-docs/construction/plans/*-code-generation-plan.md (core · recommendation · rebalance · collection · cr1)
  - aidlc-docs/construction/{core, recommendation, rebalance, collection}/ (functional-design, nfr-requirements, nfr-design, code 요약)
  - 소스 `src/pension_manager/` (py 80개), 테스트 `tests/` (테스트 함수 432개)
  - 실행 결과: aidlc-docs/construction/build-and-test/build-and-test-summary.md + 보완 뒤 `uv run pytest --junitxml` 을 다시 실행 (603 통과 · 실패 0 · 제외 7, 결과 파일은 세션 임시 폴더라 남기지 않음)

## 1. 요약

| 항목 | 값 |
| --- | --- |
| 판정 | 통과 |
| 정방향 대상 수 | 129 (FR 38 · NFR 13 · AC 78) |
| OK | 129 |
| GAP | 0 |
| Deferred | 0 |
| N/A | 0 (정방향). 역방향에서 기술 보조 항목만 N/A |
| ORPHAN (역방향) | 0 |
| 커버리지 | ② AC → 테스트 78/78, 테스트 → 실행 통과 78/78 (AC 에 연결된 테스트 함수가 모두 PASS), NFR → 단위 NFR · 근거 13/13 |

- 대조 방법: AC ID 를 stories.md 에서 뽑고 (78), 테스트 함수의 이름 · docstring 과 code 요약 문서의 "AC ↔ 테스트" 표에서 같은 ID 를 찾은 뒤 (스크립트), 그 함수들의 실행 결과를 junit 결과와 대조. `live` · `browser` 표시 테스트는 근거에서 뺐음 (기본 실행에서 돌지 않으므로)
- AC 하나에 연결된 테스트 함수 수: 1개 17 · 2개 25 · 3개 15 · 4개 이상 21
- 1회차 대비 변화 (보완): unit-of-work-story-map.md 에 CR-1 반영 (US-09 제목, AC 수 U3 30 · 합계 78), 테스트 16개의 docstring 에 설계 ID 표기 (ID 없던 13개 + NFR-8 근거 3개), collection 구현 계획에 "실행 뒤 바뀐 것" 메모 추가. 정방향 판정은 그대로 (OK 129)
- 일관성 경고 0건, 보완 제안 0건

## 2. 정방향 추적 (요구 → 하위 산출물)

### ② Construction (6고리)

#### FR (38) — 스토리까지 (그 아래 고리는 AC 표)

| ID | 내용 요약 | User Story | 상태 | 대상 · 사유 |
| --- | --- | --- | --- | --- |
| FR-1.1 | 사용자가 수집을 시작하면 프로그램이 브라우저를 열어 삼성증권 PC 웹 로… | US-01 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-1.2 | 로그인 (공동인증서 · 간편인증 등) 은 사용자가 직접 한다. 프로그램은… | US-01 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-1.3 | 로그인이 끝나면 프로그램이 퇴직연금 (DC) 잔고 · 보유 종목 화면으로… | US-01 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-1.4 | 읽은 값을 잔고 스냅샷으로 수집 시각과 함께 저장한다… | US-01 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-1.5 | 화면 구조가 바뀌어 값을 읽지 못하면 수집을 중단하고, 어느 항목을 읽지… | US-02, US-03 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-1.6 | 수집은 조회 전용이다. 주문 · 이체 등 계좌를 바꾸는 화면에는 들어가지… | US-01 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-2.1 | 화면에서 보유 종목 (종목명, 종목코드, 종류 (ETF · 주식 · 채권… | US-04 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-2.2 | 정해진 형식의 CSV 파일을 업로드해 잔고 스냅샷을 만들 수 있다. 형식… | US-05 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-2.3 | 입력 · 업로드 값에 빈칸, 음수 수량, 숫자가 아닌 값이 있으면 해당 … | US-04, US-05 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-3.1 | 가장 최근 잔고 스냅샷의 종목별 보유 수량 · 평균 매입가 · 현재가 ·… | US-06 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-3.2 | 자산군별 (기본: 국내주식 ETF, 해외주식 ETF, 채권 ETF, 원자… | US-07, US-08 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-3.3 | 종목마다 위험 · 안전 구분을 가진다. 기본값은 자산군의 기본값을 따른다… | US-07 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-3.4 | 총 적립금 (평가금액 합계 + 현금) 대비 위험자산 비중을 보여 주고, … | US-08 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-3.5 | 표시 기준 시각 (스냅샷 수집 · 입력 시각) 을 함께 보여 준다… | US-06 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-3.6 | 금액은 원 (KRW), 비중 · 수익률은 % (소수점 둘째 자리) 로, … | US-06 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.1 | 포트폴리오 수립은 사용자가 요청할 때만 1회 실행한다 (자동 · 주기 실… | US-10 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.2 | 사용자는 추천 조건을 입력한다: **목표 위험자산 비중 (0 ~ 70%)… | US-10 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.3 | 프로그램은 추천 조건과 DC 규칙 (위험자산 70% 이하, 레버리지 · … | US-10 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.4 | 프로그램은 매수 가능 종목 목록과 함께 **공공데이터포털 시세 정보** … | US-10 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.5 | LLM 에는 **보유 종목 · 수량 · 금액 · 계좌번호 · 이름을 보내… | US-10 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.6 | 추천 결과는 구조화된 형식으로 받는다: 종목별 [종목명, 종목코드, 목표… | US-11 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.7 | 추천 종목마다 매수 가능 여부를 검증한다: ① KRX 상장 ETF · 국… | US-12 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.8 | 추천 결과를 검사한다: 비중 합계 = 100% (현금 포함), 위험자산 … | US-12 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.9 | 추천안을 화면에 보여 준다: 종목별 목표 비중 · 이유, 전략 요약, 근… | US-11 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.10 | 사용자는 추천안의 종목별 비중을 고치거나, 종목을 빼거나, 매수 가능 종… | US-13 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.11 | 확정 전에 검사한다: 비중 합계 = 100% (현금 비중 포함), 위험자… | US-13 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.12 | 확정한 목표 포트폴리오를 (추천 이유 · 전략 요약 · 출처 · 확정 시… | US-13 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-4.13 | LLM 을 쓸 수 없으면 (인터넷 끊김, API 오류, API 키 없음)… | US-09, US-14 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.1 | 가장 최근 잔고 스냅샷과 확정한 목표 포트폴리오로, 종목별 목표 금액 (… | US-15 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.2 | 가격은 잔고 스냅샷의 현재가 (기준가) 를 쓴다. 스냅샷에 없는 목표 종… | US-15 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.3 | ETF · 국채 수량은 거래 단위 (ETF 1주, 국채 액면 1,000원… | US-15 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.4 | 매수 총액은 현재 현금 + 계획한 매도 대금을 넘지 않는다… | US-16 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.5 | 계획 실행 후 예상 위험자산 비중 (계좌 전체 기준, 정기예금 포함) 이… | US-16 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.6 | 실행 순서를 안내한다: ① 매도 → ② 매도 대금 결제 (T+2 영업일)… | US-17 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.7 | 매매 수수료 · 세금 · 보수는 계산에 넣지 않으며, 계획 화면에 "수수… | US-17 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.8 | 계획 결과: 종목별 [구분 (매도 · 매수 · 유지), 수량, 예상 금액… | US-15 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.9 | 프로그램은 주문을 넣지 않는다. 사용자가 계획을 보고 삼성증권에서 직접 … | US-15 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |
| FR-5.10 | 정기예금 (종류 = 예금) 은 매매 계획에서 "매매 불가 · 유지" 로 … | US-15 | OK | stories.md FR ↔ 스토리 추적표 → 아래 AC 표 |

#### AC (78)

| ID | User Story | Unit | 구현 계획 Step | 소스 · 테스트 | 실행 결과 | 상태 | 대상 · 사유 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| US-01-AC1 | US-01 | `U2 collection` | collection Step 1, 2, 4, 5, 6 | `test_spawn_when_not_running`, `test_collect_button_on_holdings_and_manual_pages` 외 1개 (collection/adapters/test_adapters.py, collection/web/test_collect_pages.py) | PASS (3개 함수, 2026-11-27 실행) + 앱 실행 확인 | OK | 새 브라우저 창에 삼성증권 PC 웹 로그인 화면이 열리고, 앱 화면에 "브라우저… |
| US-01-AC2 | US-01 | `U2 collection` | collection Step 1, 2, 4, 5, 6 | `test_browser_profile_is_outside_git_and_backup`, `test_u2_never_types_or_reads_cookies_and_changes_screen_only_in_safe_actions` (core/test_architecture.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 프로그램은 아이디 · 비밀번호 · 인증서 입력 칸에 값을 넣지 않고, 로그인 정… |
| US-01-AC3 | US-01 | `U2 collection` | collection Step 1, 2, 4, 5, 6 | `test_normal_page_parses_seven_products`, `test_dc_account_count` (collection/domain/test_parser_convert.py, collection/services/test_collection_service.py) | PASS (2개 함수, 2026-11-27 실행) + 실제 화면 수동 확인 (collection code-summary 5절) | OK | 퇴직연금 (DC) 잔고 화면에서 종목마다 종목명 · 종목코드 · 보유 수량 · … |
| US-01-AC4 | US-01 | `U2 collection` | collection Step 1, 2, 4, 5, 6 | `test_convert_follows_u1_rules`, `test_success_saves_one_auto_snapshot` 외 1개 (collection/domain/test_parser_convert.py, collection/services/test_collection_service.py 등) | PASS (3개 함수, 2026-11-27 실행) + 실제 수집 스냅샷 1건 (수동 확인) | OK | 종목 3행 + 예수금 500,000원이 수집 시각과 함께 잔고 스냅샷 1건으로 … |
| US-01-AC5 | US-01 | `U2 collection` | collection Step 1, 2, 4, 5, 6 | `test_fifty_products_under_one_second` (collection/domain/test_parser_convert.py) | PASS (1개 함수, 2026-11-27 실행) + 실제 수집 46.6초 (수동 확인) | OK | 수집 · 저장이 60초 안에 끝난다… |
| US-01-AC6 | US-01 | `U2 collection` | collection Step 1, 2, 4, 5, 6 | `test_clickable_list_is_only_search_and_tab_without_forbidden_words`, `test_dialogs_are_dismissed_and_foreign_frames_skipped` 외 4개 (collection/adapters/test_adapters.py, core/test_architecture.py) | PASS (6개 함수, 2026-11-27 실행) | OK | 주문 · 이체 등 계좌를 바꾸는 화면에는 들어가지 않는다 (조회 화면만 방문)… |
| US-02-AC1 | US-02 | `U2 collection` | collection Step 1, 2, 4, 6 | `test_renamed_column_names_the_field_and_found_headers`, `test_screen_changes_fail_without_saving` 외 1개 (collection/domain/test_parser_convert.py, collection/services/test_collection_service.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 수집이 중단되고 "매입원금 항목을 읽지 못했습니다" 처럼 읽지 못한 항목 이름이… |
| US-02-AC2 | US-02 | `U2 collection` | collection Step 1, 2, 4, 6 | `test_cancel_and_overall_timeout`, `test_login_timeout` 외 2개 (collection/services/test_collection_service.py) | PASS (4개 함수, 2026-11-27 실행) | OK | 일부만 읽힌 값은 저장되지 않고, 현황 화면은 어제 스냅샷을 그대로 보여 준다… |
| US-02-AC3 | US-02 | `U2 collection` | collection Step 1, 2, 4, 6 | `test_failure_shows_reason_and_manual_csv_links` (collection/web/test_collect_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | "직접 입력" (US-04) 과 "CSV 업로드" (US-05) 로 가는 버튼이… |
| US-02-AC4 | US-02 | `U2 collection` | collection Step 1, 2, 4, 6 | `test_login_timeout`, `test_window_closed_while_waiting_login` 외 1개 (collection/services/test_collection_service.py, collection/web/test_collect_pages.py) | PASS (3개 함수, 2026-11-27 실행) | OK | 수집이 취소되고 "로그인이 완료되지 않아 수집을 취소했습니다" 가 표시되며 아무… |
| US-03-AC1 | US-03 | `U2 collection` | collection Step 2, 4, 5 | `test_selector_items_are_filled_and_unique`, `test_samsung_addresses_and_selectors_live_in_one_file` (collection/adapters/test_adapters.py, core/test_architecture.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 모든 화면 선택자가 한 모듈 (또는 한 설정 파일) 에만 있다… |
| US-03-AC2 | US-03 | `U2 collection` | collection Step 2, 4, 5 | `test_urls_stay_on_allowed_host`, `test_column_order_does_not_matter` 외 1개 (collection/adapters/test_adapters.py, collection/domain/test_parser_convert.py) | PASS (3개 함수, 2026-11-27 실행) | OK | 다른 코드를 고치지 않고 다음 수집이 성공한다… |
| US-03-AC3 | US-03 | `U2 collection` | collection Step 2, 4, 5 | `test_account_number_never_leaves_adapter_shape`, `test_adapter_read_failure_is_logged_with_field_selector_and_headers` 외 2개 (collection/services/test_collection_service.py) | PASS (4개 함수, 2026-11-27 실행) | OK | 실패한 항목 이름 · 사용한 선택자 · 실패 시각이 로그에 남아 있고, 로그에 … |
| US-04-AC1 | US-04 | `U1 core` | core Step 14 (prefill · save_manual), 17 | `test_us04_ac1_prefill_empty_then_latest`, `test_us04_ac1_manual_prefill_and_history` (core/services/test_snapshot_input.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 입력 시각과 "직접 입력" 출처 표시가 붙은 새 잔고 스냅샷이 저장된다… |
| US-04-AC2 | US-04 | `U1 core` | core Step 2 (eval_amount) | `test_us04_ac2_eval_amount_is_quantity_times_price` (core/domain/test_models.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 평가금액 5,000,000원이 계산되어 저장된다 (평가금액 = 수량 × 현재가)… |
| US-04-AC3 | US-04 | `U1 core` | core Step 4, 14, 17 | `test_us04_ac3_negative_qty_and_missing_price`, `test_us04_ac3_violations_not_saved` 외 1개 (core/domain/test_validation.py, core/services/test_snapshot_input.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 두 행이 오류로 표시 ("수량은 0 이상", "현재가 필수") 되고 스냅샷은 저… |
| US-05-AC1 | US-05 | `U1 core` | core Step 14 (csv_template), 17 | `test_us05_ac1_template`, `test_us05_ac1_template_download` (core/services/test_snapshot_input.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 열 이름 (종목코드, 종목명, 종류, 수량, 평균매입가, 현재가, 평가금액) 과… |
| US-05-AC2 | US-05 | `U1 core` | core Step 14 (parse · save_csv), 17 | `test_us05_ac2_upload_preview_then_confirm`, `test_us05_ac2_upload_and_confirm` (core/services/test_snapshot_input.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 3행이 미리보기로 표시되고, 확인을 누르면 "CSV 업로드" 출처 표시가 붙은 … |
| US-05-AC3 | US-05 | `U1 core` | core Step 4, 14 (csv_parser), 17 | `test_us05_ac3_quantity_not_number`, `test_us05_ac3_bad_row_blocks_confirm` 외 1개 (core/domain/test_validation.py, core/services/test_snapshot_input.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 2번째 행이 "수량이 숫자가 아님" 으로 표시되고 스냅샷은 저장되지 않는다… |
| US-06-AC1 | US-06 | `U1 core` | core Step 20 | `test_us06_ac1_binds_loopback_only` (core/test_launcher.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 앱은 `127.0.0.1` 에서만 열리고, 같은 네트워크의 다른 기기에서는 접속… |
| US-06-AC2 | US-06 | `U1 core` | core Step 2, 5, 17 | `test_us06_ac2_holdings_view_numbers`, `test_us06_ac2_ac3_ac5_holdings_numbers` (core/domain/test_analyzer.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | ETF A 평가금액 5,000,000 · 평가손익 500,000 · 수익률 11… |
| US-06-AC3 | US-06 | `U1 core` | core Step 5 (formatting), 17 | `test_us06_ac2_ac3_ac5_holdings_numbers` (core/web/test_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 스냅샷 시각과 출처 (자동 수집 · 직접 입력 · CSV) 가 표 위에 표시된다… |
| US-06-AC4 | US-06 | `U1 core` | core Step 14 (current_view None), 17 | `test_us06_ac4_no_snapshot`, `test_us06_ac4_empty_state` (core/services/test_holdings_query.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | "아직 잔고가 없습니다" 와 함께 잔고 수집 · 직접 입력 · CSV 업로드 버… |
| US-06-AC5 | US-06 | `U1 core` | core Step 5, 17 | `test_formatting`, `test_us06_ac2_ac3_ac5_holdings_numbers` (core/domain/test_analyzer.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 금액은 원 단위 천 단위 구분 (예: 10,000,000원), 비율은 소수점 둘… |
| US-07-AC1 | US-07 | `U1 core` | core Step 3, 17 | `test_us07_ac1_defaults_by_kind`, `test_us07_ac1_and_ac2_classification_flow` 외 1개 (core/domain/test_classification.py, core/services/test_holdings_query.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 기본값으로 ETF A = 국내주식 ETF · 위험, 국채 B = 국채 · 안전,… |
| US-07-AC2 | US-07 | `U1 core` | core Step 3, 11, 14, 17 | `test_classification_repo`, `test_us08_ac4_risk_formula_and_us07_saved_safe` 외 2개 (core/adapters/test_repositories.py, core/domain/test_analyzer.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | 바뀐 구분이 저장되어 다음 스냅샷에서도 ETF C 에 그대로 적용된다… |
| US-07-AC3 | US-07 | `U1 core` | core Step 16 (도움말), 17 | `test_us07_classification_page_and_htmx_row` (core/web/test_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | "DC 계좌는 위험자산을 적립금의 70% 까지 보유할 수 있습니다. 채권형 등 … |
| US-08-AC1 | US-08 | `U1 core` | core Step 5, 17 | `test_us08_ac1_asset_class_weights`, `test_us08_ac1_ac2_ac4_risk_warning_and_class_weights` (core/domain/test_analyzer.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 자산군 비중 국내주식 ETF 50.00%, 해외주식 ETF 25.00%, 국채 … |
| US-08-AC2 | US-08 | `U1 core` | core Step 5, 17 | `test_us08_ac2_risk_exceeded`, `test_us08_ac1_ac2_ac4_risk_warning_and_class_weights` (core/domain/test_analyzer.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 위험자산 비중 75.00% 가 한도 70% 와 함께 표시되고 "위험자산 한도 초… |
| US-08-AC3 | US-08 | `U1 core` | core Step 5 | `test_us08_ac3_exactly_70_not_exceeded`, `test_us08_ac3_no_warning_at_70` (core/domain/test_analyzer.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 경고는 표시되지 않는다 (70% 초과일 때만 경고)… |
| US-08-AC4 | US-08 | `U1 core` | core Step 16 (도움말), 17 | `test_us08_ac4_risk_formula_and_us07_saved_safe`, `test_us08_ac1_ac2_ac4_risk_warning_and_class_weights` (core/domain/test_analyzer.py, core/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | "위험자산 비중 = 위험 종목 평가금액 합계 ÷ 총 적립금 (평가금액 합계 + … |
| US-09-AC1 | US-09 | `U3 recommendation` | recommendation Step 4 (문구), 8, 15, 16; CR-1 Step 4, 5 | `test_llm_status_and_check_connection_rnp_18`, `test_key_missing_provider_can_be_chosen_but_blocks_requests` 외 4개 (recommendation/services/test_recommendation_service.py, recommendation/test_llm_selection.py 등) | PASS (6개 함수, 2026-11-27 실행) | OK | 앱이 키를 읽고, 추천 화면에 "LLM 사용 가능" 이 표시된다… |
| US-09-AC2 | US-09 | `U3 recommendation` | recommendation Step 4 (문구), 8, 15, 16 | `test_settings_catalog_key_masked_with_encoded_form`, `test_no_forbidden_columns` 외 4개 (core/adapters/test_backup_settings_logging.py, core/adapters/test_repositories.py 등) | PASS (6개 함수, 2026-11-27 실행) | OK | 어디에도 키 값이 나타나지 않는다… |
| US-09-AC3 | US-09 | `U3 recommendation` | recommendation Step 4 (문구), 8, 15, 16; CR-1 Step 4, 5 | `test_br_req_05_no_key_or_empty_catalog`, `test_manual_cash_only_br_tp_06_07_us_14_ac3` 외 3개 (recommendation/services/test_recommendation_service.py, recommendation/services/test_target_catalog_service.py 등) | PASS (5개 함수, 2026-11-27 실행) | OK | 고른 제공자 이름으로 "Gemini API 키가 설정되지 않았습니다" (Clau… |
| US-09-AC4 | US-09 | `U3 recommendation` | recommendation Step 4 (문구), 8, 15, 16; CR-1 Step 1, 4, 5 | `test_model_catalog_matches_settings_defaults_and_price_table`, `test_settings_page_shows_providers_models_and_web_search` 외 2개 (recommendation/test_llm_selection.py) | PASS (4개 함수, 2026-11-27 실행) | OK | 제공자 (Gemini · Claude) 마다 API 키 설정 여부가, 모델마다 … |
| US-09-AC5 | US-09 | `U3 recommendation` | recommendation Step 4 (문구), 8, 15, 16; CR-1 Step 2, 3, 4, 5 | `test_custom_model_bad_values_and_key_missing_provider`, `test_running_recommendation_keeps_its_adapter_when_selection_changes` 외 5개 (recommendation/test_llm_selection.py) | PASS (7개 함수, 2026-11-27 실행) | OK | 앱을 다시 시작하지 않아도 추천 화면의 LLM 상태가 새 제공자 · 모델로 바뀌… |
| US-09-AC6 | US-09 | `U3 recommendation` | recommendation Step 4 (문구), 8, 15, 16; CR-1 Step 1, 3, 4, 5 | `test_custom_model_bad_values_and_key_missing_provider`, `test_invalid_selection_is_not_saved` 외 4개 (recommendation/test_llm_selection.py) | PASS (6개 함수, 2026-11-27 실행) | OK | 그 제공자 이름으로 키 없음 안내가 표시되고 추천 요청 버튼은 비활성이다 (AC… |
| US-10-AC1 | US-10 | `U3 recommendation` | recommendation Step 2, 4, 7, 8, 12, 16 | `test_br_req_parse_ok_defaults`, `test_first_attempt_passes_us_12_ac1` 외 1개 (recommendation/domain/test_draft.py, recommendation/services/test_recommendation_service.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | LLM 추천 요청이 1회 시작되고 진행 상태 ("추천 생성 중", Claude … |
| US-10-AC2 | US-10 | `U3 recommendation` | recommendation Step 2, 4, 7, 8, 12, 16 | `test_request_target_risk`, `test_br_req_01_target_range_us_10_ac2` 외 3개 (core/domain/test_validation.py, recommendation/domain/test_draft.py 등) | PASS (5개 함수, 2026-11-27 실행) | OK | "0 ~ 70% 사이로 입력하세요" 가 표시되고 요청할 수 없다… |
| US-10-AC3 | US-10 | `U3 recommendation` | recommendation Step 2, 4, 7, 8, 12, 16 | `test_sent_text_is_prompt_builder_output_rnp_11`, `test_br_priv_04_account_like` 외 3개 (recommendation/adapters/test_llm_contract.py, recommendation/domain/test_draft.py 등) | PASS (5개 함수, 2026-11-27 실행) | OK | LLM API (Gemini · Claude 어느 쪽이든) 로 보내는 요청에는 … |
| US-10-AC4 | US-10 | `U3 recommendation` | recommendation Step 2, 4, 7, 8, 12, 16 | `test_br_priv_05_external_notice_us_10_ac4`, `test_claude_notice_and_cost_range` 외 1개 (recommendation/domain/test_comparison_usage_messages.py, recommendation/web/test_pages.py) | PASS (3개 함수, 2026-11-27 실행) | OK | 제공자가 Gemini 면 "입력 내용은 외부 LLM (Google Gemini)… |
| US-10-AC5 | US-10 | `U3 recommendation` | recommendation Step 2, 4, 7, 8, 12, 16 | `test_claude_sources_only_from_search_results`, `test_claude_web_search_first_attempt_only` 외 5개 (recommendation/adapters/test_llm_contract.py, recommendation/domain/test_comparison_usage_messages.py 등) | PASS (7개 함수, 2026-11-27 실행) | OK | 요청에 매수 가능 종목의 시세 정보 (기준일 포함) 가 들어 있고, 결과에 "근… |
| US-10-AC6 | US-10 | `U3 recommendation` | recommendation Step 2, 4, 7, 8, 12, 16 | `test_running_job_reused_br_job_01`, `test_keys_never_in_pages_and_no_calls_at_start_us_09_ac2` (recommendation/services/test_recommendation_service.py, recommendation/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 추천은 자동 · 주기적으로 실행되지 않는다… |
| US-11-AC1 | US-11 | `U3 recommendation` | recommendation Step 2, 4, 8, 16 | `test_recommend_flow_and_result_page_us_10_ac1_us_11` (recommendation/web/test_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 종목마다 종목명 · 종목코드 · 목표 비중 · 위험/안전 구분 · 추천 이유가 … |
| US-11-AC2 | US-11 | `U3 recommendation` | recommendation Step 2, 4, 8, 16 | `test_compare_to_target`, `test_example1_comparison_us_11_ac2` 외 2개 (core/domain/test_analyzer.py, recommendation/domain/test_comparison_usage_messages.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | 종목마다 현재 비중 · 목표 비중 · 차이가 표시된다 (ETF A -10.00%… |
| US-11-AC3 | US-11 | `U3 recommendation` | recommendation Step 2, 4, 8, 16 | `test_br_msg_05_evidence_and_fallback`, `test_recommend_flow_and_result_page_us_10_ac1_us_11` (recommendation/domain/test_comparison_usage_messages.py, recommendation/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | "AI 추천은 참고용이며 투자 권유가 아닙니다" 문구가 표시된다… |
| US-12-AC1 | US-12 | `U3 recommendation` | recommendation Step 2, 3, 4, 8 | `test_example3_leverage_blocked_us_12_ac2`, `test_example3_second_attempt_passes_us_12_ac1` 외 2개 (recommendation/domain/test_draft.py, recommendation/services/test_recommendation_service.py) | PASS (4개 함수, 2026-11-27 실행) | OK | 통과하고 추천안이 바로 표시된다 (재요청 없음)… |
| US-12-AC2 | US-12 | `U3 recommendation` | recommendation Step 2, 3, 4, 8 | `test_br_cat_04_exclusion_message_us_12_ac2`, `test_example3_leverage_blocked_us_12_ac2` 외 2개 (recommendation/domain/test_catalog_risk.py, recommendation/domain/test_draft.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | 위반 내용 ("레버리지 ETF X 는 DC 매수 불가") 을 LLM 에 알려 재… |
| US-12-AC3 | US-12 | `U3 recommendation` | recommendation Step 2, 3, 4, 8 | `test_example4_small_sum_fixed_with_cash`, `test_example4_sum_95_violates_us_12_ac3` (recommendation/domain/test_draft.py) | PASS (2개 함수, 2026-11-27 실행) | OK | "비중 합계 95% ≠ 100%" 를 알려 재요청한다… |
| US-12-AC4 | US-12 | `U3 recommendation` | recommendation Step 2, 3, 4, 8 | `test_weights_severity_u3`, `test_br_rec_05_combined_message_us_12_ac4` 외 1개 (core/domain/test_validation.py, recommendation/domain/test_draft.py) | PASS (3개 함수, 2026-11-27 실행) | OK | "위험자산 75% 가 목표 60% · 한도 70% 초과" 를 알려 재요청한다… |
| US-12-AC5 | US-12 | `U3 recommendation` | recommendation Step 2, 3, 4, 8 | `test_br_rec_11_decide`, `test_three_violations_us_12_ac5` 외 1개 (recommendation/domain/test_draft.py, recommendation/services/test_recommendation_service.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 더 요청하지 않고 3차 추천안을 위반 항목 표시 (빨간 표시 + 위반 사유) 와… |
| US-12-AC6 | US-12 | `U3 recommendation` | recommendation Step 2, 3, 4, 8 | `test_tradable`, `test_tradable_reason_message_u3` 외 1개 (core/domain/test_validation.py, recommendation/domain/test_draft.py) | PASS (3개 함수, 2026-11-27 실행) | OK | "종목코드 999999 를 찾을 수 없음" 으로 위반 처리한다… |
| US-13-AC1 | US-13 | `U3 recommendation` | recommendation Step 3, 4, 8, 10, 16 | `test_draft_from_recommendation_br_tp_01_us_13_ac1`, `test_edit_recheck_confirm_us_13` (recommendation/services/test_target_catalog_service.py, recommendation/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 고친 내용이 표에 반영되고 합계 · 위험자산 비중이 즉시 다시 계산된다… |
| US-13-AC2 | US-13 | `U3 recommendation` | recommendation Step 3, 4, 8, 10, 16 | `test_weights_ok`, `test_target_confirm_with_classifications_and_history` 외 2개 (core/domain/test_validation.py, recommendation/adapters/test_repositories.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | 목표 포트폴리오가 추천 이유 · 전략 요약 · 출처 · 확정 시각과 함께 저장되… |
| US-13-AC3 | US-13 | `U3 recommendation` | recommendation Step 3, 4, 8, 10, 16 | `test_weights_sum_not_100`, `test_example6_sum_99_us_13_ac3` 외 2개 (core/domain/test_validation.py, recommendation/domain/test_draft.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | "비중 합계 99.00% ≠ 100%" 가 표시되고 확정되지 않는다… |
| US-13-AC4 | US-13 | `U3 recommendation` | recommendation Step 3, 4, 8, 10, 16 | `test_weights_risk_over_limit`, `test_example6_risk_71_us_13_ac4` 외 2개 (core/domain/test_validation.py, recommendation/domain/test_draft.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | "위험자산 71.00% > 70%" 가 표시되고 확정되지 않는다… |
| US-13-AC5 | US-13 | `U3 recommendation` | recommendation Step 3, 4, 8, 10, 16 | `test_br_cat_08_search_order_and_tradable_only`, `test_new_line_tradable_only_and_program_class_us_13_ac5` 외 1개 (recommendation/domain/test_catalog_risk.py, recommendation/services/test_target_catalog_service.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 매수 가능 종목만 검색 결과에 나오고, 목록에 없는 종목은 추가할 수 없다… |
| US-13-AC6 | US-13 | `U3 recommendation` | recommendation Step 3, 4, 8, 10, 16 | `test_target_confirm_with_classifications_and_history`, `test_history_and_current_br_tp_05_us_13_ac6` 외 1개 (recommendation/adapters/test_repositories.py, recommendation/services/test_target_catalog_service.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | 새 포트폴리오가 기준이 되고, 이전 포트폴리오는 확정 시각과 함께 남아 있다… |
| US-14-AC1 | US-14 | `U3 recommendation` | recommendation Step 4, 7, 8, 12, 16 | `test_br_fb_01_failure_texts`, `test_failure_keeps_confirmed_and_fallback_us_14_ac1` 외 2개 (recommendation/domain/test_comparison_usage_messages.py, recommendation/services/test_recommendation_service.py 등) | PASS (4개 함수, 2026-11-27 실행) | OK | "LLM 에 연결할 수 없습니다 (네트워크)" 처럼 원인이 표시되고, "2026… |
| US-14-AC2 | US-14 | `U3 recommendation` | recommendation Step 4, 7, 8, 12, 16 | `test_timeout`, `test_sdk_timeout_is_remaining_time_rnp_01` 외 2개 (core/services/test_jobs.py, recommendation/services/test_recommendation_service.py) | PASS (4개 함수, 2026-11-27 실행) | OK | 요청이 중단되고 "응답 시간 초과" 와 함께 AC1 처럼 이전 포트폴리오를 사용… |
| US-14-AC3 | US-14 | `U3 recommendation` | recommendation Step 4, 7, 8, 12, 16 | `test_manual_cash_only_br_tp_06_07_us_14_ac3`, `test_failure_fallback_manual_us_14_ac1_ac3` (recommendation/services/test_target_catalog_service.py, recommendation/web/test_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | "직접 입력" 으로 종목 (매수 가능 종목 검색) 과 목표 비중을 입력할 수 있… |
| US-15-AC1 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_example1_quantities_us_15_ac1`, `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` (rebalance/domain/test_examples.py, rebalance/web/test_plan_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | ETF A 매도 20주 (1,000,000), 국채 B 매도 액면 500,000… |
| US-15-AC2 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_example1_post_plan_us_15_ac2`, `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` (rebalance/domain/test_examples.py, rebalance/web/test_plan_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 계획 후 예상: ETF A 4,000,000 (40.00%), ETF C 1,9… |
| US-15-AC3 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_hold_when_equal_us_15_ac3` (rebalance/domain/test_examples.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 그 종목은 "유지" (수량 0) 로 표시된다… |
| US-15-AC4 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_target_zero_sells_all_us_15_ac4` (rebalance/domain/test_examples.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 종목 D 는 10주 전량 매도로 표시된다… |
| US-15-AC5 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_snapshot_price_only_us_15_ac5` (rebalance/domain/test_examples.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 스냅샷의 현재가 (기준가) 만 쓰고, 별도 시세 조회는 하지 않는다. 계획 화면… |
| US-15-AC6 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_deterministic_us_15_ac6`, `test_invariants_random_portfolios` (rebalance/domain/test_examples.py, rebalance/domain/test_invariants.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 두 결과가 완전히 같고, 금액은 원 단위 정수다… |
| US-15-AC7 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_performance_50_items_under_1s` (rebalance/domain/test_invariants.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 1초 안에 결과가 표시된다… |
| US-15-AC8 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_order_and_fee_notice_no_order_button_us_15_ac8_us_17_ac3` (rebalance/web/test_plan_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 주문 버튼은 없고 "주문은 삼성증권에서 직접 하세요" 가 표시된다… |
| US-15-AC9 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_no_target_us_15_ac9`, `test_unavailable_without_target_or_snapshot_us_15_ac9` 외 1개 (rebalance/domain/test_examples.py, rebalance/services/test_plan_service.py 등) | PASS (3개 함수, 2026-11-27 실행) | OK | "먼저 목표 포트폴리오를 확정하세요" 와 추천 화면 (US-10) 으로 가는 버… |
| US-15-AC10 | US-15 | `U4 rebalance` | rebalance Step 1, 2, 4, 5 | `test_example4_deposit_us_15_ac10`, `test_deposit_locked_us_15_ac10` (rebalance/domain/test_examples.py, rebalance/web/test_plan_pages.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 정기예금은 "매매 불가 · 유지" (수량 0) 로 금액과 함께 표시된다. 목표 … |
| US-16-AC1 | US-16 | `U4 rebalance` | rebalance Step 2, 5 | `test_example2_cash_short_us_16_ac1`, `test_br_cash_02_allocate_proportional_then_gap` (rebalance/domain/test_examples.py, rebalance/domain/test_rules.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 매수 가능 금액 70,000원 (현금 10,000 + 매도 대금 60,000) … |
| US-16-AC2 | US-16 | `U4 rebalance` | rebalance Step 2, 5 | `test_example3_limit_adjust_us_16_ac2`, `test_br_lim_04_risk_limit_unavailable` (rebalance/domain/test_examples.py, rebalance/domain/test_rules.py) | PASS (2개 함수, 2026-11-27 실행) | OK | 매도 수량 1주 (초과 500,000 ÷ 300,000 = 1.67 → 내림 1… |
| US-16-AC3 | US-16 | `U4 rebalance` | rebalance Step 2, 5 | `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` (rebalance/web/test_plan_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 계획 후 예상 위험자산 비중과 한도 70% 가 함께 표시된다… |
| US-17-AC1 | US-17 | `U4 rebalance` | rebalance Step 2, 5 | `test_example1_steps_us_17_ac1_ac2` (rebalance/domain/test_examples.py) | PASS (1개 함수, 2026-11-27 실행) | OK | 순서가 ① ETF A · 국채 B 매도 → ② 매도 대금 결제 (T+2 영업일)… |
| US-17-AC2 | US-17 | `U4 rebalance` | rebalance Step 2, 5 | `test_example1_steps_us_17_ac1_ac2` (rebalance/domain/test_examples.py) | PASS (1개 함수, 2026-11-27 실행) | OK | ETF C 66주 중 현재 현금 1,000,000원으로 살 수 있는 33주 (9… |
| US-17-AC3 | US-17 | `U4 rebalance` | rebalance Step 2, 5 | `test_order_and_fee_notice_no_order_button_us_15_ac8_us_17_ac3` (rebalance/web/test_plan_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | "수수료 · 세금 · 보수 제외, 참고용" 문구가 표시되고, 계산에 수수료 · … |
| US-17-AC4 | US-17 | `U4 rebalance` | rebalance Step 2, 5 | `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` (rebalance/web/test_plan_pages.py) | PASS (1개 함수, 2026-11-27 실행) | OK | "ETF · 국채 매도 대금은 매도일 포함 2영업일 뒤 (T+2) 에 들어옵니다… |

#### NFR (13)

| ID | 내용 요약 | Unit | 단위 NFR (설계) | 테스트 · 근거 | 실행 결과 | 상태 | 대상 · 사유 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NFR-1 | 사용자 PC (Windows 10 이상) 에서 로컬로 실행되는 웹… | core · recommendation · rebalance | CNFR-SEC-01 (127.0.0.1) · RNFR-SEC-07 (외부 연결 범위) | `test_us06_ac1_binds_loopback_only`, `test_launcher`, `test_llm_sdks_only_in_llm_adapters`, `test_selector_follows_saved_selection_without_restart` | PASS | OK |  |
| NFR-2 | 사용자 1명. 앱 자체 로그인 없음. 외부 네트워크 접속은 받지 … | core | CNFR-SEC-01 · CNFR-SCAL-01 (사용자 1명, 로그인 없음) | `test_us06_ac1_binds_loopback_only`, `test_origin_guard` | PASS | OK | 인증 기능이 없다는 요구라 대응 테스트는 바인딩 · 출처 검사 |
| NFR-3 | 증권사 로그인 정보를 저장하지 않음. 잔고 · 포트폴리오 데이터는… | 4개 unit | CNFR-SEC · KNFR-SEC-01 · 04 ~ 06 · RNFR-SEC-01 | `test_u2_never_types_or_reads_cookies_and_changes_screen_only_in_safe_actions`, `test_account_number_never_leaves_adapter_shape`, `test_account_like_blocked`, U3 프롬프트 테스트 | PASS | OK |  |
| NFR-4 | 로그인 완료 후 잔고 수집 · 저장… | collection | KNFR-PERF-01 ~ 03 | `test_fifty_products_under_one_second`, `test_cancel_and_overall_timeout` + 실제 수집 46.6초 (수동) | PASS | OK |  |
| NFR-5 | 매매 계획 계산 · 확정 전 검사… | core · rebalance · recommendation | CNFR-PERF-04 · PNFR-PERF-01 · RNFR-PERF-06 | `test_performance_50_items_under_1s` 등 성능 테스트 | PASS | OK |  |
| NFR-5a | LLM 추천 (재요청 포함, Claude 는 웹 검색 포함)… | recommendation | RNFR-PERF-01 ~ 04 · RNFR-REL-04 | U3 서비스 테스트 (시간 제한 · 재시도 배분, 가짜 시계) | PASS | OK |  |
| NFR-6 | 수집 실패 시 알림 · 대체 경로 제공 (FR-1.5, FR-2)… | collection · core · recommendation | KNFR-REL-01 · 02 · CNFR-REL-05 · RNFR-REL-08 | `test_screen_changes_fail_without_saving`, `test_total_mismatch_and_invalid`, core 저장소 원자적 저장 테스트 | PASS | OK |  |
| NFR-7 | 증권사 화면 읽기 부분 (화면 위치 · 선택자) 을 한 곳에 모아… | collection · rebalance · recommendation | KNFR-MNT-01 · 02 · PNFR-MNT-02 · RNFR-MNT-07 | `test_samsung_addresses_and_selectors_live_in_one_file`, `test_selector_items_are_filled_and_unique` | PASS | OK |  |
| NFR-8 | 계산 결과는 참고용 추정치. LLM 추천은 투자 권유가 아닌 참고… | core · rebalance · recommendation | CNFR-MAINT-02 (BR-CALC-09) · PNFR-USA-04 · RNFR-USA-03 · 04 | `test_order_and_fee_notice_no_order_button_us_15_ac8_us_17_ac3`, `test_recommend_flow_and_result_page_us_10_ac1_us_11`, `test_br_msg_05_evidence_and_fallback` | PASS | OK | 2회차: 세 테스트의 docstring 에 PNFR-USA-04 · RNFR-USA-03 · 04 (NFR-8) 표기 추가 |
| NFR-9 | 계획 계산 · 검사 · 종목 검증 로직은 화면 · 수집 · LLM… | 4개 unit | CNFR-MAINT-01 · KNFR-REL-03 ~ 05 · KNFR-MNT-04 · RNFR-MNT-04 · PNFR-MNT-01 | `tests/core/test_architecture.py` 18개, 기본 실행이 외부 없이 통과 (603개) | PASS | OK |  |
| NFR-10 | 한국어 화면, KRW · % 표시 형식 통일… | core · rebalance · recommendation | CNFR-USE-04 · PNFR-USA-01 ~ 03 · RNFR-USA-01 · 02 · 06 | `test_us06_ac2_ac3_ac5_holdings_numbers`, `test_data_testids_on_interactive_elements`, 각 unit 화면 테스트 | PASS | OK |  |
| NFR-11 | **확정 (2026-11-26, NFR Requirements (… | core · recommendation | tech-stack-decisions.md | `pyproject.toml` · `uv.lock`, 빌드 성공 (build-and-test-summary) | PASS | OK | 기술 스택 확정 요구 — 테스트 대신 빌드 결과가 근거 |
| NFR-12 | LLM API 키 (`GEMINI_API_KEY` · `ANTHR… | core · recommendation | CNFR-SEC-05 · RNFR-SEC-02 · 03 · 10 | `test_no_forbidden_columns`, `test_settings_page_shows_providers_models_and_web_search`, core 설정 · 로그 가림 테스트 | PASS | OK |  |

## 3. 역방향 추적 (근거 없는 항목)

| 항목 | 위치 | 상태 | 사유 |
| --- | --- | --- | --- |
| 구현 계획 Step (core · recommendation · rebalance · collection · CR-1) | construction/plans/*-code-generation-plan.md | OK | 계획마다 "스토리 추적" 표가 있고 모든 Step 이 스토리 · AC 또는 설계 ID 를 인용 |
| 소스 파일 (py 80개 중 `__init__.py` 제외) | src/pension_manager/ | OK | 모두 code 요약 문서 또는 구현 계획에 이름이 있음 (스크립트 대조, 빠진 파일 0) |
| `__init__.py`, `tests/fakes/`, `tests/**/conftest.py`, `tests/collection/helpers.py` · `fixtures/` | src · tests | N/A | 패키지 초기화 · 테스트 보조 (가짜 구현 · 견본) |
| `.lab/screen-explorer/` | 작업 공간 | N/A | Functional Design 조사 도구 (앱 코드 아님, 빌드 산출물의 wheel 에 포함되지 않음) |
| `test_compute_uses_u3_catalog_price_and_snapshot` | tests/rebalance/services/test_plan_service.py | OK | docstring 에 표기한 ID: BR-PRC-01 · 02, PNP-14 (2회차 보완) |
| `test_parse_price` | 같은 파일 | OK | docstring 에 표기한 ID: BR-PRC-04 · PNP-09 (2회차 보완) |
| `test_no_snapshot` | tests/rebalance/web/test_plan_pages.py | OK | docstring 에 표기한 ID: BR-PFB-02 · PNP-04 (2회차 보완) |
| `test_price_override_fragment_f3` | 같은 파일 | OK | docstring 에 표기한 ID: F3 · BR-PRC-02 · 04 (2회차 보완) |
| `test_u3_links_to_plan` | 같은 파일 | OK | docstring 에 표기한 ID: BR-FB-02 (U4 logical-components 3절) (2회차 보완) |
| `test_no_forbidden_columns` | tests/recommendation/adapters/test_repositories.py | OK | docstring 에 표기한 ID: NFR-12 · RNFR-SEC-02 (2회차 보완) |
| `test_instrument_replace_all_and_meta` | 같은 파일 | OK | docstring 에 표기한 ID: RNP-06 · RLC-11 (2회차 보완) |
| `test_instrument_set_tradable_broker` | 같은 파일 | OK | docstring 에 표기한 ID: BR-CAT-04 · RLC-11 (2회차 보완) |
| `test_record_roundtrip_and_by_job` · `test_record_keeps_latest_20` | 같은 파일 | OK | docstring 에 표기한 ID: RLC-11 · RNFR-SCAL-01 (2회차 보완) |
| `test_target_confirm_with_classifications_and_history` · `test_target_confirm_is_atomic` | 같은 파일 | OK | docstring 에 표기한 ID: BR-TP-04 · 05, BR-RISK-U3-04 (US-13-AC2 · AC6) (2회차 보완) |
| `test_request_counter_increment_and_prune` | 같은 파일 | OK | docstring 에 표기한 ID: RNP-16 (2회차 보완) |

- 테스트 함수 432개 모두 함수 이름 · docstring 또는 파일 머리말에 AC · NFR · 규칙 (BR) · 패턴 (NP) · 컴포넌트 (LC) · 흐름 (F) ID 가 있음
- 1회차 표에 적었던 대응 ID 중 틀린 것을 설계 문서로 다시 확인해 바로잡음: 추천 기록 보관은 RNP-07 이 아니라 RLC-11 · RNFR-SCAL-01, 종목 목록 통째 교체는 BR-CAT-02 가 아니라 RNP-06 · RLC-11, 스냅샷 없음은 BR-PFB-02

## 4. 일관성 경고

- 없음 (1회차 2건 해소)
  - unit-of-work-story-map.md: US-09 제목 · AC 수 (U3 30 · 합계 78) 를 stories.md 와 맞춤
  - collection-code-generation-plan.md: Step 문구는 실행 기록으로 두고, 3-1절 "실행 뒤 바뀐 것" 에 변경 4건 (창 닫지 않음 · 탭 고르기 · 조회 누르기 · Playwright import 위치) 을 적음

## 5. 보완 제안

없음 (1회차 3건 반영: story map 갱신, ID 없던 테스트 13개와 NFR-8 근거 테스트 3개에 ID 표기)

## 6. 한계

- AI 가 문서를 대조한 결과이며 기계 검증 (2.x `traceability.json` + 검사 엔진) 이 아님
- ② 의 실행 결과 고리는 과정 확장 (2.x Gate 3 범위 밖)
- AC ↔ 테스트 연결은 **ID 표기가 같은지** 로 찾았고, 테스트 본문이 그 AC 의 Given · When · Then 을 빠짐없이 검사하는지는 78개 전부를 읽어 확인하지 않았음. 연결이 1개뿐인 AC 17개는 AC 문구와 테스트 이름이 맞는지만 확인함
- `live` 5개 (실제 Gemini · Claude · 공공데이터포털 호출) 는 이번 실행에 없음 → 실제 외부 연결은 이 점검의 근거가 아님. CR-1 뒤의 실제 LLM 연결은 아직 확인되지 않음
- US-01 의 실제 화면 근거 (AC3 ~ AC5) 는 사람이 한 수집 1회 (collection code-summary 5절) 이며, "다른 계좌가 골라져 있는 경우" 와 "현금잔고 표에 원화 줄이 있는 경우" 는 견본으로만 확인됨
- FR 은 스토리까지만 직접 대조하고 그 아래는 AC 표로 대신함 (FR 마다 테스트를 따로 찾지 않음)
- 2회차 보완은 문서와 테스트 docstring 만 바꿨고 (동작 변경 없음), 보완 뒤 전체 테스트를 다시 실행해 603개 통과를 확인함

## 7. 사람 확인

- [x] 점검 결과 검토 완료 (승인자: 사용자 — "다음 Stage 로 진행", 시각: 2026-11-27T11:28:10Z)
