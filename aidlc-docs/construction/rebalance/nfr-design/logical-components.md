# 논리 컴포넌트 (Logical Components) — U4 rebalance

- 근거: [nfr-design-patterns.md](nfr-design-patterns.md) (PNP-01 ~ 14), [components.md](../../../inception/application-design/components.md) (C4 · C12 · C13), core · recommendation logical-components
- 외부 인프라 컴포넌트 없음. 모두 앱 안의 모듈이고, 새 테이블 · 작업 (job) 없음
- `PLC-nn` = U4 논리 컴포넌트

## 1. 목록

| ID | 논리 컴포넌트 | 책임 | 패턴 | 위치 (예정) |
| --- | --- | --- | --- | --- |
| PLC-01 | PlanCalculator (C4) | `plan(PlanInput)` — 10단계 순수 계산, 상한 있는 배분 · 묶음 70% 맞춤, 결과 · 사유 · 경고 | PNP-01 ~ 07, PNP-13 | `rebalance/domain/` (models · constants · planner) |
| PLC-02 | PlanService (C12) | 입력 모으기 (U1 최근 스냅샷 · 분류 · 자산군, U3 확정 포트폴리오 · 종목 목록, 오늘 날짜) → PLC-01 → 요약 로그 | PNP-04, PNP-08, PNP-10, PNP-14 | `rebalance/services/plan.py` |
| PLC-03 | PlanWeb (C13 의 U4 부분) | `GET /plan` (전체) · `GET /plan/table` (가격 고침 조각), 가격 입력 검사, 템플릿 · 인쇄용 CSS, 메뉴 "매매 계획" 켜기 | PNP-09, PNP-11, PNP-12 | `rebalance/web/` |
| PLC-04 | U4 TestSupport | 예시 숫자 테스트 데이터, 무작위 입력 생성기 (고정 씨앗), 1단위씩 70% 맞춤 참고 구현, U1 · U3 가짜 저장소 재사용 | PNP-07 | `tests/rebalance/` |

## 2. 연결

```mermaid
flowchart LR
    W["PLC-03 PlanWeb<br/>/plan · /plan/table"]
    S["PLC-02 PlanService (C12)"]
    P["PLC-01 PlanCalculator (C4)"]
    SN["U1 SnapshotRepository (P4)"]
    CL["U1 Classification · AssetClass (P4)"]
    TP["U3 TargetPortfolioService.current()"]
    CA["U3 CatalogService.snapshot()"]
    CK["U1 Clock (오늘 날짜)"]
    LG["U1 Logging"]

    W --> S
    S --> SN
    S --> CL
    S --> TP
    S --> CA
    S --> CK
    S --> P
    S --> LG
```

- 글로 풀면: 화면이 서비스에 계산을 맡기고, 서비스가 U1 저장소 (스냅샷 · 분류) 와 U3 서비스 2개 (확정 포트폴리오 · 종목 목록) 에서 입력을 모아 계산 함수에 넘김. 계산 함수는 아무것도 import 하지 않는 순수 함수

## 3. U1 · U3 에 더하는 것

| 대상 | 변경 |
| --- | --- |
| U1 `core/web/shell` | 메뉴 "매매 계획" 켜기 (`enable_nav("plan")`) — U4 설치 함수에서 |
| U1 `core/web/static/app.css` | `@media print` 규칙 (PNP-11) |
| U3 결과 화면 대체 안내 (BR-FB-02) | 확정 포트폴리오가 있을 때 링크를 "목표 포트폴리오" → "매매 계획" (`/plan`) |
| U3 목표 포트폴리오 화면 | "매매 계획 보기" 링크 추가 |
| `app.py` | U4 서비스 조립 · 화면 설치 |
| 테스트 계층 검사 | U4 도메인 = 웹 · DB · SDK · U3 서비스 · 어댑터 import 없음. U4 서비스 = U3 어댑터 · 저장소 import 없음 |
| unit-of-work-dependency.md | U4 → U3 줄: `TargetPortfolioService.current()` + `CatalogService.snapshot()` (Q1 A) |
