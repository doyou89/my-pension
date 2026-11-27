# Unit of Work — pension_manager

- 근거: [unit-of-work-plan.md](../plans/unit-of-work-plan.md) 답변 (Q1 A, Q2 A, Q3 A, Q4 A, Q5 A), [application-design.md](application-design.md)
- 배포 모델: **모놀리스 1개** (로컬 웹 앱, 단일 Python 프로세스). unit 은 개발 단위 (모듈 묶음) 이며 따로 배포하지 않음
- 진행 순서: **U1 core → U3 recommendation → U4 rebalance → U2 collection** (CONSTRUCTION 의 Functional Design ~ Code Generation 을 이 순서로 unit 마다 반복)

## Unit 목록

| 순서 | Unit | 이름 | 한 줄 설명 |
| --- | --- | --- | --- |
| 1 | U1 | core | 공통 기반 + 잔고 수동 입력 · CSV + 현황 조회 · 분류 |
| 2 | U3 | recommendation | LLM 추천 · 검증 · 재요청, 종목 목록, 목표 포트폴리오 확정 |
| 3 | U4 | rebalance | 매매 계획 계산 · 화면 |
| 4 | U2 | collection | 삼성증권 자동 수집 · 매수 가능 목록 갱신 연결 |

---

## U1 core — 공통 기반 · 잔고 입력 · 현황

- **목적**: 모든 unit 이 기대는 기반 (모델, 포트, 저장소, 작업 관리, 설정, 앱 조립, 화면 골격) 을 만들고, 외부 연동 없이 잔고를 넣고 현황을 보는 기능을 완성
- **책임**
  - 도메인 모델 (C1) 전체, 현황 계산 (C2), 규칙 검증 (C3 — 입력 · 비중 · 매수 가능 · 추천 조건 검증 모두. U3 · U4 가 재사용)
  - 포트 정의 P1 ~ P5 (구현은 각 unit), SQLite 공통 기반 (연결 · 스키마 버전 관리 틀) 과 U1 테이블 저장소 (C17 일부)
  - JobRunner (C5), 설정 (C18, API 키 읽기 · 마스킹 포함), 앱 조립 · 실행 (C19, `127.0.0.1`)
  - 웹 골격 (C13: 레이아웃 · 메뉴 · 표시 형식 · 도움말 툴팁 · 작업 상태 조회 부품), 현황 화면, 직접 입력 · CSV 화면
  - 서비스: C7 SnapshotInput, C8 HoldingsQuery
- **포함 컴포넌트**: C1, C2, C3, C5, C7, C8, C13 (골격 · 현황 · 입력), C17 (공통 · U1 테이블), C18, C19, P1 ~ P5 정의
- **스토리**: US-04, US-05, US-06, US-07, US-08
- **완료 기준**: 앱을 켜서 직접 입력 · CSV 로 잔고를 넣고 현황 (종목 표, 자산군 비중, 위험자산 % · 70% 경고, 도움말) 을 볼 수 있음. US-04 ~ US-08 AC 테스트 통과. C3 · C2 단위 테스트가 브라우저 · 인터넷 없이 통과

## U3 recommendation — LLM 추천 · 종목 목록 · 확정

- **목적**: LLM (기본 Gemini 무료 등급 · 설정으로 Claude, Claude 는 조회 시점 웹 검색 포함) 추천을 받아 매수 가능 종목으로 검증하고, 사용자가 고쳐 확정하는 흐름 완성
- **책임**
  - C11 InstrumentCatalog (KRX 상장 목록 · 매수 가능 목록 저장 · 검색 · 갱신 작업. 매수 가능 목록을 브라우저로 읽는 부분은 U2 에서 연결, 그 전에는 갱신 시각 "없음" 으로 표시하고 Functional Design 에서 정한 대체 출처 사용)
  - C9 Recommendation (조건 검증, 추천 작업, 재요청 최대 2회, 180초, 대체 안내), C10 TargetPortfolio (편집 · 확정 · 이력 · 직접 입력)
  - 어댑터: C15 LLM 추천 어댑터 2개 (Gemini = Google GenAI SDK · 구조화 출력, Claude = Anthropic SDK · 구조화 출력 · 웹 검색 도구. 둘 다 보유 정보 미전송), C16 KRX 목록
  - 화면: 추천 조건 · 결과 · 편집 · 확정, 설정 (LLM 상태 · 목록 갱신 시각)
- **포함 컴포넌트**: C9, C10, C11, C15, C16, C13 (추천 · 확정 · 설정 화면), C17 (U3 테이블)
- **스토리**: US-09, US-10, US-11, US-12, US-13, US-14
- **완료 기준**: API 키를 설정하고 실제로 추천을 1회 받아 수정 · 확정할 수 있음 (수동 확인). LLM 은 가짜 응답 (정상 · 위반 · 오류 · 시간 초과) 으로 US-09 ~ US-14 AC 테스트 통과. LLM 요청 (두 어댑터 모두) 에 보유 정보 · API 키 노출 없음을 테스트로 확인

## U4 rebalance — 매매 계획

- **목적**: 최근 잔고와 확정 포트폴리오로 규칙을 지킨 매도 · 매수 계획을 계산해 보여 줌
- **책임**: C4 RebalancePlanner (정수 수량, 현금 범위, 계획 후 70% 검사, 실행 순서 · 지금 매수 가능분), C12 RebalancePlanService, 계획 화면 (참고용 · 직접 주문 · T+2 도움말 문구)
- **포함 컴포넌트**: C4, C12, C13 (계획 화면)
- **스토리**: US-15, US-16, US-17
- **완료 기준**: 직접 입력한 잔고 + 확정 포트폴리오로 계획 화면이 동작. US-15 ~ US-17 AC 의 예시 숫자 (ETF C 66주, 위험자산 59.80% 등) 를 기대값으로 한 단위 테스트 통과, 종목 50개 1초 이내

## U2 collection — 삼성증권 자동 수집

- **목적**: 사용자가 직접 로그인한 삼성증권 PC 웹에서 DC 잔고와 매수 가능 목록을 읽어 저장
- **책임**: C6 CollectionService (수집 작업 흐름, 실패 시 저장 안 함), C14 Samsung 수집기 (Playwright, 보이는 브라우저 창, 조회 화면만, SelectorConfig 한 파일, 실패 로그), 수집 화면 · 진행 상태, U3 C11 에 매수 가능 목록 전달 (S1 단계 6) 과 "종목 목록 갱신" 버튼의 브라우저 부분 연결 (S8)
- **포함 컴포넌트**: C6, C14, C13 (수집 버튼 · 진행 상태 · 실패 안내)
- **스토리**: US-01, US-02, US-03
- **완료 기준**: 저장해 둔 화면 견본 (HTML) 과 가짜 세션으로 US-01 ~ US-03 AC 테스트 통과. 실제 삼성증권 로그인으로 1회 수집 성공을 수동 확인

---

## 코드 구성 전략 (Greenfield, Q3 A)

AI-DLC 다중 unit 모놀리스 패턴 (`src/{unit}/`, `tests/{unit}/`) 을 따른다. 패키지 이름은 `pension_manager`.

```text
e:\pension_manager\                      ← 작업 공간 루트 (애플리케이션 코드)
├── pyproject.toml                       ← 의존성 · 도구 설정 (NFR Requirements 에서 확정)
├── README.md                            ← 설치 · 실행 · API 키 설정 안내
├── .env.example                         ← 설정 견본 (실제 .env 는 버전 관리 제외)
├── data/                                ← SQLite 파일 · 로그 (버전 관리 제외)
├── src/
│   └── pension_manager/
│       ├── app.py                       ← C19 조립 · 실행 (U1 소유, 각 unit 이 자기 연결 추가)
│       ├── core/                        ← U1
│       │   ├── domain/                  ← C1 모델, C2 Analyzer, C3 RuleValidator
│       │   ├── ports/                   ← P1 ~ P5 인터페이스
│       │   ├── services/                ← C5 JobRunner, C7, C8
│       │   ├── adapters/                ← C17 SQLite 공통 · U1 저장소, C18 Settings
│       │   └── web/                     ← C13 골격 · 공통 템플릿 · 현황 · 입력 화면
│       ├── recommendation/              ← U3
│       │   ├── services/                ← C9, C10, C11
│       │   ├── adapters/                ← C15 Gemini · Claude, C16 KRX, U3 저장소
│       │   └── web/                     ← 추천 · 확정 · 설정 화면
│       ├── rebalance/                   ← U4
│       │   ├── domain/                  ← C4 Planner
│       │   ├── services/                ← C12
│       │   └── web/                     ← 계획 화면
│       └── collection/                  ← U2
│           ├── services/                ← C6
│           ├── adapters/                ← C14 수집기, selectors (SelectorConfig)
│           └── web/                     ← 수집 화면 · 진행 상태
└── tests/
    ├── core/                            ← U1 단위 · 화면 테스트
    ├── recommendation/                  ← U3 (가짜 LLM · 가짜 KRX)
    ├── rebalance/                       ← U4 (AC 예시 숫자 기대값)
    ├── collection/                      ← U2 (저장한 화면 견본, 가짜 세션)
    └── fakes/                           ← 포트 가짜 구현 공용 (메모리 저장소, 고정 설정)
```

| 규칙 | 내용 |
| --- | --- |
| 의존 방향 | unit 폴더 사이 import 는 unit-of-work-dependency.md 의 허용 방향만. 모든 unit 은 `core` 를 import 할 수 있고, `core` 는 다른 unit 을 import 하지 않음 |
| 계층 | 각 unit 안에서 domain ← services ← web / adapters (application-design.md 의존 규칙) |
| 연결 | 어댑터 → 포트 연결은 `app.py` 에서만 |
| 데이터 | DB 파일 1개 (`data/`), 테이블은 unit 별 소유 (unit-of-work-dependency.md) |
| 비밀 | API 키는 환경 변수 또는 `.env` (버전 관리 제외). 소스 · 로그 · DB 에 저장하지 않음 |
