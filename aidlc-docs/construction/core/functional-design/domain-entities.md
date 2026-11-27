# 도메인 엔티티 (Domain Entities) — U1 core

- 근거: [core-functional-design-plan.md](../../plans/core-functional-design-plan.md) 답변 (Q1 ~ Q10), [core-functional-design-review-questions.md](../../plans/core-functional-design-review-questions.md) 검토 답변 (R1 ~ R10, 2026-11-26 반영 — 화면 탐색 결과 근거. R2-1 · R3 · R4 · R8 · R10 은 국고채 시세 확인 뒤 다시 반영), [component-methods.md](../../../inception/application-design/component-methods.md) C1, [stories.md](../../../inception/user-stories/stories.md) US-04 ~ US-08
- 기술 중립 표기. 금액 = 원 단위 정수 (`Money`), 비율 = 정밀 소수 (`Ratio`, 0 ~ 1), 표시용 % 는 BR-FMT 로 변환
- U1 이 소유하는 엔티티 (스냅샷 · 분류 · 자산군 · 작업 · 위반) 와, U3 · U4 가 쓰도록 U1 의 C1 에 자리만 두는 공통 타입을 구분한다

## 1. 엔티티 관계

```mermaid
erDiagram
    SNAPSHOT ||--o{ HOLDING : "보유 종목"
    HOLDING }o--|| CLASSIFICATION : "종목코드로 조회 (없으면 기본값)"
    CLASSIFICATION }o--|| ASSET_CLASS : "자산군"
    SNAPSHOT {
        id id
        datetime taken_at
        enum source
        money cash
    }
    HOLDING {
        string code
        string name
        enum kind
        int quantity
        money price
        money avg_price
        money eval_amount_override
        money cost_override
    }
    CLASSIFICATION {
        string code
        id asset_class_id
        enum risk
        datetime updated_at
    }
    ASSET_CLASS {
        id id
        string name
        bool builtin
        enum default_risk
    }
    JOB {
        id id
        enum kind
        enum status
        string stage_message
    }
```

- 분류 (Classification) 는 스냅샷이 아니라 **종목코드**에 붙는다 → 사용자가 한 번 바꾸면 이후 모든 스냅샷에 적용 (Q6 A, US-07-AC2)
- 저장된 분류가 없는 종목은 종류 (kind) → 기본 자산군 → 그 자산군의 기본 위험 · 안전 순서로 기본값을 계산해 쓰고, 저장하지 않는다 (BR-CL-01 · 02 · 10, R5 B)

## 2. U1 소유 엔티티

### Snapshot (잔고 스냅샷)

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| id | 식별자 | ✅ | 자동 부여 |
| taken_at | 시각 (UTC 저장, 표시는 한국 시간) | ✅ | 수집 · 입력 · 업로드 저장 시각 |
| source | `AUTO` · `MANUAL` · `CSV` | ✅ | 출처 (US-06-AC3) |
| holdings | Holding 목록 (0개 이상) | ✅ | 수량 0 행은 제외된 상태로 저장 (BR-IN-05) |
| cash | Money (≥ 0) | ✅ | 예수금 |

- 불변: 저장 후 수정 · 삭제하지 않음 (Q8 A). 잘못 넣었으면 새 스냅샷을 저장
- "최근 스냅샷" = taken_at 이 가장 늦은 것 (같으면 id 가 큰 것) (BR-HIST-02)

### Holding (보유 종목, 스냅샷의 일부)

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| code | 문자열 | ✅ | 종목코드 (BR-IN-02) |
| name | 문자열 | ✅ | 종목명 |
| kind | `ETF` · `STOCK` (주식) · `BOND` (채권) · `DEPOSIT` (예금) | ✅ | 종목 종류 — 삼성증권 보유종목 화면의 유형 탭 (국내주식 · 채권 · 단기상품) 기준 (R6 A, R1 대체). 현금성자산 (RP · MMW 등) 은 종목이 아니라 예수금 (cash) 에 합산 (R5) |
| quantity | 정수 (> 0) | ✅ | 보유 수량 |
| price | Money | ETF · 주식 ✅ (> 0), 채권 · 예금 선택 (빈칸 · 0 허용) | 현재가. **채권은 액면 10,000원당 시장가격** (예: 국고채 장내 시세 6,730). 기준 화면 (계좌잔고 퇴직연금 탭) 에는 채권 · 예금의 현재가가 없으므로 비워 둘 수 있음. 종합잔고 · MY 자산 화면의 채권 "현재가" 는 시장가격이 아니므로 쓰지 않음 (R2-1, R10 B) |
| avg_price | Money (≥ 0) | 선택 | 평균 매입가 (Q3 A, price 와 같은 기준 — 채권은 액면 10,000원당) |
| eval_amount_override | Money (> 0) | **예금 필수**, 채권은 현재가가 없으면 필수 (있으면 선택), ETF · 주식 입력 불가 | 평가금액 직접 입력 (원화). 기준 = 계좌잔고 퇴직연금 탭의 평가금액 (Q2 A → R2 B, R10 B) |
| cost_override | Money (≥ 0) | 채권 · 예금 선택, ETF · 주식 입력 불가 | 매입금액 직접 입력 (원화). 기준 = 계좌잔고 퇴직연금 탭의 매입원금 (R4 B) |
| reported_eval_amount · reported_pnl · reported_return | 숫자 | 선택 | 자동 수집 (U2) 이 화면에서 읽은 값 보관용. U1 계산에는 쓰지 않음. 단, 자동 수집은 읽은 평가금액 · 매입원금을 아래 "자동 수집 값 넣는 규칙" 대로 입력 속성에 넣으므로 현황은 증권사 평가금액과 같아짐 (R3 B) |

파생 값 (계산 규칙 BR-CALC-01 ~ 04, 저장하지 않음):

| 파생 값 | 정의 |
| --- | --- |
| price_unit (가격 기준 수량) | 채권 = 10,000 (액면 10,000원당 가격), 그 외 = 1 (R2-1 · R4) |
| eval_amount (평가금액) | eval_amount_override 가 있으면 그 값, 없으면 `quantity × price ÷ price_unit` |
| unit_value (1단위 원화 가치) | `eval_amount ÷ quantity` — U4 수량 계산에 사용 (Q2 A) |
| cost (매입금액) | cost_override 가 있으면 그 값, 없고 avg_price 가 있으면 `quantity × avg_price ÷ price_unit` (원 단위 반올림), 둘 다 없으면 없음 (손익 "-") (R4 B) |
| pnl (평가손익) | `eval_amount − cost` (cost 없으면 없음) |
| return_ratio (수익률) | `pnl ÷ cost` (cost 없거나 0 이면 없음) |

- eval_amount 는 override 도 price 도 없으면 계산할 수 없음 → 입력 검증에서 막음 (BR-IN-01)
- 환산 비율 (scale) 은 없앰: 평가금액과 현재가의 기준이 다르면 매입금액이 틀어지기 때문 (R4 B). 가격 기준은 price_unit 으로만 다룸

자동 수집 값 넣는 규칙 (R3 B · R8 · R10 B — 수집 화면 · 세부는 U2 Functional Design 에서 확정):

| 종류 | 계좌잔고 퇴직연금 탭에서 읽는 값 | Holding 에 넣는 값 |
| --- | --- | --- |
| ETF · 주식 | 상품코드, 수량, 매입원금, 평가금액 | price = 평가금액 ÷ 수량 (전일 종가 기준), avg_price = 매입원금 ÷ 수량 |
| 채권 · 예금 | 상품코드, 수량, 매입원금, 평가금액 | eval_amount_override = 평가금액, cost_override = 매입원금, price 는 비움 |
| 현금성자산 | 금액 | 종목이 아니라 예수금 (cash) |

- 종합잔고 화면은 보조 (계좌유형 "퇴직연금(DC)" 확인, ETF 당일 가격 참고). 채권 평가금액 · 현재가는 종합잔고에서 읽지 않음

### AssetClass (자산군)

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| id | 식별자 | ✅ | |
| name | 문자열 (1 ~ 20자, 중복 불가) | ✅ | |
| builtin | 참 · 거짓 | ✅ | 기본 자산군 여부 (삭제 · 이름 변경 불가) |
| default_risk | `RISK` · `SAFE` | ✅ | 이 자산군을 고르면 적용되는 위험 · 안전 기본값 (R5 B) |
| sort_order | 정수 | ✅ | 표시 순서 |

- 기본 자산군 (Q5 A + R5 B): 국내주식 ETF (위험), 해외주식 ETF (위험), 채권 ETF (안전), 원자재 ETF (위험), 국채 (안전), 예금 (안전), 기타 (위험), 현금 (안전, 고정)
- "현금" 은 예수금 전용 (종목에 지정할 수 없음) (BR-CL-05)

### Classification (종목 분류)

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| code | 문자열 | ✅ | 종목코드 (유일) |
| asset_class_id | AssetClass 참조 | ✅ | "현금" 제외 |
| risk | `RISK` (위험) · `SAFE` (안전) | ✅ | |
| updated_at | 시각 | ✅ | 사용자가 바꾼 시각 |

### EffectiveClassification (적용 분류, 파생)

- 종목 하나에 실제로 적용되는 분류 = 저장된 Classification, 없으면 기본값 (BR-CL-01 · 02)
- 속성: code, asset_class, risk, is_default (기본값이면 참 → 분류 화면에 "기본값" 표시)

### Job (백그라운드 작업)

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| id | 식별자 | ✅ | |
| kind | `COLLECT` · `RECOMMEND` · `CATALOG` | ✅ | |
| status | `RUNNING` · `DONE` · `FAILED` · `CANCELLED` | ✅ | 상태 전이는 BR-JOB-05 |
| stage_message | 문자열 | ✅ | 화면에 보이는 현재 단계 |
| started_at · finished_at | 시각 | started ✅ | |
| timeout_s | 정수 | ✅ | 작업 종류별 제한 시간 (설정) |
| result | 작업 종류별 결과 (U2 · U3 이 정의) | 선택 | DONE 일 때 |
| error | 원인 코드 + 메시지 | 선택 | FAILED · CANCELLED 일 때 |

### Violation (규칙 위반)

| 속성 | 타입 | 설명 |
| --- | --- | --- |
| rule | 규칙 ID (예: `BR-IN-03`) | 어긴 규칙 |
| target | 행 번호 · 열 이름 · 종목코드 · 항목 이름 | 어디서 |
| message | 한국어 문장 | 화면 표시용 (예: "3행: 수량은 0 이상 정수") |

## 3. 화면 · 계산용 뷰 (파생, 저장 안 함)

| 뷰 | 내용 | 사용 |
| --- | --- | --- |
| HoldingsView | snapshot (시각 · 출처), rows: HoldingRow 목록, cash_row, asset_class_rows, total (총 적립금), risk: RiskSummary | 현황 화면 (US-06, US-08), U3 비교, U4 입력 |
| HoldingRow | code, name, kind, quantity, avg_price, price, eval_amount, cost, pnl, return_ratio, weight_ratio, effective classification | 종목 표 |
| AssetClassRow | asset_class, eval_amount 합, weight_ratio | 자산군 표 (US-08-AC1) |
| RiskSummary | risk_amount, risk_ratio, limit_ratio (0.70), exceeded (bool), excess_ratio | 위험자산 표시 · 경고 (US-08-AC2 · AC3) |
| WeightDiff | code, current_ratio, target_ratio, diff_ratio | U3 추천 비교 (US-11-AC2) |

## 4. U3 · U4 가 쓰는 공통 타입 (C1 에 자리만, 상세는 해당 unit Functional Design)

| 타입 | U1 에서 정하는 것 | 상세를 정하는 unit |
| --- | --- | --- |
| DcRules | `risk_limit_ratio = 0.70` 상수, 매수 불가 유형 목록 자리 | U3 |
| 매매 대상 여부 | kind = `DEPOSIT` (정기예금) 은 매매 계획에서 "매매 불가 · 유지" 고정, 현황 · 비중에는 포함 (R9 A) | U4 |
| WeightLine | code, name, kind, weight_ratio, risk | U3 |
| RecommendationRequest | target_risk_ratio (0 ~ 0.70), profile, preferences, free_text | U3 |
| TargetPortfolio | lines: WeightLine 목록, cash_weight_ratio, confirmed_at, origin | U3 |
| RebalancePlan · PlanLine | — | U4 |
