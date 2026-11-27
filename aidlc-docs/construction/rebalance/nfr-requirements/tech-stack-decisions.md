# 기술 스택 결정 (Tech Stack Decisions) — U4 rebalance

- 근거: [rebalance-nfr-requirements-plan.md](../../plans/rebalance-nfr-requirements-plan.md) 답변 (Q1 B · Q2 A · Q3 A · Q4 A), [nfr-requirements.md](nfr-requirements.md)
- 앱 공통 스택 (Python 3.13 · uv · FastAPI · Jinja2 · htmx · sqlite3 · pytest · ruff) 은 [core tech-stack-decisions.md](../../core/nfr-requirements/tech-stack-decisions.md) 그대로. **U4 는 새 의존성을 더하지 않음**

## 결정 표

| 영역 | 결정 | 근거 | 검토한 대안 · 제외 이유 |
| --- | --- | --- | --- |
| 계산 수 | 표준 라이브러리 `decimal.Decimal` (내림 = `ROUND_FLOOR`, 원 단위 = `ROUND_HALF_UP`) | PNFR-REL-01, U1 과 같은 방식 | float — 반올림 오차로 결정성 · 원 단위 정확성이 깨질 수 있음 |
| 계산 위치 | `rebalance/domain/` 순수 함수 (`plan(PlanInput) -> RebalancePlan \| PlanUnavailable`) | PNFR-MNT-01, NFR-9 | 서비스 안에서 계산 — DB · 시계 없이 테스트하기 어려움 |
| 저장 | 없음 (계획을 저장하지 않음, 테이블 추가 없음) | FD Q9 A | 계산 기록 저장 — 사용자가 선택하지 않음 |
| 불변 조건 테스트 | 표준 라이브러리 `random.Random(고정 씨앗)` 으로 경우 300개 이상 생성, pytest 매개변수 없이 한 테스트 안에서 반복 | Q2 A, PNFR-REL-03. 속성 기반 테스트 확장은 미적용 (Requirements Analysis) | Hypothesis — 새 의존성, 확장 미적용 결정과 어긋남 |
| 화면 | 기존 FastAPI · Jinja2 · htmx. 가격 고침 = `GET /plan/table` 조각 | FD frontend-components | — |
| 인쇄 | CSS `@media print` 만 (메뉴 · 버튼 · 입력 숨김) | Q4 A, PNFR-USA-01 | PDF 생성 라이브러리 — 새 의존성, 브라우저 인쇄로 충분 |
| 로그 | U1 로그 그대로, 계획 계산 요약 1줄 (금액 · 수량 · 종목코드 없음) | Q3 A, PNFR-REL-05 | 종목별 상세 로그 — 사용자가 선택하지 않음 |
| 성능 확인 | 종목 50개 계산 1초 테스트 (도메인 함수 시간 측정) | Q1 B, PNFR-PERF-01 | 화면 응답 목표 — 사용자가 선택하지 않음 |

## NFR Design 으로 넘기는 것

- 계산 단계 (F2 10단계) 를 함수로 나누는 방식, 반복 (현금 부족 배분 · 70% 맞춤) 의 종료 보장
- 불변 조건 테스트의 무작위 포트폴리오 생성 범위 (종목 수 · 가격 · 수량 · 정기예금 · 현금 · 목표 비중)
- 인쇄용 CSS 범위, U1 · U3 화면 · 메뉴 연결 (메뉴 "매매 계획" 켜기, U3 대체 안내 링크)
