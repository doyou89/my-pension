# 코드 요약 — U3 recommendation

- 계획: [recommendation-code-generation-plan.md](../../plans/recommendation-code-generation-plan.md) (22 Step)
- 세부 요약: [business-logic-summary.md](business-logic-summary.md) (도메인 · U1 변경), [adapters-summary.md](adapters-summary.md) (저장소 · 공공데이터포털 · LLM), [web-summary.md](web-summary.md) (화면)
- 결과 (2026-11-27): `ruff check` · `ruff format --check` 통과, `pytest` **392개 통과** (live 5개 제외), 커버리지 98%. 앱 실행 확인 (임시 data 폴더): 추천 · 설정 · 목표 포트폴리오 · 편집 화면 200, 설정 화면 "연결 확인" 이 실제 Gemini 에서 성공, 로그에 키 값 없음

## 1. 파일

| 구분 | 파일 |
| --- | --- |
| 새로 만듦 (앱) | `recommendation/domain/{catalog, risk, draft, comparison, usage, messages}.py`, `recommendation/services/{prompt, retry, repositories, catalog, recommendation, target_portfolio}.py`, `recommendation/adapters/{repositories, data_go_kr}.py`, `recommendation/adapters/sql/recommendation_v1.sql`, `recommendation/adapters/llm/{schema, gemini, claude, factory}.py`, `recommendation/web/routes.py`, `recommendation/web/templates/*.html` (11개), `recommendation/web/static/draft.js` |
| U1 수정 | `core/domain/{models, validation, analyzer}.py`, `core/ports/external.py`, `core/services/jobs.py` (`JobFailed`), `core/adapters/{settings, logging_setup}.py`, `core/web/{shell, routes}.py`, `core/web/templates/{base, job_status}.html`, `core/web/static/{app.js, app.css}`, `app.py` |
| 설정 · 문서 | `pyproject.toml` (google-genai · anthropic · httpx 실행 의존성, pytest 표시 `live`), `uv.lock`, `README.md` (추천 사용법 · 키 3개 · live 시험), `.env.example` (변경 없음, `PM_DATA_GO_KR_KEY` 이미 있음) |
| 테스트 (새로 만듦) | `tests/recommendation/{conftest, domain/*, services/*, adapters/*, web/*, live/test_live}.py`, `tests/fakes/{instruments, llm}.py` |
| 테스트 (U1 수정) | `tests/core/domain/test_validation.py` (+2), `tests/core/adapters/test_backup_settings_logging.py` (+1), `tests/core/test_architecture.py` (+4: U3 계층 · SDK 위치) |

## 2. 테스트 수

| 묶음 | 개수 |
| --- | --- |
| U3 도메인 (`tests/recommendation/domain`) | 120 |
| U3 서비스 (가짜 LLM · 포털 · 메모리 저장소) | 42 |
| U3 어댑터 (SQLite · MockTransport · 가짜 SDK 계약) | 54 |
| U3 화면 (실제 앱 조립 + 가짜 LLM · 포털) | 19 |
| U1 (기존 150 + 추가 7) | 157 |
| 합계 (기본 실행) | 392 |
| live (`-m live`) | 5 — Gemini 추천 · 연결 확인, 공공데이터포털 ETF · 채권 필드, Claude 추천 (`PM_LIVE_CLAUDE=1` 일 때만) |

## 3. live 시험 결과 (2026-11-27)

| 시험 | 결과 |
| --- | --- |
| Gemini 연결 확인 (`models.get`) | 통과 |
| Gemini 추천 1회 (작은 종목 표 6줄, 생각 깊이 HIGH) | 통과 — **104.9초**, 입력 1,241 · 출력 1,877 토큰, 종목 5개, 위반 없음. NFR Design 시험 (종목 1,040줄, 14.1초) 보다 훨씬 느림 → 응답 시간 편차가 큼 (RNFR-PERF-04 관찰 대상) |
| 공공데이터포털 ETF · 채권 필드 | **건너뜀** — 인증키 미승인 (HTTP 403 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`). 필드 이름은 공식 명세 기준으로 미확인 |
| Claude 추천 | 건너뜀 (Question 1 = A, 요금) |

## 4. AC ↔ 테스트 (27 / 27)

| AC | 테스트 |
| --- | --- |
| US-09-AC1 | `test_nav_and_no_key_us_09_ac1_ac3`, `test_key_set_status_and_gemini_notice_us_10_ac4`, `test_llm_status_and_check_connection_rnp_18`, `test_settings_check_and_refresh` |
| US-09-AC2 | `test_keys_never_in_pages_and_no_calls_at_start_us_09_ac2`, `test_settings_catalog_key_masked_with_encoded_form`, `test_key_never_logged_rnp_12`, `test_key_hidden_in_repr_rnp_12`, `test_no_forbidden_columns` |
| US-09-AC3 | `test_nav_and_no_key_us_09_ac1_ac3`, `test_br_req_05_no_key_or_empty_catalog`, `test_manual_cash_only_br_tp_06_07_us_14_ac3` |
| US-10-AC1 | `test_recommend_flow_and_result_page_us_10_ac1_us_11`, `test_first_attempt_passes_us_12_ac1`, `test_br_req_parse_ok_defaults` |
| US-10-AC2 | `test_br_req_01_target_range_us_10_ac2`, `test_br_req_08_all_violations_at_once`, `test_condition_violation_400_us_10_ac2`, `test_br_req_08_condition_violation_no_job_us_10_ac2` |
| US-10-AC3 | `test_us_10_ac3_no_holdings_or_account_sent`, `test_sent_text_is_prompt_builder_output_rnp_11` (두 어댑터), `test_br_priv_04_account_like`, `test_br_priv_04_account_like_blocks_before_request`, `test_account_like_blocked` |
| US-10-AC4 | `test_br_priv_05_external_notice_us_10_ac4`, `test_key_set_status_and_gemini_notice_us_10_ac4`, `test_claude_notice_and_cost_range` |
| US-10-AC5 | `test_claude_web_sources_required_and_cost_us_10_ac5`, `test_gemini_no_source_rule_us_10_ac5`, `test_claude_web_search_first_attempt_only`, `test_claude_sources_only_from_search_results`, `test_br_prv_01_catalog_has_tradable_only_and_price_date`, `test_br_msg_05_evidence_and_fallback`, `test_claude_sources_new_tab_and_cost` |
| US-10-AC6 | `test_keys_never_in_pages_and_no_calls_at_start_us_09_ac2` (화면 조회 · 시작 때 요청 없음), `test_running_job_reused_br_job_01` |
| US-11-AC1 | `test_recommend_flow_and_result_page_us_10_ac1_us_11` |
| US-11-AC2 | `test_example1_comparison_us_11_ac2`, `test_example2_deposit_excluded_br_cmp_01`, `test_outcome_view_comparison_and_rows_us_11` |
| US-11-AC3 | `test_br_msg_05_evidence_and_fallback`, `test_recommend_flow_and_result_page_us_10_ac1_us_11` (참고용 문구) |
| US-12-AC1 | `test_example3_second_attempt_passes_us_12_ac1`, `test_first_attempt_passes_us_12_ac1`, `test_example5_target_range` |
| US-12-AC2 | `test_example3_leverage_blocked_us_12_ac2`, `test_example3_retry_after_leverage_us_12_ac2`, `test_br_cat_04_exclusion_message_us_12_ac2` |
| US-12-AC3 | `test_example4_sum_95_violates_us_12_ac3`, `test_example4_small_sum_fixed_with_cash` |
| US-12-AC4 | `test_br_rec_05_combined_message_us_12_ac4`, `test_weights_severity_u3` |
| US-12-AC5 | `test_three_violations_us_12_ac5`, `test_violations_shown_us_12_ac5`, `test_br_rec_11_decide` |
| US-12-AC6 | `test_br_rec_07_unknown_code_us_12_ac6`, `test_tradable_reason_message_u3` |
| US-13-AC1 | `test_draft_from_recommendation_br_tp_01_us_13_ac1`, `test_edit_recheck_confirm_us_13` |
| US-13-AC2 | `test_confirm_from_recommendation_saves_and_classifies_us_13_ac2`, `test_example6_confirm_ok_us_13_ac2`, `test_target_confirm_with_classifications_and_history` |
| US-13-AC3 | `test_example6_sum_99_us_13_ac3`, `test_confirm_rejects_violations_us_13_ac3_ac4`, `test_edit_recheck_confirm_us_13` |
| US-13-AC4 | `test_example6_risk_71_us_13_ac4`, `test_edit_recheck_confirm_us_13` |
| US-13-AC5 | `test_br_cat_08_search_order_and_tradable_only`, `test_new_line_tradable_only_and_program_class_us_13_ac5`, `test_search_and_add_row_us_13_ac5` |
| US-13-AC6 | `test_history_and_current_br_tp_05_us_13_ac6`, `test_manual_cash_only_and_history_us_13_ac6` |
| US-14-AC1 | `test_failure_keeps_confirmed_and_fallback_us_14_ac1`, `test_failure_fallback_manual_us_14_ac1_ac3`, `test_br_fb_01_failure_texts`, `test_failure_with_confirmed_target_fallback` |
| US-14-AC2 | `test_time_short_no_retry_us_14_ac2`, `test_sdk_timeout_is_remaining_time_rnp_01`, `test_wait_skipped_when_not_enough_time_rnfr_rel_04` |
| US-14-AC3 | `test_manual_cash_only_br_tp_06_07_us_14_ac3`, `test_failure_fallback_manual_us_14_ac1_ac3` |

## 5. 설계와 다른 점 · 남은 것

| 항목 | 내용 |
| --- | --- |
| P2 서명 | FD `open_session(request, rules, catalog_lines)` → 코드 `open_session(LlmPrompt)` + `attempt(feedback, timeout_s, progress)`. 글은 PromptBuilder 만 만듦 (RNP-11) |
| Claude 응답 형식 | `output_config.format` 대신 JSON 을 글로 받아 읽음 (웹 검색 인용과 구조화 출력을 함께 쓰면 400, 문서 확인). Claude live 시험으로 다시 확인 가능 |
| 작업 전체 제한 | JobRunner 제한 = 추천 제한 180초 + 5초 (기록 저장 여유). 추천 자체는 마감 시각으로 180초 안에 끝냄 |
| 추천 요청 응답 | 진행 상태 조각 대신 303 → 추천 화면 (실행 중 작업을 진행 상태로 보여 줌), 끝나면 결과 화면으로 자동 이동 |
| U3 `domain/` 폴더 | unit-of-work 의 U3 구성 (services · adapters · web) 에 더함 (LLM 없이 테스트) |
| 공공데이터포털 | 인증키 미승인으로 응답 필드 미확인. 승인 뒤 `uv run pytest -m live -k data_go_kr` 로 확인하고, 다르면 `data_go_kr.py` 의 `FIELDS` 만 고침 |
| Gemini 응답 시간 | 1회 측정 105초 (작은 표) · 14초 (큰 표). 첫 시도가 길면 재요청이 "시간 부족" 으로 끝날 수 있음 |
