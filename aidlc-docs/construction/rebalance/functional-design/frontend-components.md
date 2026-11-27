# 프런트엔드 컴포넌트 (Frontend Components) — U4 rebalance

- 방식: U1 · U3 와 같음 (서버 렌더링 + htmx 부분 갱신, U1 Layout · 공통 부품 재사용). 메뉴 "매매 계획" 을 켬
- 규칙: [business-rules.md](business-rules.md), 흐름: [business-logic-model.md](business-logic-model.md)

## 1. 화면 계층

```text
Layout (U1) — NavBar: … · 목표 포트폴리오 · 매매 계획 (U4 가 켬) · 설정
└── PlanPage                    GET /plan                       F1
    ├── OrderNotice             "주문은 삼성증권에서 직접 하세요" · "수수료 · 세금 · 보수 제외, 참고용"
    ├── PlanBasis               가격 기준 (스냅샷 시각) · 확정 포트폴리오 (시각 · 출처) · 경고 (오래된 잔고 등)
    ├── PlanUnavailablePanel    (계획이 없을 때) 사유 + 버튼
    └── PlanTable (조각)        GET /plan/table                 F3 — 가격을 고치면 이 조각만 바뀜
        ├── StepSection ①       매도 종목들
        ├── StepSection ②       지금 매수 가능 종목들
        ├── StepSection ③       매도 결제 (T+2 영업일) 후 매수 종목들 + T+2 도움말
        ├── HoldSection         유지 · 매매 불가 (정기예금) · 계산 못 함 (가격 없음 · 매수 불가)
        └── PlanSummary         계획 후 예상 (종목별 금액 · 비중, 현금, 위험자산 운용 · 계좌 전체 + 한도 70%, 정기예금)
```

- 버튼 없이 화면을 열면 바로 계산 (Q12 A). 표는 실행 순서로 묶음

## 2. 부품

| 부품 | props | 동작 · 표시 | 규칙 |
| --- | --- | --- | --- |
| OrderNotice | — | 두 문구를 늘 표시. 주문 버튼 없음 | BR-PMSG-01 · 02 |
| PlanBasis | plan (스냅샷 시각 · 확정 시각 · 출처), warnings | "가격 기준: YYYY-MM-DD HH:mm 잔고", 확정 포트폴리오 링크, STALE · SNAPSHOT_BEFORE_TARGET 경고 (아이콘 + 문구) | BR-PRC-05, BR-PFB-03 |
| PlanUnavailablePanel | reason | NO_TARGET: 안내 + "포트폴리오 추천" · "직접 입력" 버튼. NO_SNAPSHOT: 안내 + "잔고 입력" · "CSV 업로드". NO_OPERATING_ASSETS · RISK_LIMIT: 안내 + "목표 포트폴리오" 링크 | BR-PFB-01 · 02, BR-LIM-04 |
| StepSection | step, lines | 열: 종목명 · 코드 · 구분 (매도 · 매수) · 수량 (20주 · 액면 500,000원) · 가격 · 예상 금액 · 메모. ② · ③ 은 now_qty · later_qty 로 나눠 같은 종목이 두 곳에 나올 수 있음. ③ 제목 옆 T+2 도움말 | BR-ORD-01 · 02, BR-PMSG-03 · 04 |
| PriceInput | line (새 종목) | 가격 칸 (1 이상 정수, 기본값 = 종목 목록 종가), 옆에 "종목 목록 종가 (기준일 YYYY-MM-DD)" 또는 "직접 입력". 바꾸면 300ms 뒤 `GET /plan/table` 로 표 조각을 다시 받음. 잘못된 값이면 칸 옆 오류 | BR-PRC-02 ~ 04 |
| HoldSection | lines | 유지 (수량 0), 정기예금 "매매 불가 · 유지" + 금액, SKIP 줄 (가격을 입력하세요 · 매수 불가 종목) | BR-QTY-04, BR-PL-05, BR-PFB-04 |
| PlanSummary | plan | 종목별 현재 → 계획 후 금액 · 비중 (운용 기준), 현금 (지금 · 계획 후), 위험자산 운용 기준 · 계좌 전체 · 한도 70%, 정기예금 N원 (제외 기준). 70% 를 넘는 값은 경고 색 + 아이콘 | BR-CASH-04, BR-LIM-01, BR-PMSG-05 |

### HelpTooltip 문구 (U4 추가)

| topic | 문구 | 근거 |
| --- | --- | --- |
| SETTLEMENT | "ETF · 국채 매도 대금은 매도일 포함 2영업일 뒤 (T+2) 에 들어옵니다" | US-17-AC4 |
| ROUNDING | "수량은 거래 단위 (ETF 1주, 국채 액면 1,000원) 로 내림합니다. 단위 차이로 남는 돈은 현금으로 둡니다." | BR-QTY |
| LIMIT_BASIS | "DC 위험자산 70% 한도는 정기예금을 포함한 계좌 전체 기준으로 판정합니다. 목표 비중은 정기예금을 뺀 운용 부분 기준입니다." | BR-LIM-01, BR-PL-02 |

## 3. 엔드포인트 (U4)

| 메서드 · 경로 | 화면 · 부품 | 서비스 | 응답 |
| --- | --- | --- | --- |
| `GET /plan` | PlanPage | C12 `compute(overrides={})` | 전체 페이지 |
| `GET /plan/table?price.<code>=<원>` | PlanTable · PlanSummary | C12 `compute(overrides)` | 조각 (상태를 바꾸지 않으므로 GET) |

- U3 의 대체 안내 (BR-FB-02) 링크를 "목표 포트폴리오" 에서 "매매 계획" (`/plan`) 으로 바꿈 (U4 Code Generation 에서)

## 4. data-testid

- `plan-order-notice` · `plan-fee-notice` · `plan-basis-text` · `plan-warning-{code}` · `plan-unavailable-text` · `plan-recommend-button` · `plan-manual-button` · `plan-snapshot-button`
- `plan-step-1` · `plan-step-2` · `plan-step-3` · `plan-row-{step}-{code}` · `plan-qty-{step}-{code}` · `plan-amount-{step}-{code}` · `plan-note-{code}` · `plan-price-{code}-input` · `plan-settlement-help-button`
- `plan-hold-row-{code}` · `plan-locked-row-{code}` · `plan-skip-row-{code}`
- `plan-post-weight-{code}` · `plan-cash-after` · `plan-risk-operating` · `plan-risk-account` · `plan-deposit-total`
