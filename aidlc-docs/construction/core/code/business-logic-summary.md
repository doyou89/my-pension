# 비즈니스 로직 요약 — U1 core (Step 2 ~ 7)

| 파일 | 내용 | 규칙 · 스토리 |
| --- | --- | --- |
| `src/pension_manager/core/domain/models.py` | 종류 `Kind` (ETF · STOCK · BOND · DEPOSIT), `Holding` 파생 값 (`price_unit` · `eval_amount` · `cost` · `pnl` · `return_ratio` · `unit_value`), `Snapshot.total`, 분류 · 작업 · 위반 · 뷰 타입, U3 · U4 공통 타입 자리 (`DcRules`, `WeightLine`, `RecommendationRequest`, `TargetPortfolio`) | BR-CALC-01 ~ 05, US-04-AC2 |
| `src/pension_manager/core/domain/classification.py` | 기본 자산군 8개, 종류 → 기본 자산군 → 기본 위험 · 안전, 저장 분류 우선, 현금 고정, 자산군 이름 · 삭제 검증 | BR-CL-01 ~ 10, US-07-AC1 · AC2 |
| `src/pension_manager/core/domain/validation.py` | `validate_snapshot_input` (행 정리 · 쉼표 · 대문자, 0 수량 제외, 중복, 종류별 필수, 직접 입력은 채권 · 예금만, 전부 아니면 저장 안 함), `validate_weights` · `validate_tradable` · `validate_request` (U3 · U4 용) | BR-IN-01 ~ 11, BR-W-01 ~ 05, US-04-AC3, US-05-AC3 |
| `src/pension_manager/core/domain/analyzer.py` | `analyze` (종목 · 자산군 · 현금 비중, 위험자산 비중 · 70% 초과 · 초과 폭), `compare_to_target` (U3 비교) | BR-CALC-05 ~ 09, BR-RISK-01 ~ 04, US-06-AC2, US-08-AC1 ~ AC4 |
| `src/pension_manager/core/domain/formatting.py` | 금액 · % · %p · 한국 시간 · 출처 · 종류 · 위험 표시 | BR-FMT-01 ~ 06, US-06-AC3 · AC5 |

- 계산: 금액 = 원 단위 `int`, 비율 = `Decimal`, 반올림은 표시 때만 (BR-CALC-09). 채권 가격 기준 수량 10,000 (R2-1 · R4), 환산 비율 역산 없음 (R4 B · R10 B)

## 테스트 (Step 6)

| 파일 | 대상 |
| --- | --- |
| `tests/core/domain/test_models.py` | US-04-AC2, 채권 ÷10,000, FD 예시 3 (국고채 14,110,000 · 17,000,000 · −2,890,000 · −17.00% · 0.7055원), 예금, 총 적립금 |
| `tests/core/domain/test_classification.py` | US-07-AC1 (종류별 기본값), US-07-AC2 (저장 분류 우선), BR-CL-05 · 06 · 07 · 10 |
| `tests/core/domain/test_validation.py` | US-04-AC3, US-05-AC3, BR-IN-01 ~ 11 각각, BR-W-01 ~ 05 (US-13-AC2 ~ AC4 · US-12-AC6 · US-10-AC2 예시) |
| `tests/core/domain/test_analyzer.py` | US-06-AC2 (FD 예시 1), US-08-AC1 ~ AC4 (예시 2, 70.00% 경계), US-11-AC2 계산, BR-FMT |

- 실행 결과 (Step 6 시점): `uv run pytest tests/core/domain` → 75 passed, 도메인 커버리지 99%
