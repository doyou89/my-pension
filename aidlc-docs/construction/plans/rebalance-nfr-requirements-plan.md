# NFR Requirements 계획 — U4 rebalance

- 입력: [rebalance functional-design](../rebalance/functional-design/) (Q1 ~ Q12 모두 A), [requirements.md](../../inception/requirements/requirements.md) NFR-5 · 8 · 9 · 10, [core nfr-requirements](../core/nfr-requirements/) (CNFR 37, 앱 공통), [recommendation nfr-requirements](../recommendation/nfr-requirements/)
- 산출물: `aidlc-docs/construction/rebalance/nfr-requirements/` — nfr-requirements.md, tech-stack-decisions.md
- 범위: U4 고유 항목만. 앱 공통 (실행 · 저장 · 로그 · 백업 · 보안 · 품질 도구) 은 CNFR 을 그대로 따름

## 1. 범주별 평가

| 범주 | 해당 여부 | 근거 | 질문 |
| --- | --- | --- | --- |
| 확장성 | **질문 없음** | 사용자 1명, 종목 50개 이하 (NFR-5), 계산은 요청마다 메모리에서 | — |
| 성능 | 해당 | 계획 1초 (NFR-5, US-15-AC7), 가격 고침 뒤 다시 계산 응답 | Q1 |
| 가용성 | **질문 없음** | 외부 호출 없음 (스냅샷 · 확정 포트폴리오 · 종목 목록은 내 PC DB). 인터넷 없이 동작 | — |
| 보안 | **질문 없음** | 새 외부 연결 · 비밀 값 없음. 가격 입력은 서버 검사 (BR-PRC-04), 화면 출력은 자동 이스케이프 (CNFR-SEC-06) | — |
| 기술 스택 | **질문 없음** | 새 라이브러리 불필요 (Decimal · 기존 FastAPI · Jinja2 · htmx) | — |
| 신뢰성 | 해당 | 계산 정확성 · 불변 조건을 어떻게 보증할지, 로그에 무엇을 남길지 | Q2, Q3 |
| 유지보수성 | 해당 (Q2 에 포함) | 거래 단위 · 결제일 · 한도 같은 상수를 한 곳에 | — |
| 사용성 | 해당 | 계획을 주문할 때 옆에 두고 보는 방법 (인쇄 · 내보내기) | Q4 |

## 2. 질문 없이 정하는 것

- **계산 정밀도**: 금액 · 비율은 정밀 값 (Decimal) 으로 계산하고, 원 단위 반올림 (0.5 올림) 은 예상 금액 · 남는 현금 결과에서만 (U1 BR-CALC-09 와 같음). 부동소수점 (float) 은 쓰지 않음
- **가격 입력 범위**: 1 ~ 100,000,000원 정수 (그 밖은 BR-PRC-04 오류)
- **외부 호출 없음**: 계획 계산 · 화면은 인터넷 없이 동작 (스냅샷 · 확정 포트폴리오 · 종목 목록 종가만 사용)
- **새 의존성 없음**, 상수 (거래 단위 · T+2 · 70%) 는 한 곳에 모아 둠

## 3. 실행 체크리스트

- [x] 3.1 질문 답변 반영 · 모호한 답 확인 (Q1 B · Q2 A · Q3 A · Q4 A, 모호한 답 없음)
- [x] 3.2 nfr-requirements.md: U4 NFR (PNFR-*) — 성능 · 신뢰성 (정확성 · 불변 조건) · 유지보수성 · 사용성 · 가용성, 원 NFR 대응
- [x] 3.3 tech-stack-decisions.md: 추가 의존성 없음 확인, 계산 · 테스트 방식 결정
- [x] 3.4 점검: NFR-5 · 8 · 9 · 10 이 들어갔는지, 결정마다 근거 (nfr-requirements.md 6절)

## 4. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요. 권장안은 **굵게** 표시했습니다.

## Question 1 (성능)
매매 계획의 응답 시간 목표를 어떻게 둘까요? (NFR-5 는 "계획 계산 1초 이내, 종목 50개 이하")

A) **화면 전체 (계산 포함) 1초 이내, 새 종목 가격을 고친 뒤 표 조각 다시 받기 0.5초 이내 (종목 50개, 테스트로 확인) (권장)**

B) NFR-5 그대로 계산 1초만 (화면 응답은 따로 정하지 않음)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 2 (신뢰성 — 계산 정확성 보증)
계획 계산이 틀리면 잘못된 주문으로 이어집니다. 예시 숫자 테스트 (AC · 검산 예시 5개) 외에 무엇을 더 할까요?

A) **불변 조건 검사 추가 (권장)**: 고정 씨앗 (seed) 으로 만든 무작위 포트폴리오 수백 개에 대해 항상 맞아야 하는 조건을 검사 — 남는 현금 ≥ 0, 매수 총액 ≤ 현금 + 매도 대금, 매도 수량 ≤ 보유 수량, 계획이 나오면 계좌 전체 위험자산 ≤ 70%, 수량은 거래 단위의 배수 (전량 매도 제외), 같은 입력 → 같은 결과. 새 라이브러리 없이 표준 라이브러리 `random` 으로 (속성 기반 테스트 확장은 미적용)

B) 예시 숫자 테스트와 규칙 ID 별 테스트만

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (신뢰성 — 로그)
계획을 계산할 때 로그에 무엇을 남길까요? (로그는 내 PC 의 `data/logs/` 에만 있음)

A) **요약 1줄만: 계산 시각 · 종목 수 · 매도 · 매수 줄 수 · 경고 코드 · 소요 시간. 금액 · 수량 · 종목코드는 남기지 않음 (권장)**

B) A + 종목별 수량 · 금액 (문제 조사가 쉬움, 로그에 자산 정보가 남음)

C) 로그 없음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (사용성 — 주문할 때 계획 보기)
삼성증권에서 주문할 때 계획을 옆에 두고 보는 방법을 어떻게 할까요?

A) **브라우저 인쇄용 화면 (인쇄 시 메뉴 · 버튼 · 입력 칸을 숨기고 실행 순서 표만 깔끔하게) (권장)**: 종이 · PDF 로 저장 가능. 추가 기능 없이 CSS 만

B) A + "CSV 로 내려받기" (종목 · 구분 · 수량 · 예상 금액 · 순서)

C) 따로 하지 않음 (화면만)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
