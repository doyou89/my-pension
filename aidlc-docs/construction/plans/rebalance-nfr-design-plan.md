# NFR Design 계획 — U4 rebalance

- 입력: [nfr-requirements.md](../rebalance/nfr-requirements/nfr-requirements.md) (PNFR 18개), [tech-stack-decisions.md](../rebalance/nfr-requirements/tech-stack-decisions.md), [rebalance functional-design](../rebalance/functional-design/), [unit-of-work-dependency.md](../../inception/application-design/unit-of-work-dependency.md), core · recommendation nfr-design (NP · RNP · LC · RLC)
- 산출물: `aidlc-docs/construction/rebalance/nfr-design/` — nfr-design-patterns.md, logical-components.md
- 깊이: minimal. 외부 호출 · 저장 · 작업 (job) 이 없는 순수 계산 unit 이라 인프라 컴포넌트 없음

## 1. 범주별 평가

| 범주 | 해당 여부 | 근거 | 질문 |
| --- | --- | --- | --- |
| 복원력 | **질문 없음** | 외부 호출 · 쓰기 없음. 계산 못 하는 경우는 사유 · 경고로 돌려줌 (PNFR-REL-06) → 패턴만 기록 | — |
| 확장성 | **질문 없음** | 종목 50개 이하, 저장 없음 (PNFR-SCAL-01) | — |
| 성능 | **질문 없음** | 반복 계산의 횟수 상한을 설계로 보장 (아래 2절) | — |
| 보안 | **질문 없음** | 가격 입력 서버 검사 · 자동 이스케이프 (PNFR-SEC-01), 새 비밀 값 없음 | — |
| 논리 컴포넌트 | 해당 | U4 가 U3 의 데이터 (확정 포트폴리오 + 종목 목록 종가 · 매수 가능) 를 받는 길 | Q1 |

## 2. 질문 없이 정하는 것

- **70% 맞춤 반복의 횟수**: FD 는 "1단위씩 더 매도" 지만 국채는 단위가 액면 1,000원이라 수천 번 돌 수 있음 → 같은 결과를 내는 묶음 계산으로 구현: 가장 많이 초과한 종목을 "둘째로 많이 초과한 종목과 같아질 때까지" 또는 "70% 에 필요한 금액만큼" 중 작은 단위 수만큼 한 번에 팔고 반복. 반복 횟수 ≤ 위험 종목 수 × 2 정도. 1단위씩 한 결과와 같은지 테스트로 비교
- **현금 부족 배분의 남는 돈 반복**: 비율로 줄인 뒤 남는 돈은 매수 종목들의 단위 가치 합보다 작으므로 1단위씩 더 사는 반복은 종목 수 안에서 끝남 (상한을 코드에 둠)
- **무작위 불변 조건 테스트 범위**: 종목 0 ~ 12개 (ETF · 국채 · 주식 섞음), 가격 1,000 ~ 200,000원 (국채 9,000 ~ 11,000), 수량 0 ~ 500주 · 액면 0 ~ 20,000,000원, 정기예금 0 ~ 2개, 현금 0 ~ 5,000,000원, 목표 비중 무작위 (합 100, 위험 ≤ 70), 씨앗 고정 · 300개 이상
- **인쇄용 CSS**: U1 `app.css` 에 `@media print` 추가 (메뉴 · 버튼 · 입력 · 도움말 단추 숨김, 표 머리 반복, 페이지 나눔 방지)

## 3. 실행 체크리스트

- [x] 3.1 질문 답변 반영 (Q1 A)
- [x] 3.2 nfr-design-patterns.md: PNFR 마다 패턴 (순수 계산 파이프라인, 정밀 값 · 반올림 지점, 결정적 순서, 묶음 70% 맞춤, 상한 있는 배분, 사유 · 경고 반환, 불변 조건 테스트, 요약 로그, 인쇄용 CSS, 가격 입력 검사)
- [x] 3.3 logical-components.md: PlanCalculator (C4), PlanService (C12), PlanWeb (화면), U1 · U3 연결
- [x] 3.4 점검: PNFR 18개마다 패턴 · 컴포넌트 대응 (nfr-design-patterns.md 6절)

## 4. 질문

`[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요. 권장안은 **굵게** 표시했습니다.

## Question 1 (논리 컴포넌트 — U3 데이터를 받는 길)
unit-of-work-dependency.md 는 "U4 → U3 = 현재 확정 포트폴리오 조회 (`TargetPortfolioService.current()`) 만" 이라고 적었습니다. 그런데 FD (rebalance) 에서 새 종목 가격 (종목 목록 종가 · 기준일) 과 매수 가능 여부 (Q11 A) 도 U3 에서 받아야 합니다. 어떻게 할까요?

A) **U3 의 서비스 2개를 씀: `TargetPortfolioService.current()` + `CatalogService.snapshot()` (종가 · 기준일 · 매수 가능). unit-of-work-dependency.md 의 U4 → U3 줄을 이렇게 고침 (권장)**: U3 저장소에는 직접 닿지 않음 (서비스 경계 유지)

B) U3 `TargetPortfolioService` 에 "계획용 묶음 조회" 메서드를 하나 더 만들어 그것만 씀 (U4 가 아는 U3 서비스는 1개로 유지, U3 코드를 조금 고침)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
