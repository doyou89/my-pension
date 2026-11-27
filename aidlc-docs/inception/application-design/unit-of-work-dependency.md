# Unit 의존성 (Unit of Work Dependency)

- 근거: [unit-of-work.md](unit-of-work.md), [component-dependency.md](component-dependency.md), [unit-of-work-plan.md](../plans/unit-of-work-plan.md) Q2 A · Q4 A

## 의존성 매트릭스

행 = 의존하는 unit, 열 = 의존받는 unit. `●` = 직접 의존 (import · 호출)

| ↓ 의존 \ → 대상 | U1 core | U3 recommendation | U4 rebalance | U2 collection |
| --- | --- | --- | --- | --- |
| U1 core | — | | | |
| U3 recommendation | ● | — | | |
| U4 rebalance | ● | ● | — | |
| U2 collection | ● | ● | | — |

| 의존 | 내용 (무엇을 쓰는지) | 근거 컴포넌트 의존 |
| --- | --- | --- |
| U3 → U1 | 도메인 모델 (C1), C2 비교 (`compare_to_target`), C3 검증, JobRunner (C5), 포트 P2 · P3 · P4 · P5, 웹 골격 · 작업 상태 부품, SQLite 공통 기반 | C9 → C1 · C2 · C3 · C5 · P2 · P4 · P5, C10 → C3 · P4, C11 → C5 · P3 · P4 |
| U4 → U1 | 도메인 모델, 스냅샷 · 분류 저장소 (P4), 웹 골격 | C12 → P4, C4 → C1 |
| U4 → U3 | 현재 확정 포트폴리오 조회 (`TargetPortfolioService.current()`), 종목 목록 종가 · 기준일 · 매수 가능 (`CatalogService.snapshot()`, NFR Design (rebalance) Q1 A) | C12 → C10, C12 → C11 |
| U2 → U1 | 도메인 모델, C3 입력 검증, JobRunner, P1 포트 · P5 설정, 스냅샷 저장소, 웹 골격 | C6 → C1 · C3 · C5 · P1 · P4 · P5 |
| U2 → U3 | 매수 가능 목록 저장 (`InstrumentCatalogService.refresh_tradable()`), "종목 목록 갱신" 작업에 브라우저 읽기 연결 | C6 → C11, C11 → P1 (구현은 U2 의 C14) |

- P1 BrokerageCollectorPort 는 U1 에 정의, 구현 (C14) 은 U2. U3 의 C11 은 P1 포트만 알므로 U3 → U2 의존 없음 (U2 가 만들어지기 전에는 `app.py` 에서 P1 을 "사용 불가" 구현으로 연결)

## 순환 의존 점검

| 쌍 | 결과 |
| --- | --- |
| U1 ↔ 다른 unit | U1 은 아무 unit 도 의존하지 않음 |
| U3 ↔ U4 | U4 → U3 만 |
| U3 ↔ U2 | U2 → U3 만 (U3 은 P1 포트로만 브라우저 사용) |
| U4 ↔ U2 | 서로 의존 없음 |

- 결론: **순환 의존 없음**

## 진행 순서 ↔ 의존 순서

| 순서 | Unit | 의존하는 unit | 앞에서 완료되었는가 |
| --- | --- | --- | --- |
| 1 | U1 core | 없음 | ✅ |
| 2 | U3 recommendation | U1 | ✅ (1) |
| 3 | U4 rebalance | U1, U3 | ✅ (1, 2) |
| 4 | U2 collection | U1, U3 | ✅ (1, 2) |

## 공유 자원

### SQLite 테이블 소유 (Q4 A — DB 파일 1개, 테이블은 unit 별 소유)

| 소유 unit | 테이블 (이름 · 필드는 Functional Design 에서 확정) | 다른 unit 의 접근 |
| --- | --- | --- |
| U1 core | 스냅샷, 스냅샷 보유 종목, 종목 분류, 작업 (jobs), 스키마 버전 | U3 · U4 · U2 는 U1 의 Repository 인터페이스 (P4) 로만 |
| U3 recommendation | 종목 목록 (상장 · 매수 가능, 갱신 시각), 목표 포트폴리오 · 포트폴리오 종목 (이력 포함) | U4 는 `TargetPortfolioService` · `CatalogService` (C11) 로, U2 는 `CatalogService` (C11) 로만 |
| U4 rebalance | 없음 (계획은 저장하지 않고 매번 계산) | — |
| U2 collection | 없음 (스냅샷은 U1, 매수 가능 목록은 U3 을 통해 저장). 실패 로그는 `data/` 로그 파일 | — |

- 스키마 생성 · 변경: 각 unit 이 자기 테이블의 스키마 버전을 관리하고, U1 의 공통 기반이 앱 시작 때 unit 순서대로 적용

### 기타 공유 자원

| 자원 | 소유 | 사용 |
| --- | --- | --- |
| 도메인 모델 (C1) · 규칙 검증 (C3) | U1 | 전 unit |
| JobRunner (C5) | U1 | U3 (RECOMMEND · CATALOG), U2 (COLLECT) |
| 설정 (C18) · API 키 | U1 | U3 (LLM 키: Gemini · Claude), U2 (로그인 대기 시간) |
| 웹 골격 · 공통 템플릿 · 표시 형식 · 도움말 · 작업 상태 부품 | U1 | 전 unit 화면 |
| 브라우저 (Playwright) | U2 | U2 수집, U3 목록 갱신 (P1 경유, 동시 사용 금지) |
| `app.py` 조립 | U1 | 각 unit 이 자기 어댑터 · 서비스 · 라우터 연결 추가 |

## 통신 방식

| 구간 | 방식 |
| --- | --- |
| unit ↔ unit | 같은 프로세스 안 함수 호출 (서비스 공개 메서드 · 포트). 다른 unit 의 내부 모듈 (adapters · domain 내부) 직접 import 금지 |
| 오래 걸리는 작업 | U1 JobRunner 로 백그라운드 실행, 상태는 U1 작업 테이블 |
| 화면 | 각 unit 이 자기 라우터 (FastAPI APIRouter) · 템플릿을 갖고 `app.py` 에서 등록, 공통 레이아웃은 U1 |
