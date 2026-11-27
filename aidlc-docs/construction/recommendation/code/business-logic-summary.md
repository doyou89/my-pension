# 비즈니스 로직 요약 — U3 recommendation

- 위치: `src/pension_manager/recommendation/domain/` (순수 함수, LLM · DB · 웹 없이 테스트, NFR-9)
- U1 에서 고친 곳: `core/domain/models.py` · `validation.py` · `analyzer.py`, `core/ports/external.py`
- 테스트: `tests/recommendation/domain/` (catalog_risk · draft · comparison_usage_messages), U1 `tests/core/domain/test_validation.py` 에 2개 추가

## U1 변경

| 위치 | 변경 | 규칙 |
| --- | --- | --- |
| `models.py` | `Severity` (BLOCK · CONDITION) 와 `Violation.severity` (기본 BLOCK), `DcRules` 값 (70% · 하한 5%p · 오차 0.10%p · 재요청 2회), `Profile` 5단계 · `PROFILE_LABELS`, `SourceLink`, `RecommendationRequest` (exclusions · min/max_count), `WeightLine` (asset_class · reason), `TargetOrigin`, `TargetPortfolio` 필드 | domain-entities 3 · 4 · 5절 |
| `validation.py` | `validate_weights`: 목표 · 한도 동시 초과 = 메시지 1개 (BLOCK), 목표만 초과 = CONDITION. `validate_tradable(..., reasons=)`: 매수 불가 사유 문구 | BR-REC-05 · 07, US-12-AC4 |
| `analyzer.py` | `operating_base(snapshot)` = (총 적립금 − 정기예금, 정기예금 합) | BR-CMP-01 (U4 도 사용) |
| `ports/external.py` | P2 `LlmRecommenderPort` (`open_session(LlmPrompt)` · `LlmSession.attempt(feedback, timeout_s, progress)` · `check` · `supports_web_search`), `LlmUnavailableError(reason, transient)` · `LlmFormatError` · `LlmUsage` · `RawRecommendation`, P3 `fetch_listed(progress)` · `ListedInstrument` · `SourceUnavailableError` | domain-entities 7절, RNP-03 · 04 |

- P2 서명 메모: FD 의 `open_session(request, rules, catalog_lines)` 는 코드에서 `open_session(LlmPrompt)` 로 구현. 조건 · 규칙 · 종목 표를 PromptBuilder 가 글로 만든 결과를 넘김 (RNP-11 "보내는 글은 한 곳에서만")

## U3 도메인 모듈

| 모듈 | 함수 · 타입 | 규칙 |
| --- | --- | --- |
| `catalog.py` | `standard_code`, `is_gov_bond_name`, `exclusion_reason` (키워드 한 곳), `make_instrument` (출처 줄 → 종목, 목록 밖이면 None), `exclusion_message`, `Instrument` · `CatalogMeta` · `CatalogSnapshot` (is_empty · is_stale · tradable_codes · exclusion_messages), `search` | BR-CAT-01 · 03 · 04 · 05 · 07 · 08 |
| `risk.py` | `guess_class_name` (키워드 한 곳), `program_class` (저장 분류 우선), `parse_llm_risk` | BR-RISK-U3-01 ~ 03 |
| `draft.py` | `parse_request` · `looks_like_account` | BR-REQ-01 ~ 04 · 08, BR-PRIV-04 |
| | `normalize` (표준 코드 · 목록 이름 · 반올림 · 프로그램 구분 · 형식 · 중복), `fix_small_sum`, `check_recommendation`, `format_error_violation`, `decide` | BR-REC-02 ~ 09 · 11 · 12 |
| | `DraftLine` · `RecommendationDraft` · `Attempt` · `Failure` · `RecommendationRecord` · `RecStatus` | domain-entities 3절 |
| | `EditLine` · `PortfolioDraft` · `DraftCheck` · `check_portfolio_draft`, `classification_changes` | BR-TP-03 · 04 · 07, BR-RISK-U3-04 |
| `comparison.py` | `operating_compare` → `OperatingComparison` (비율 0 ~ 1, U1 표시 필터 사용) | BR-CMP-01 ~ 04 |
| `usage.py` | `Usage`, 가격표 `CLAUDE_PRICES` (기준일 2026-11-27), `estimate_cost`, `per_request_range`, `format_usd` | RNP-17, BR-MSG-05 |
| `messages.py` | 원인 문구 (7개 + CANCELLED · APP_RESTART) × 제공자, 외부 전송 안내, LLM 상태 · 키 안내, 근거 데이터, 대체 안내, 참고용 문구 | BR-FB-01 ~ 04, BR-MSG-01 ~ 05, BR-PRIV-05 |

## 판단 기준 (구현에서 정한 세부)

| 항목 | 구현 |
| --- | --- |
| 위반 규칙 ID | U1 검증 함수가 내는 위반은 U1 ID 그대로 (합계 BR-W-02, 70% · 목표 BR-W-03, 매수 가능 BR-W-05). U3 고유는 BR-REC-03 · 06 · 08 · 09, BR-TP-03, BR-REQ-01 ~ 04, BR-PRIV-04 |
| 계좌번호 모양 | 숫자 8자리 이상 (숫자 사이 하이픈 · 공백 1개 허용). 쉼표 금액은 통과 |
| 레버리지 · 인버스 키워드 | 레버리지 · 2X · 3X / 인버스 · -1X · -2X · -3X (인버스 우선 판정) |
| 형식 오류 줄 | 비중이 숫자가 아니면 그 줄 비중 0 + BR-REC-03 위반 (초안은 남김). 응답 전체를 읽을 수 없으면 초안 없음 |
| 편집 칸 빈칸 | 비중 · 현금 빈칸 = 0 으로 보고 합계 검사 |
| 비교 기준 금액 0 | 현재 비중 0 |

## 테스트 대응

| 대상 | 테스트 |
| --- | --- |
| 예시 1 · 2 (US-11-AC2) | `test_example1_comparison_us_11_ac2`, `test_example2_deposit_excluded_br_cmp_01` |
| 예시 3 (US-12-AC1 · AC2) | `test_example3_leverage_blocked_us_12_ac2`, `test_example3_second_attempt_passes_us_12_ac1` |
| 예시 4 (US-12-AC3) | `test_example4_*` 3개 |
| 예시 5 (US-12-AC4) | `test_example5_target_range` (6경우), `test_br_rec_05_combined_message_us_12_ac4` |
| 예시 6 (US-13-AC2 ~ AC4) | `test_example6_*` 3개 |
| 성능 | `test_rnfr_perf_06_validation_2000_instruments_under_1s`, `test_rnfr_perf_07_search_2000_under_300ms` |
