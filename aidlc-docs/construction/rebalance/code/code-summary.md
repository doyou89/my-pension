# 코드 요약 — U4 rebalance

- 계획: [rebalance-code-generation-plan.md](../../plans/rebalance-code-generation-plan.md) (8 Step)
- 결과 (2026-11-27): `ruff check` · `ruff format --check` 통과, `pytest` 전체 **446개 통과** (U4 51개), 커버리지 전체 98% · U4 계산기 99%. 앱 실행 확인 (임시 data 폴더): `/plan` · `/portfolio` 200, 메뉴 "매매 계획" 켜짐. 점검 중 `/plan/table` 을 계획 없이 열면 500 이 나던 것을 고침 (사유 표시 + 테스트)

## 1. 파일

| 구분 | 파일 | 내용 |
| --- | --- | --- |
| 도메인 | `rebalance/domain/constants.py` | 거래 단위 (1주 · 액면 1,000원), 가격 기준 10,000, 한도 70%, T+2, 가격 입력 범위, 반복 상한 (PNP-13) |
| | `rebalance/domain/models.py` | Action · Unit · PriceSource · WarningCode · UnavailableReason, CatalogPrice · PlanInput · PlanLine · RebalancePlan (`step(n)` · `others`) · PlanUnavailable |
| | `rebalance/domain/planner.py` | `plan(PlanInput)` 10단계, `allocate` (현금 부족 · 지금 매수 배분), `_limit_adjust` (70% 맞춤), `money` · `qty_text` |
| 서비스 | `rebalance/services/plan.py` | `PlanService.compute(price_inputs)` → `PlanView` (계획 · 가격 오류 · 입력 원문), `parse_price`, 요약 로그 |
| 화면 | `rebalance/web/routes.py` | `GET /plan` · `GET /plan/table`, `install_rebalance` (메뉴 · 필터 `qty` · `price` · 도움말) |
| | `rebalance/web/templates/plan.html` · `plan_table.html` | 주문 · 참고용 문구, 가격 기준 · 경고, 실행 순서 ① ② ③ 표, 유지 · 매매 불가 · 계산 못 함 표, 계획 후 예상 (운용 · 계좌 전체 위험자산 + 70%), 가격 고침 칸 (`change` 때 조각 다시 받기), 인쇄용 표시 |
| U1 · U3 수정 | `core/web/static/app.css` | `@media print` (PNP-11), `.print-only` |
| | `recommendation/web/templates/recommend_result.html` · `portfolio.html` | 대체 안내 링크 → "매매 계획 보기" (`/plan`), 목표 포트폴리오 화면에 "매매 계획 보기" |
| | `app.py` | `PlanService` 조립 (U1 저장소 + U3 `TargetPortfolioService` · `CatalogService`), `install_rebalance` |
| 테스트 | `tests/rebalance/helpers.py`, `domain/test_examples.py` (13) · `test_rules.py` (16) · `test_invariants.py` (2), `services/test_plan_service.py` (11), `web/test_plan_pages.py` (9) | |
| | `tests/core/test_architecture.py` (+3) | U4 도메인 순수, U4 서비스는 U3 서비스만, U3 는 U4 를 import 하지 않음 |
| 문서 | `README.md` | 매매 계획 사용법 |

## 2. 설계와 다르게 한 것

| 항목 | 내용 |
| --- | --- |
| 70% 맞춤 (PNP-06) | NFR Design 은 "1단위씩과 같은 결과를 묶음으로" 였으나, 구현은 **1단위씩 그대로**. 확정 포트폴리오의 위험자산이 70% 이하이므로 초과는 매도 수량 내림에서만 생기고 (위험 종목마다 1단위 미만), 반복은 위험 종목의 남은 단위 몇 개 안에서 끝남. 종목 50개 최악 경우 0.02초. 그래서 묶음 계산 · 참고 구현 비교 테스트는 두지 않고 반복 상한 (10만) 만 둠 |
| 불변 조건 테스트 | 무작위 300개 중 절반은 "빠듯한" 경우 (위험 70% 가까이, 비싼 종목 · 적은 수량) 로 만들어 현금 부족 · 70% 맞춤 분기를 반드시 지나가게 하고, 테스트가 경고 4종을 모두 거쳤는지도 검사 |
| 화면 응답 | 가격 고침은 입력 칸의 `change` (칸을 벗어나거나 Enter) 때 조각을 다시 받음 (글자마다 보내면 입력 중 칸이 바뀜) |

## 3. AC ↔ 테스트 (17 / 17)

| AC | 테스트 |
| --- | --- |
| US-15-AC1 | `test_example1_quantities_us_15_ac1`, `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` |
| US-15-AC2 | `test_example1_post_plan_us_15_ac2` |
| US-15-AC3 | `test_hold_when_equal_us_15_ac3` |
| US-15-AC4 | `test_target_zero_sells_all_us_15_ac4` |
| US-15-AC5 | `test_snapshot_price_only_us_15_ac5`, 화면 "가격 기준" |
| US-15-AC6 | `test_deterministic_us_15_ac6`, `test_invariants_random_portfolios` (같은 입력 → 같은 결과) |
| US-15-AC7 | `test_performance_50_items_under_1s` |
| US-15-AC8 | `test_order_and_fee_notice_no_order_button_us_15_ac8_us_17_ac3` |
| US-15-AC9 | `test_no_target_us_15_ac9`, `test_unavailable_without_target_or_snapshot_us_15_ac9`, `test_nav_enabled_and_no_target_us_15_ac9` |
| US-15-AC10 | `test_example4_deposit_us_15_ac10`, `test_deposit_locked_us_15_ac10` |
| US-16-AC1 | `test_example2_cash_short_us_16_ac1`, `test_br_cash_02_allocate_proportional_then_gap` |
| US-16-AC2 | `test_example3_limit_adjust_us_16_ac2`, `test_br_lim_04_risk_limit_unavailable` |
| US-16-AC3 | `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` (위험자산 두 기준 + 한도 70%) |
| US-17-AC1 | `test_example1_steps_us_17_ac1_ac2` |
| US-17-AC2 | `test_example1_steps_us_17_ac1_ac2` (지금 33주 · 결제 후 33주) |
| US-17-AC3 | `test_order_and_fee_notice_no_order_button_us_15_ac8_us_17_ac3` |
| US-17-AC4 | `test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17` (T+2 도움말 문구) |
