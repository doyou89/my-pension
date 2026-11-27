# 도메인 엔티티 (Domain Entities) — U2 collection

- 근거: [collection-functional-design-plan.md](../../plans/collection-functional-design-plan.md) 답변 (Q1 B · Q2 B · Q3 A · Q4 A · Q5 A · Q6 A · Q7 B · Q8 A · Q9 A · Q10 A), FR-1.1 ~ 1.6, US-01 ~ US-03, U1 FD "자동 수집 값 넣는 규칙", 화면 탐색 (2026-11-26, 계좌잔고 퇴직연금 탭)
- 금액 원 단위 정수, 비율 Decimal. 계좌번호는 다루지 않음 (화면에서 고를 때만 쓰고 저장 · 로그에 남기지 않음)

## 1. 관계

```text
SelectorConfig (화면 주소 · 선택자 · 표 머리 글자, 한 곳)
        │
BrokerSession (P1) ──read_dc_balance()──→ RawBalance ──(변환 BR-READ)──→ Snapshot (U1, 출처 AUTO)
        │                                     │
        └── 실패 → ReadFailure (항목 · 선택자)   └── 검증 실패 → CollectFailure (원인 · 문구)
CollectionResult = 저장한 스냅샷 요약 | CollectFailure
```

## 2. RawBalance (화면에서 읽은 그대로)

| 속성 | 설명 |
| --- | --- |
| account_label | 고른 계좌의 표시 글자에서 계좌유형 부분만 (예: "퇴직연금(DC)") — 계좌번호는 담지 않음 |
| products | RawProduct 목록 (상품 표의 2줄 = 상품 1개) |
| cash_equivalent_total | 요약 표 "현금성자산" (원) |
| total_eval | 요약 표 "총 평가금액" (원) |
| cash_balance | 현금잔고 표의 원화 현금잔고 (없으면 0, DC 는 보통 "조회할 내용이 없습니다") |
| read_at | 읽은 시각 |

### RawProduct

| 속성 | 화면 열 | 예 |
| --- | --- | --- |
| name | 상품명 (괄호 앞) | 견본 미국주식ETF |
| code | 상품명의 괄호 안 상품코드 | A111110 |
| quantity | 수량 | 2,000 |
| cost | 매입원금(원) | 22,500,000 |
| eval_amount | 평가금액 | 21,000,000 |
| return_rate | 단순수익률 | -6.67% |
| pnl | (둘째 줄) 평가손익 | -1,500,000 |

## 3. 종류 판정 (상품코드 모양)

| 모양 | 종류 | 근거 |
| --- | --- | --- |
| `A` + 영문 · 숫자 6자리 (예: A111110, A0033P0) | ETF | 화면 탐색 R8 (DC 계좌는 개별 주식을 담지 않음) |
| `KR` + 영문 · 숫자 10자리 (예: KR1035010A12) | 채권 (국채) | R8 |
| 숫자 6자리 (예: 100001) | 예금 (정기예금) | R8 |
| `A00001` 또는 상품명에 "현금성자산" | 현금성 → 예수금에 더함 | R5 · R6 |
| 그 밖 | 알 수 없음 → 수집 실패 (Q5 A) | |

## 4. 변환 결과 (U1 Holding · Snapshot)

| 종류 | Holding 값 |
| --- | --- |
| ETF | code = 상품코드 (그대로, 예 A111110 — 비교 때 U3 표준 코드로 맞춤), quantity = 수량, price = round(평가금액 ÷ 수량), avg_price = round(매입원금 ÷ 수량), reported_eval_amount = 평가금액, reported_pnl = 평가손익, reported_return = 단순수익률 |
| 채권 · 예금 | quantity = 수량 (액면 원 · 원금), eval_amount_override = 평가금액, cost_override = 매입원금, price · avg_price 비움, reported_* = 화면 값 |
| 현금성 | Holding 아님 → cash 에 더함 |

| Snapshot | 값 |
| --- | --- |
| taken_at | 읽은 시각 |
| source | AUTO (자동 수집) |
| cash | 현금성 상품 평가금액 합 + 원화 현금잔고 |

## 5. CollectFailure (수집 실패)

| 원인 | 뜻 | 화면 문구 예 |
| --- | --- | --- |
| `LOGIN_TIMEOUT` | 로그인 대기 시간 (300초) 안에 "로그인 완료" 를 누르지 않음 | "로그인이 완료되지 않아 수집을 취소했습니다" (US-02-AC4) |
| `BROWSER_CLOSED` | 사용자가 브라우저 창을 닫음 | 같은 문구 |
| `NOT_LOGGED_IN` | "로그인 완료" 를 눌렀지만 잔고 화면이 로그인을 요구함 | "삼성증권 로그인이 확인되지 않았습니다. 로그인한 뒤 다시 누르세요" |
| `NO_DC_ACCOUNT` · `MULTIPLE_DC_ACCOUNTS` | 계좌 선택 칸에 "퇴직연금(DC)" 계좌가 없음 · 2개 이상 | "퇴직연금(DC) 계좌를 찾지 못했습니다" · "퇴직연금(DC) 계좌가 여러 개라 고를 수 없습니다" |
| `READ_FAILED` | 화면 항목을 읽지 못함 (ReadFailure: 항목 이름 · 선택자) | "평균 매입가 항목을 읽지 못했습니다" 처럼 항목 이름 (US-02-AC1) |
| `UNKNOWN_PRODUCT` | 종류를 알 수 없는 상품 | "알 수 없는 상품 종류: {상품명} ({상품코드})" |
| `TOTAL_MISMATCH` | 상품 평가금액 합 ≠ 총 평가금액 | "총 평가금액이 상품 합계와 맞지 않습니다" |
| `INVALID` | 변환한 스냅샷이 U1 입력 검증 (BR-IN) 에 걸림 | 검증 위반 문구 |
| `TIMEOUT` | 수집 전체 시간 (420초) 초과 | "수집 시간이 초과되었습니다" |

- 어떤 원인이든 저장하지 않음 (이전 스냅샷 그대로, US-02-AC2). 화면에는 직접 입력 · CSV 버튼 (US-02-AC3)

## 6. SelectorConfig (한 곳, NFR-7 · US-03)

| 항목 | 내용 |
| --- | --- |
| urls | 시작 (로그인) 화면, 계좌잔고 화면 주소 |
| login_marks | 로그인 확인 표시 (로그아웃 버튼 등) — "로그인 완료" 를 누른 뒤 확인용 |
| account_select · search_button · pension_tab | 계좌 선택 칸, "조회" 버튼, 퇴직연금 탭 |
| product_table · summary_table · cash_table | 표 찾기 (표 설명 · 머리 글자) |
| columns | 열 이름 → 항목 (상품명 · 수량 · 매입원금 · 평가금액 · 단순수익률 · 평가손익) — 못 읽으면 이 항목 이름으로 실패 알림 |
| forbidden_words | 누르지 않는 글자 (주문 · 매수 · 매도 · 매매 · 이체 · 신청 · 변경 · 해지 · 로그아웃) |
