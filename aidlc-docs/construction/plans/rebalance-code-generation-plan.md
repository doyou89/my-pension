# Code Generation 계획 — U4 rebalance

> **이 계획이 U4 rebalance 코드 생성의 유일한 기준 (single source of truth) 이다.** Part 2 는 아래 Step 을 순서대로만 실행하고, 끝난 Step 은 바로 `[x]` 로 표시한다.

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 프로젝트 유형 · 위치 | Greenfield, workspace 루트 `e:\pension_manager`. 다중 unit 모놀리스 → `src/pension_manager/rebalance/`, `tests/rebalance/`. U1 · U3 파일은 그 자리에서 고침 |
| 구현 스토리 | US-15 매도 · 매수 수량 (AC 10), US-16 현금 범위 · 70% 한도 (AC 3), US-17 실행 순서 · 참고용 (AC 4) — AC 17개 |
| 설계 입력 | [functional-design](../rebalance/functional-design/) (BR-PL · PRC · QTY · CASH · LIM · ORD · PFB · PMSG, F1 ~ F3, 검산 예시 5개), [nfr-requirements](../rebalance/nfr-requirements/) (PNFR 18), [nfr-design](../rebalance/nfr-design/) (PNP-01 ~ 14, PLC-01 ~ 04) |
| 의존 unit | U1: 스냅샷 · 분류 · 자산군 저장소 (P4), 모델 (`Holding` · `Snapshot` · `TargetPortfolio` · `WeightLine`), `operating_base`, `effective_classification`, 표시 형식, 웹 골격 · 시계 · 로그. U3: `TargetPortfolioService.current()`, `CatalogService.snapshot()`, `standard_code` |
| 제공 계약 | 없음 (U4 는 마지막 소비자). U2 와 의존 없음 |
| 소유 DB 테이블 | 없음 (계획을 저장하지 않음) |
| 경계 밖 | 주문 · 실시간 시세 · 수수료 · 세금 |

## 2. 코드 위치

```text
src/pension_manager/
├── app.py                                   ← 수정 (U4 조립 · 화면 설치)
├── core/web/static/app.css                  ← 수정 (@media print)
├── recommendation/web/templates/{recommend_result, portfolio}.html  ← 수정 (매매 계획 링크)
└── rebalance/                               ← 새로 만듦
    ├── domain/   constants.py · models.py · planner.py
    ├── services/ plan.py
    └── web/      routes.py · templates/{plan.html, plan_table.html}
tests/rebalance/  domain/ (예시 · 규칙 · 불변 조건 · 성능) · services/ · web/
```

## 3. 실행 Step

### Step 1 — 패키지 · 상수 · 모델
- [x] `rebalance/` 패키지, `domain/constants.py` (단위 · 가격 기준 · 한도 · T+2 · 가격 범위 · 반복 상한, PNP-13)
- [x] `domain/models.py`: `Action` · `PriceSource` · `Unit` · `PlanWarning` 코드 · `PlanLine` · `RebalancePlan` · `PlanUnavailable` · `PlanInput` (domain-entities 2 ~ 5절)

### Step 2 — 계산기 (PLC-01)
- [x] `domain/planner.py`: `plan(PlanInput)` — F2 10단계 (기준 · 대상 줄 · 가격 · 단위 · 목표 금액 · 매도 · 매수 · 현금 범위 (PNP-05) · 묶음 70% 맞춤 (PNP-06) · 실행 순서 · 결과 · 경고), 결정적 순서 (PNP-03), Decimal 반올림 지점 (PNP-02), 예외 없이 결과로 (PNP-04)
- 스토리: US-15 ~ US-17 전체

### Step 3 — 계산기 테스트
- [x] `tests/rebalance/domain/test_examples.py`: FD 검산 예시 1 ~ 5, AC 17개 (규칙 ID · AC ID 이름)
- [x] `test_rules.py`: BR-PL · PRC · QTY · CASH · LIM · ORD · PFB 규칙별 (전량 매도 · 유지 · 정기예금 · 가격 없음 · 매수 불가 · 오래된 잔고 · 계획 없음 사유 4종)
- [x] `test_invariants.py`: 고정 씨앗 300개 이상 불변 조건 7개 + 묶음 70% 맞춤 = 1단위씩 참고 구현 (PNP-06 · 07)
- [x] 성능: 종목 50개 최악 경우 1초 (PNFR-PERF-01), float 미사용 검사

### Step 4 — 서비스 (PLC-02)
- [x] `services/plan.py`: `PlanService.compute(overrides)` — U1 저장소 · U3 서비스 · 시계에서 입력 모음, 가격 입력 검사 (PNP-09), 요약 로그 (PNP-10)
- [x] `tests/rebalance/services/test_plan_service.py`: 가짜 저장소 · U3 서비스 (U3 테스트 픽스처 재사용), NO_TARGET · NO_SNAPSHOT, 가격 고침 · 잘못된 가격, 로그에 금액 · 종목코드 없음

### Step 5 — 화면 (PLC-03)
- [x] `web/routes.py`: `GET /plan` · `GET /plan/table`, `install_rebalance` (메뉴 "매매 계획" 켜기, 템플릿 폴더, 수량 표시 필터)
- [x] `web/templates/plan.html` · `plan_table.html`: frontend-components 의 부품 · 문구 · 도움말 · data-testid
- [x] U1 `app.css` `@media print` (PNP-11), U3 결과 화면 대체 안내 링크 → `/plan`, 목표 포트폴리오 화면 "매매 계획 보기" 링크
- [x] `app.py` 조립

### Step 6 — 화면 테스트
- [x] `tests/rebalance/web/test_plan_pages.py`: 빈 상태 2종, US-15-AC1 화면 (실행 순서 3묶음 · 수량 표시 · 계획 후 예상), AC5 가격 기준, AC8 주문 문구 · 주문 버튼 없음, US-16-AC3 위험자산 두 기준 + 70%, US-17-AC3 · AC4 문구 · 도움말, 가격 고침 조각, 경고 표시, 인쇄 CSS 존재

### Step 7 — 구조 검사 · 문서
- [x] `tests/core/test_architecture.py`: U4 계층 규칙 (도메인 순수, 서비스는 U3 서비스만)
- [x] `aidlc-docs/construction/rebalance/code/code-summary.md` (파일 · 규칙 대응 · AC ↔ 테스트)
- [x] `README.md`: 매매 계획 사용법

### Step 8 — 전체 점검
- [x] `ruff check` · `ruff format --check`, `pytest` 전체 (U1 + U3 + U4), 커버리지 (U4 도메인 90% 이상), 앱을 띄워 `/plan` 확인

## 4. 스토리 추적

| 스토리 | AC | 구현 Step | 테스트 Step | 완료 |
| --- | --- | --- | --- | --- |
| US-15 매도 · 매수 수량 | AC1 ~ AC10 | 1, 2, 4, 5 | 3, 4, 6 | [x] |
| US-16 현금 범위 · 70% | AC1 ~ AC3 | 2, 5 | 3, 6 | [x] |
| US-17 실행 순서 · 참고용 | AC1 ~ AC4 | 2, 5 | 3, 6 | [x] |

- 17 / 17 AC 가 구현 · 테스트 Step 에 배정됨. 전체 8 Step
- 질문 없음 (FD · NFR 단계에서 모두 정해짐)
