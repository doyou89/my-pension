# 도메인 엔티티 (Domain Entities) — U4 rebalance

- 근거: [rebalance-functional-design-plan.md](../../plans/rebalance-functional-design-plan.md) 답변 (Q1 ~ Q12 모두 A), [requirements.md](../../../inception/requirements/requirements.md) FR-5.1 ~ 5.10, [stories.md](../../../inception/user-stories/stories.md) US-15 ~ US-17, U1 · U3 functional-design
- 표기: 금액은 원 단위 정수 (계산 중에는 정밀 값, 표시 · 결과는 원 단위 반올림), 비중은 백분율 (소수 둘째 자리 표시), 수량은 ETF = 주, 국채 = 액면 원
- 계획은 저장하지 않음 (Q9 A) — 아래는 모두 계산 결과 (파생)

## 1. 관계

```text
Snapshot (U1, 최근 1개) ─┐
TargetPortfolio (U3, 현재 기준) ─┼─→ PlanInput ──(C4 plan)──→ RebalancePlan ──< PlanLine
Classification (U1) ─────┤                                      └── PlanWarning
Instrument 종가 (U3) · 가격 고침 (화면) ─┘                       또는 PlanUnavailable (사유)
```

## 2. PlanInput (계산 입력)

| 속성 | 설명 | 근거 |
| --- | --- | --- |
| snapshot | 최근 스냅샷 (보유 종목 · 예수금 · 시각) | FR-5.1 |
| target | 현재 확정 포트폴리오 (줄: 표준 코드 · 종목명 · 종류 · 목표 비중 · 위험 · 안전, 현금 비중, 확정 시각) | FR-5.1 |
| classifications | 목표에 없는 보유 종목의 위험 · 안전 (U1 적용 분류) | BR-RISK-01 |
| catalog | 종목 목록 (종가 · 기준일 · 매수 가능 여부) | FR-5.2, BR-CAT-07 |
| price_overrides | 화면에서 고친 새 종목 가격 (표준 코드 → 원, 저장 안 함) | Q8 A |
| today | 오늘 (한국 시간) — 오래된 잔고 경고 | Q10 A |

## 3. PlanLine (종목 1줄)

| 속성 | 설명 |
| --- | --- |
| code · name · kind | 표준 코드 · 종목명 · 종류 (ETF · 주식 · 국채 · 예금) |
| action | `SELL` 매도 · `BUY` 매수 · `HOLD` 유지 · `LOCKED` 매매 불가 · 유지 (정기예금) · `SKIP` 계산 못 함 (가격 없음 · 매수 불가) |
| risk | 위험 · 안전 (목표 줄의 구분, 목표에 없으면 U1 적용 분류) |
| unit | `SHARE` (주, 거래 단위 1주) · `FACE_WON` (액면 원, 거래 단위 1,000원) |
| price · price_source | 계산에 쓴 가격과 출처: `SNAPSHOT` (스냅샷 현재가), `UNIT_VALUE` (평가금액 ÷ 수량, 가격 없는 채권), `CATALOG` (종목 목록 종가 + 기준일), `MANUAL` (화면에서 고침) |
| lot_value | 거래 단위 1개의 원화 가치 (ETF = 1주 가격, 국채 = 액면 1,000원 가치) |
| current_qty · current_value | 지금 수량 · 평가금액 |
| target_weight · target_value | 목표 비중 · 목표 금액 (운용 기준 × 비중) |
| quantity · amount | 매도 · 매수 수량과 예상 금액 (원 단위) |
| now_qty · later_qty | 매수 중 지금 현금으로 살 수량 · 매도 결제 후 살 수량 |
| step | 실행 순서: 1 매도 · 2 지금 매수 · 3 결제 후 매수 (매수가 둘로 나뉘면 2 와 3 에 모두 나옴) |
| post_value · post_weight | 계획 후 예상 평가금액 · 운용 기준 비중 |
| notes | 문구 목록 (예: "가용 현금 부족으로 ETF C 를 목표보다 1주 적게 매수", "70% 한도를 위해 1주 더 매도", "가격을 입력하세요", "매수 불가 종목") |

## 4. RebalancePlan (계획)

| 속성 | 설명 |
| --- | --- |
| lines | PlanLine 목록 (정렬: 목표 표 순서 → 목표에 없는 보유 종목 (코드 순) → 정기예금) |
| snapshot_taken_at · target_confirmed_at | 가격 기준 시각 (US-15-AC5) · 확정 시각 |
| operating_base | 운용 기준 금액 = 총 적립금 − 정기예금 (계획 전후 같음) |
| deposit_total | 정기예금 합 (매매 불가 · 유지) |
| cash_now · sell_total · buy_total · cash_after | 지금 현금, 매도 대금 합, 매수 총액, 남는 현금 (= 지금 현금 + 매도 대금 − 매수 총액) |
| cash_target_weight · cash_post_weight | 목표 현금 비중 · 계획 후 현금 비중 (운용 기준) |
| risk_post_operating · risk_post_account | 계획 후 위험자산 비중 — 운용 기준 · 계좌 전체 (정기예금 포함) 기준 (Q2 A: 판정은 계좌 전체) |
| steps | 실행 순서 요약: ① 매도 종목들 → ② 지금 매수 가능 종목들 → ③ 매도 결제 (T+2 영업일) 후 매수 종목들 |
| warnings | PlanWarning 목록 |

### PlanWarning

| 코드 | 뜻 | 근거 |
| --- | --- | --- |
| `STALE_SNAPSHOT` | 스냅샷이 오늘 (한국 시간) 것이 아님 (N일 전) | Q10 A |
| `SNAPSHOT_BEFORE_TARGET` | 스냅샷이 확정 포트폴리오보다 먼저 저장됨 | Q10 A |
| `CASH_SHORT` | 가용 현금이 모자라 목표보다 적게 매수한 종목이 있음 | FR-5.4, US-16-AC1 |
| `LIMIT_ADJUSTED` | 70% 한도를 위해 위험 종목을 더 매도함 | Q5 A |
| `NOT_TRADABLE` | 목표 종목이 지금 매수 가능 목록 · 상장 목록에 없음 → 매수하지 않음 | Q11 A |
| `PRICE_NEEDED` | 새로 살 종목의 가격이 없음 → 그 종목은 계산하지 않음 | Q8 A |

## 5. PlanUnavailable (계획을 보이지 않는 사유)

| 사유 | 화면 | 근거 |
| --- | --- | --- |
| `NO_TARGET` | "먼저 목표 포트폴리오를 확정하세요" + 추천 화면 버튼 | US-15-AC9 |
| `NO_SNAPSHOT` | "먼저 잔고를 입력하세요" + 직접 입력 · CSV 버튼 | (빈 상태) |
| `NO_OPERATING_ASSETS` | 운용 기준 금액이 0 (정기예금만 있음) → "매매할 운용 자산이 없습니다" | (경계) |
| `RISK_LIMIT` | 위험 종목을 모두 더 팔아도 계획 후 위험자산이 70% 초과 → "계획 후 위험자산 xx.xx% > 70% — 목표 포트폴리오를 다시 확정하세요" | FR-5.5, Q5 A |

## 6. 상수

| 이름 | 값 | 근거 |
| --- | --- | --- |
| 국채 거래 단위 | 액면 1,000원 | Q3 A |
| ETF · 주식 거래 단위 | 1주 | FR-5.3 |
| 채권 가격 기준 | 액면 10,000원당 (U1 `price_unit`) | U1 R2-1 |
| 위험자산 한도 | 70% (계좌 전체 기준 판정) | FR-5.5, Q2 A |
| 결제일 | T+2 영업일 | FR-5.6 |
