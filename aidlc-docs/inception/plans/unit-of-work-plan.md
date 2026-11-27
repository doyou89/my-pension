# Unit of Work 계획 (Unit of Work Plan)

- 입력: [requirements.md](../requirements/requirements.md), [stories.md](../user-stories/stories.md), [application-design.md](../application-design/application-design.md), [execution-plan.md](execution-plan.md)
- 배포 모델: 모놀리스 1개 (로컬 웹 앱, 단일 프로세스). unit = 개발 단위 (모듈 묶음), 따로 배포하지 않음
- 산출물: `aidlc-docs/inception/application-design/` 아래 unit-of-work.md, unit-of-work-dependency.md, unit-of-work-story-map.md

## 1. 분해 초안 (Question 1 · 2 답변으로 확정)

| Unit | 이름 | 포함 컴포넌트 | 스토리 | 성격 |
| --- | --- | --- | --- | --- |
| U1 | core — 공통 기반 · 잔고 입력 · 현황 | C1 DomainModel, C2 Analyzer, C3 RuleValidator, 포트 P1 ~ P5 정의, C5 JobRunner, C7 SnapshotInput, C8 HoldingsQuery, C13 WebUI 골격 · 현황 · 입력 화면, C17 SQLite, C18 Settings, C19 Bootstrap | US-04 ~ US-08 | 외부 연동 없음. 다른 unit 이 모두 기대는 기반 |
| U2 | collection — 삼성증권 자동 수집 | C6 CollectionService, C14 Samsung 수집기 (SelectorConfig), 수집 화면 · 진행 상태 | US-01 ~ US-03 | 외부 화면 (실제 로그인) 의존, 위험 가장 큼 |
| U3 | recommendation — LLM 추천 · 종목 목록 · 확정 | C9 Recommendation, C10 TargetPortfolio, C11 InstrumentCatalog, C15 Claude, C16 KRX, 추천 · 확정 · 설정 화면 | US-09 ~ US-14 | 외부 API (Claude · KRX), 검증 · 재요청 |
| U4 | rebalance — 매매 계획 | C4 Planner, C12 RebalancePlanService, 계획 화면 | US-15 ~ US-17 | 순수 계산 중심, 단위 테스트 핵심 |

- 공유 자원: SQLite 파일 1개, 도메인 모델 (C1), JobRunner (C5) → 모두 U1 소유
- U2 의 "매수 가능 목록 갱신" (S1 단계 6) 은 U3 의 C11 을 호출 → U2 가 U3 에 의존 (Question 2 순서에 반영)

## 2. 실행 체크리스트 (PART 2 에서 진행)

- [x] 2.1 질문 답변으로 unit 구성 · 순서 확정
- [x] 2.2 unit-of-work.md 작성: unit 정의 · 책임 · 포함 컴포넌트 · 완료 기준, **코드 구성 전략 (Greenfield)** — 디렉터리 구조, 공유 코드 위치, 테스트 위치
- [x] 2.3 unit-of-work-dependency.md 작성: 의존성 매트릭스, 공유 자원 (DB 테이블 소유), 통신 방식, 순환 의존 점검
- [x] 2.4 unit-of-work-story-map.md 작성: 스토리 17개 → unit 배정, unit 별 Must/Should
- [x] 2.5 검증: 모든 스토리 배정, 순환 의존 없음, 진행 순서가 의존 순서와 맞음 (의존하는 unit 이 뒤)

## 3. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

- **팀 정렬 범주 생략 근거**: 개발자는 사용자 본인 1명 (+ AI) 이라 팀 구조 · 소유 경계 · 협업 질문은 해당 없음 (personas.md P1 · P2 = 같은 사람)

## Question 1 (스토리 그룹화 · 비즈니스 도메인)
unit 을 어떻게 나눌까요?

A) **기능 단위 4개 (권장)** — 위 1절 표 (U1 core, U2 collection, U3 recommendation, U4 rebalance). unit 마다 화면까지 포함해 끝나면 바로 써 볼 수 있음

B) 3개 — U1 core + U4 rebalance 를 합침 (계획 계산이 현황 계산과 같은 잔고 데이터를 쓰므로). 대신 U1 이 커짐

C) 1개 — 전체를 한 unit 으로 (설계 · 코드 stage 를 한 번씩만 진행, 대신 한 번에 다루는 양이 큼)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (의존성 · 진행 순서)
Question 1 에서 A 를 고른 경우, 어떤 순서로 만들까요?

A) **U1 core → U3 recommendation → U4 rebalance → U2 collection (권장)**: 수동 입력 · CSV 로 잔고를 넣어 "현황 → 추천 → 계획" 전체 흐름을 먼저 완성하고, 실제 로그인 · 화면 확인이 필요한 자동 수집은 마지막에. U2 → U3 (매수 가능 목록 갱신) 의존과도 맞음

B) U1 core → U2 collection → U3 recommendation → U4 rebalance (실제 사용 순서). 자동 수집을 먼저 확인하지만, U2 의 매수 가능 목록 갱신은 U3 이 생긴 뒤 연결해야 함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (코드 구성 — Greenfield 다중 unit)
소스 디렉터리를 어떻게 구성할까요? (패키지 이름은 예시)

A) **unit 별 폴더 + 공통은 core (권장)**: `src/pension_manager/core/`, `.../collection/`, `.../recommendation/`, `.../rebalance/` 각 폴더 안에 `domain/ · services/ · adapters/ · web/` 하위 폴더. 테스트는 `tests/{unit}/`. AI-DLC 다중 unit 모놀리스 패턴 (`src/{unit}/`, `tests/{unit}/`) 과 같음

B) 계층별 폴더: `src/pension_manager/domain/ · services/ · adapters/ · web/` 아래에 모든 unit 파일을 섞어 둠. unit 소유는 파일 이름 · 문서로만 구분

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (공유 자원 — 데이터 저장)
SQLite 데이터는 unit 사이에서 어떻게 나눌까요?

A) **DB 파일 1개, 테이블은 unit 별 소유 (권장)**: 각 unit 이 자기 테이블의 생성 · 변경 (스키마 버전) 을 책임지고, 다른 unit 의 테이블은 그 unit 의 Repository 인터페이스로만 읽음

B) DB 파일 1개, 스키마 전체를 U1 core 가 한 곳에서 관리 (단순하지만 U3 · U4 를 만들 때마다 U1 을 고쳐야 함)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (기술적 고려사항 — unit 완료 기준)
unit 하나를 "끝났다" 고 볼 기준은 무엇입니까?

A) **화면까지 동작 + 그 unit 스토리의 AC 테스트 통과 (권장)**: unit 마다 실제로 앱을 켜서 해당 화면을 써 볼 수 있음 (외부 연동은 가짜로 테스트하고 실제 연동은 수동 확인)

B) 백엔드 로직 · 테스트만 통과, 화면은 모든 unit 이 끝난 뒤 한꺼번에

X) Other (please describe after [Answer]: tag below)

[Answer]: A
