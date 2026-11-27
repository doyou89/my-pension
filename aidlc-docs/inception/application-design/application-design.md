# Application Design (통합본) — pension_manager

- 이 문서는 아래 4개 문서를 하나로 합친 통합본이다. 수정은 각 원본 문서에서 하고 통합본을 다시 만든다
  - [components.md](components.md) · [component-methods.md](component-methods.md) · [services.md](services.md) · [component-dependency.md](component-dependency.md)
- 근거: [requirements.md](../requirements/requirements.md), [stories.md](../user-stories/stories.md), [application-design-plan.md](../plans/application-design-plan.md)

## 설계 요약

| 결정 | 내용 | 근거 |
| --- | --- | --- |
| 아키텍처 | 포트 · 어댑터 (Hexagonal): 도메인 (순수 계산 · 검증) ← 서비스 (흐름) ← Web / 어댑터 (삼성증권, LLM (Gemini · Claude), KRX, SQLite, 설정) | Q1 A, NFR-9 |
| 화면 | 서버 렌더링 HTML (FastAPI + Jinja2) + htmx, `127.0.0.1` | Q2 A, NFR-1 · NFR-2 |
| 장시간 작업 | JobRunner 백그라운드 작업 + 1 ~ 2초 상태 조회, 종류별 1개 | Q3 A, NFR-4 · NFR-5a |
| 종목 목록 | InstrumentCatalog 컴포넌트가 KRX 상장 · DC 매수 가능 목록을 로컬 저장, 검증 · 검색은 저장본 사용 | Q4 A, FR-4.7 |
| 목록 갱신 | 잔고 수집 때 로그인 브라우저로 함께 갱신 + "종목 목록 갱신" 버튼 | Q5 B |
| 저장 | SQLite 파일 1개 + 데이터 종류별 Repository | Q6 A |
| 컴포넌트 수 | 도메인 4 (C1 ~ C4), 서비스 8 (C5 ~ C12), Web 1 (C13), 어댑터 5 (C14 ~ C18), 조립 1 (C19), 포트 5 (P1 ~ P5) | |

## Functional Design 으로 넘기는 확인 사항

- 미보유 목표 종목 (예: US-15 의 ETF C) 의 가격 출처 — 스냅샷에 없는 종목의 현재가 (FR-5.2 는 스냅샷 현재가만 사용). 후보: 매수 가능 목록 갱신 때 함께 읽은 가격, 사용자 입력
- 계획 후 위험자산 70% 초과 처리 (US-16-AC2), 로그인 대기 시간, 매수 가능 목록 · KRX 목록의 구체적 출처 (stories.md 확인 사항)
- 재요청 횟수 · 시간 제한 같은 설정 값

---



<!-- 원본: components.md -->
## 컴포넌트 (Components)

- 근거: [application-design-plan.md](../plans/application-design-plan.md) 답변 — Q1 A (포트 · 어댑터), Q2 A (서버 렌더링 HTML + htmx), Q3 A (백그라운드 작업 + 상태 조회), Q4 A (종목 목록 컴포넌트), Q5 B (잔고 수집 때 함께 갱신 + 버튼), Q6 A (SQLite + Repository)
- 상세 비즈니스 규칙 (계산식 · 검증 세부 · 스키마 필드) 은 Functional Design 에서 정한다

### 계층 구조

```text
┌──────────────────────────────────────────────────────────────┐
│ Web (어댑터 · 입력)  C13 WebUI                                 │
├──────────────────────────────────────────────────────────────┤
│ 서비스 (흐름 조율)   C6 ~ C12 + C5 JobRunner                   │
├──────────────────────────────────────────────────────────────┤
│ 도메인 (순수 로직, 외부 의존 없음)  C1 ~ C4                    │
├──────────────────────────────────────────────────────────────┤
│ 포트 (인터페이스)    P1 ~ P5                                   │
├──────────────────────────────────────────────────────────────┤
│ 어댑터 (출력)        C14 ~ C18                                 │
└──────────────────────────────────────────────────────────────┘
조립 (Composition Root)  C19 AppBootstrap — 어댑터를 포트에 연결
```

- 규칙: 도메인은 아무것도 import 하지 않음 (표준 라이브러리 제외). 서비스는 도메인 + 포트만 의존. 어댑터는 포트를 구현. 연결은 C19 에서만

### 도메인 (Domain)

#### C1 DomainModel — 도메인 모델
- **목적**: 모든 컴포넌트가 공유하는 데이터 구조 정의
- **책임**: 잔고 스냅샷 (`Snapshot`, `Holding`, 예수금, 출처, 시각), 종목 (`Instrument`: 코드 · 이름 · 유형), 종목 분류 (`Classification`: 자산군 · 위험/안전), 추천 조건 (`RecommendationRequest`), 추천안 (`RecommendationDraft`: 비중 · 이유 · 요약 · 출처), 목표 포트폴리오 (`TargetPortfolio`), 매매 계획 (`RebalancePlan`, `PlanLine`), 규칙 위반 (`Violation`), 작업 상태 (`Job`)
- **인터페이스**: 불변 값 객체 (dataclass) — 메서드 없음 (계산은 C2 ~ C4)
- **관련 스토리**: 전체

#### C2 PortfolioAnalyzer — 현황 계산
- **목적**: 스냅샷 + 분류로 현황 수치를 계산
- **책임**: 종목별 평가금액 · 평가손익 · 수익률 · 비중, 자산군별 비중, 위험자산 비중 · 한도 초과 여부, 현재 비중 vs 목표 비중 차이
- **인터페이스**: `analyze(...)`, `compare_to_target(...)`
- **관련 스토리**: US-06, US-07, US-08, US-11 (AC2)

#### C3 RuleValidator — 규칙 검증
- **목적**: DC 규칙 · 입력 규칙을 검사해 위반 목록을 돌려줌 (판단만, 저장 · 외부 호출 없음)
- **책임**: 스냅샷 입력 검증 (빈칸, 음수, 숫자 아님), 목표 비중 검증 (합계 100%, 위험자산 ≤ 목표 · 70%, 0 ~ 100%), 매수 가능 종목 여부 (C11 이 넘겨준 목록 기준), 추천 조건 검증 (위험자산 0 ~ 70%)
- **인터페이스**: `validate_snapshot_input(...)`, `validate_weights(...)`, `validate_tradable(...)`, `validate_request(...)`
- **관련 스토리**: US-04, US-05, US-10 (AC2), US-12, US-13, US-14 (AC3)

#### C4 RebalancePlanner — 매매 계획 계산
- **목적**: 스냅샷 + 목표 포트폴리오 + 분류로 매매 계획을 결정적으로 계산
- **책임**: 목표 금액 · 차이, 정수 수량 (매수 내림 · 매도 규칙), 현금 범위 제약, 계획 후 예상 비중 · 위험자산 · 70% 검사, 실행 순서 (매도 → T+2 → 매수, 지금 매수 가능분 구분)
- **인터페이스**: `plan(...)`
- **관련 스토리**: US-15, US-16, US-17

### 서비스 (Services) — 상세 오케스트레이션은 services.md

#### C5 JobRunner — 백그라운드 작업 관리
- **목적**: 오래 걸리는 작업 (수집, LLM 추천, 종목 목록 갱신) 을 백그라운드로 실행하고 상태를 보관
- **책임**: 작업 시작 · 작업 ID 발급, 종류별 동시 1개 제한, 단계 (stage) 메시지 갱신, 시간 제한 · 취소, 결과 · 오류 보관
- **인터페이스**: `start(...)`, `get(...)`, `cancel(...)`
- **관련 스토리**: US-01, US-02 (AC4), US-10 (AC1), US-14 (AC2)

#### C6 CollectionService — 잔고 자동 수집
- **책임**: 수집 작업 흐름 (브라우저 열기 → 로그인 대기 → 잔고 읽기 → 검증 → 스냅샷 저장 → 매수 가능 목록 갱신), 실패 시 저장 안 함 · 실패 항목 안내
- **관련 스토리**: US-01, US-02, US-03 (로그)

#### C7 SnapshotInputService — 수동 입력 · CSV
- **책임**: 직접 입력 · CSV 를 검증해 스냅샷 저장, 견본 CSV 제공
- **관련 스토리**: US-04, US-05

#### C8 HoldingsQueryService — 현황 조회 · 분류
- **책임**: 최근 스냅샷 + 분류 → C2 계산 결과 제공, 종목 분류 조회 · 수정 · 기본값 되돌리기, 자산군 추가 · 삭제 (Functional Design core 에서 구체화)
- **관련 스토리**: US-06, US-07, US-08

#### C9 RecommendationService — LLM 추천
- **책임**: 조건 검증, 추천 작업 흐름 (LLM 호출 → C3 검증 → 위반 시 재요청 최대 2회 → 결과 보관), 180초 시간 제한, LLM 불가 시 대체 안내, 현재 보유와 비교 (C2)
- **관련 스토리**: US-09 (키 상태), US-10, US-11, US-12, US-14

#### C10 TargetPortfolioService — 목표 포트폴리오 편집 · 확정
- **책임**: 추천안 · 직접 입력으로 편집 초안 만들기, 확정 전 검사 (C3), 확정 · 이력 보관, 현재 기준 포트폴리오 조회
- **관련 스토리**: US-13, US-14 (AC1 · AC3)

#### C11 InstrumentCatalogService — 종목 목록
- **책임**: KRX 상장 ETF · 국채 목록과 삼성증권 퇴직연금 매수 가능 목록을 로컬에 저장 · 갱신, 매수 가능 종목 검색, 종목코드 조회, 마지막 갱신 시각
- **관련 스토리**: US-12, US-13 (AC5), US-14 (AC3), US-01 (수집 때 함께 갱신)

#### C12 RebalancePlanService — 매매 계획
- **책임**: 최근 스냅샷 + 현재 기준 포트폴리오 + 분류 → C4 계획, 확정 포트폴리오 없음 안내
- **관련 스토리**: US-15, US-16, US-17

### 웹 (입력 어댑터)

#### C13 WebUI — 화면 · 로컬 HTTP
- **목적**: 사용자가 쓰는 브라우저 화면과 HTTP 엔드포인트 (FastAPI + Jinja2 템플릿 + htmx)
- **책임**: 화면 5개 (현황, 잔고 입력 · CSV, 추천 · 확정, 매매 계획, 설정 · 상태), 작업 진행 상태 조회 (1 ~ 2초 간격), 표시 형식 (원 · %), 도움말 툴팁, 참고용 · 외부 전송 안내 문구, `127.0.0.1` 바인딩
- **관련 스토리**: 전체 (화면이 있는 모든 AC), US-06 (AC1, AC5)

### 포트 (Ports, 인터페이스)

| 포트 | 목적 | 구현 어댑터 | 테스트용 가짜 |
| --- | --- | --- | --- |
| P1 BrokerageCollectorPort | 증권사 웹에서 잔고 · 매수 가능 목록 읽기 | C14 | 저장한 화면 견본 / 고정 데이터 |
| P2 LlmRecommenderPort | 조건 + 매수 가능 종목 시세 정보 → 추천안 (웹 검색은 Claude 어댑터만) | C15 (Gemini · Claude 중 설정으로 선택) | 고정 응답 (정상 · 위반 · 오류 · 시간 초과) |
| P3 InstrumentSourcePort | KRX 상장 종목 목록 받기 | C16 | 고정 목록 |
| P4 Repositories | 스냅샷 · 분류 · 포트폴리오 · 종목 목록 · 작업 저장 | C17 | 메모리 저장소 |
| P5 SettingsPort | API 키 · 경로 · 시간 제한 설정 읽기 | C18 | 고정 설정 |

### 어댑터 (출력)

#### C14 SamsungBrokerageCollector — 삼성증권 수집기
- **목적**: Playwright 로 삼성증권 PC 웹 (보이는 브라우저 창) 을 열고 로그인 후 조회 화면을 읽음
- **책임**: 로그인 대기 (사용자 직접), 퇴직연금 잔고 · 보유 종목 읽기, 퇴직연금 매수 가능 종목 목록 읽기, 조회 화면만 방문, 실패 항목 · 선택자 로그 (계좌번호 · 로그인 정보 제외)
- **하위 요소**: `SelectorConfig` — 모든 화면 선택자를 한 파일에 모음 (NFR-7, US-03)
- **관련 스토리**: US-01, US-02, US-03

#### C15 LLM 추천 어댑터 — GeminiRecommender (기본) · ClaudeRecommender
- **목적**: P2 구현 2개. `PM_LLM_PROVIDER` (`gemini` 기본 · `claude`) 로 하나를 골라 씀. GeminiRecommender = Google GenAI SDK 로 Gemini 무료 등급에 추천 요청 (구조화 출력, 웹 검색 없음). ClaudeRecommender = Anthropic Python SDK 로 Claude 에 추천 요청 (구조화 출력, 첫 시도에 웹 검색 도구). 2026-11-27 NFR Requirements (recommendation) Q1 · Q15 B · C1 B 로 변경 (이전: ClaudeRecommender 하나)
- **책임**: 요청 메시지 구성 (조건 + DC 규칙 + 매수 가능 종목의 공개 시세 정보만, 보유 정보 없음), 재요청 시 위반 내용 전달, 응답을 `RecommendationDraft` 로 변환, 오류 분류 (네트워크 · 키 없음 · 시간 초과 · 형식 오류)
- **관련 스토리**: US-10, US-11, US-12, US-14

#### C16 KrxInstrumentSource — KRX 종목 목록
- **목적**: 공개된 KRX 상장 ETF · 국채 목록을 받아 `Instrument` 목록으로 변환 (출처 세부는 Functional Design)
- **관련 스토리**: US-12 (AC6)

#### C17 SqliteRepositories — SQLite 저장소
- **목적**: P4 구현. SQLite 파일 1개 (작업 공간의 데이터 폴더, 버전 관리 제외)
- **책임**: 스냅샷 (이력 보관), 종목 분류, 목표 포트폴리오 (이력 보관), 종목 목록, 작업 상태 저장 · 조회
- **관련 스토리**: US-01, US-04, US-05, US-07, US-13

#### C18 EnvSettings — 설정
- **목적**: 환경 변수 · 로컬 설정 파일 (버전 관리 제외) 에서 API 키 등 읽기, 키 값 마스킹
- **관련 스토리**: US-09

#### C19 AppBootstrap — 조립 · 실행
- **목적**: 설정을 읽고 어댑터를 만들어 서비스에 주입한 뒤 웹 서버를 `127.0.0.1` 에서 실행 (Composition Root)
- **관련 스토리**: US-06 (AC1), US-09 (AC1)

### 스토리 ↔ 컴포넌트

| 스토리 | 컴포넌트 |
| --- | --- |
| US-01 | C13, C5, C6, C14, C11, C17 |
| US-02 | C13, C5, C6, C14 |
| US-03 | C14 (SelectorConfig), C6 |
| US-04 | C13, C7, C3, C17 |
| US-05 | C13, C7, C3, C17 |
| US-06 | C13, C8, C2, C17, C19 |
| US-07 | C13, C8, C17 |
| US-08 | C13, C8, C2 |
| US-09 | C18, C19, C9, C13 |
| US-10 | C13, C5, C9, C3, C15 |
| US-11 | C13, C9, C2 |
| US-12 | C9, C3, C11, C15, C16 |
| US-13 | C13, C10, C3, C11, C17 |
| US-14 | C13, C9, C10, C5 |
| US-15 | C13, C12, C4, C17 |
| US-16 | C12, C4 |
| US-17 | C13, C12, C4 |

- 모든 컴포넌트가 하나 이상의 스토리에 쓰임 (C1 DomainModel 은 전체 공통)

---

<!-- 원본: component-methods.md -->
## 컴포넌트 메서드 (Component Methods)

- 표기: Python 타입 힌트 스타일 시그니처 (구현 언어 확정은 NFR Requirements, 현재 제안 Python 3.12)
- 메서드의 상위 수준 목적과 입출력만 정의. **계산식 · 검증 세부 · 필드 목록은 Functional Design 에서 정의**
- 공통 타입: `Money = int` (원 단위 정수), `Pct = Decimal` (%, 소수점 둘째 자리 표시), `Code = str` (종목코드)

### C1 DomainModel (주요 타입)

| 타입 | 내용 (개요) |
| --- | --- |
| `Holding` | code, name, quantity, avg_price, price, (읽어 온 값이면) eval_amount · pnl · return_rate |
| `Snapshot` | id, taken_at, source (`AUTO` · `MANUAL` · `CSV`), holdings: list[Holding], cash: Money |
| `Instrument` | code, name, kind (`ETF` · `BOND` · ...), listed: bool, tradable_in_dc: bool |
| `Classification` | code, asset_class: str, risk: `RISK` · `SAFE` |
| `RecommendationRequest` | target_risk_pct, profile (안정형 · 중립형 · 공격형 ...), preferences: str, free_text: str |
| `RecommendationDraft` | lines: list[(code, name, weight_pct, risk, reason)], cash_weight_pct, strategy_summary, sources: list[url], attempt_no |
| `TargetPortfolio` | id, lines: list[(code, name, weight_pct, risk)], cash_weight_pct, reasons, summary, sources, confirmed_at, origin (`LLM` · `MANUAL`) |
| `PlanLine` | code, action (`SELL` · `BUY` · `HOLD`), quantity, amount, step (1 · 2 · 3), buy_now_qty |
| `RebalancePlan` | lines, after_weights, after_risk_pct, remaining_cash, price_basis_at, warnings |
| `Violation` | code (위반 종류), target (종목 · 항목), message |
| `Job` | id, kind (`COLLECT` · `RECOMMEND` · `CATALOG`), status (`RUNNING` · `DONE` · `FAILED` · `CANCELLED`), stage_message, started_at, result_ref, error |

### C2 PortfolioAnalyzer

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `analyze(snapshot: Snapshot, classes: dict[Code, Classification]) -> HoldingsView` | 종목별 · 자산군별 · 위험자산 비중 계산, 70% 초과 여부 | 스냅샷, 분류 → 현황 뷰 (행 목록, 자산군 합계, 총 적립금, 위험자산 %, 초과 여부) |
| `compare_to_target(view: HoldingsView, weights: Mapping[Code, Pct], cash_pct: Pct) -> list[WeightDiff]` | 현재 비중과 목표 비중 차이 | 현황 뷰, 목표 비중 → 종목별 (현재, 목표, 차이 %p) |

### C3 RuleValidator

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `validate_snapshot_input(rows: list[RawHoldingRow], cash: str) -> list[Violation]` | 수동 입력 · CSV 행 검증 | 원시 행 → 위반 목록 (빈 목록 = 통과) |
| `validate_request(req: RecommendationRequest) -> list[Violation]` | 추천 조건 검증 (위험자산 0 ~ 70%) | 조건 → 위반 목록 |
| `validate_weights(lines, cash_pct, classes, target_risk_pct: Pct \| None) -> list[Violation]` | 비중 합계 · 위험자산 한도 · 범위 검사 | 비중 · 분류 → 위반 목록 |
| `validate_tradable(codes: list[Code], catalog: CatalogSnapshot) -> list[Violation]` | KRX 상장 · DC 매수 가능 여부 | 종목코드, 종목 목록 → 위반 목록 |

### C4 RebalancePlanner

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `plan(snapshot: Snapshot, target: TargetPortfolio, classes: dict[Code, Classification], prices: Mapping[Code, Money]) -> RebalancePlan` | 결정적 매매 계획 계산 (정수 수량, 현금 범위, 계획 후 70% 검사, 실행 순서) | 스냅샷 · 목표 · 분류 · 가격 (보유 종목은 스냅샷 현재가, 미보유 목표 종목 가격 출처는 Functional Design) → 계획 (위반 시 warnings 와 계획 미표시 플래그) |

### C5 JobRunner

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `start(kind: JobKind, fn: Callable[[JobContext], Awaitable[Any]], timeout_s: int) -> Job` | 작업 시작 (같은 kind 가 실행 중이면 거부) | 종류, 실행 함수, 시간 제한 → 작업 |
| `get(job_id: str) -> Job` | 진행 상태 조회 (화면이 1 ~ 2초마다 호출) | 작업 ID → 작업 |
| `cancel(job_id: str) -> None` | 작업 취소 (브라우저 닫힘 · 사용자 취소) | 작업 ID |
| `JobContext.report(stage_message: str) -> None` | 작업 안에서 단계 메시지 갱신 | 메시지 |

### C6 CollectionService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `start_collection() -> Job` | 수집 작업 시작 (C5) | → 작업 |
| `run_collection(ctx: JobContext) -> CollectionResult` | 작업 본문: 로그인 대기 → 잔고 읽기 → 검증 → 저장 → 매수 가능 목록 갱신 | → 저장한 스냅샷 ID 또는 실패 항목 |

### C7 SnapshotInputService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `prefill() -> ManualForm` | 최근 스냅샷으로 입력 화면 미리 채움 | → 입력 폼 값 |
| `save_manual(rows: list[RawHoldingRow], cash: str) -> Snapshot \| list[Violation]` | 직접 입력 저장 | 행 · 예수금 → 스냅샷 또는 위반 |
| `parse_csv(file: bytes) -> CsvPreview` | CSV 읽어 미리보기 · 위반 표시 | 파일 → 미리보기 (행, 위반) |
| `save_csv(preview_id: str) -> Snapshot \| list[Violation]` | 미리보기 확인 후 저장 | 미리보기 ID → 스냅샷 또는 위반 |
| `csv_template() -> bytes` | 견본 CSV | → 파일 |

### C8 HoldingsQueryService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `current_view() -> HoldingsView \| None` | 최근 스냅샷 현황 (없으면 None) | → 현황 뷰 |
| `update_classification(code: Code, asset_class: str, risk: Risk) -> Classification` | 종목 분류 수정 · 저장 | 종목 · 자산군 · 구분 → 분류 |
| `list_classifications() -> list[EffectiveClassification]` | 분류 화면 대상 종목 (최근 스냅샷 보유 + 저장된 분류) 과 적용 분류 · 기본값 여부 | → 목록 (Functional Design core 추가) |
| `reset_classification(code: Code) -> EffectiveClassification` | 저장된 분류 삭제 → 기본값으로 | 종목 → 적용 분류 (Functional Design core 추가) |
| `add_asset_class(name: str, default_risk: Risk) -> AssetClass \| list[Violation]` | 사용자 자산군 추가 | 이름 · 기본 위험/안전 → 자산군 또는 위반 (Functional Design core 추가) |
| `delete_asset_class(asset_class_id: int) -> None \| list[Violation]` | 사용자 자산군 삭제 (사용 중이면 거부) | 자산군 ID → 없음 또는 위반 (Functional Design core 추가) |

### C9 RecommendationService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `llm_status() -> LlmStatus` | API 키 설정 여부 (키 값은 노출 안 함) | → 사용 가능 · 키 없음 |
| `start_recommendation(req: RecommendationRequest) -> Job \| list[Violation]` | 조건 검증 후 추천 작업 시작 | 조건 → 작업 또는 위반 |
| `run_recommendation(ctx: JobContext, req: RecommendationRequest) -> RecommendationOutcome` | 작업 본문: LLM 호출 → 검증 → 재요청 (최대 2회) | → 추천안 + 남은 위반, 또는 실패 원인 + 대체 안내 |
| `outcome_view(job_id: str) -> RecommendationView` | 추천안 + 현재 보유와 비교 (C2) | 작업 ID → 화면용 뷰 |

### C10 TargetPortfolioService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `draft_from_recommendation(job_id: str) -> PortfolioDraft` | 추천안으로 편집 초안 생성 | 작업 ID → 초안 |
| `draft_manual() -> PortfolioDraft` | 직접 입력용 빈 초안 (LLM 불가 · 포트폴리오 없음) | → 초안 |
| `recheck(draft: PortfolioDraft) -> DraftCheck` | 수정할 때마다 합계 · 위험자산 · 위반 다시 계산 | 초안 → 합계 · 위험자산 % · 위반 |
| `confirm(draft: PortfolioDraft) -> TargetPortfolio \| list[Violation]` | 확정 전 검사 후 저장 (이전 것은 이력) | 초안 → 확정 포트폴리오 또는 위반 |
| `current() -> TargetPortfolio \| None` | 현재 기준 포트폴리오 | → 포트폴리오 |

### C11 InstrumentCatalogService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `start_refresh() -> Job` | "종목 목록 갱신" 버튼 — KRX 목록 + (로그인 브라우저로) 매수 가능 목록 갱신 작업 | → 작업 |
| `refresh_tradable(codes: list[Code], at: datetime) -> None` | 수집 작업 (C6) 이 읽어 온 매수 가능 목록 저장 | 종목코드 목록, 시각 |
| `refresh_listed(ctx: JobContext) -> int` | KRX 상장 목록 갱신 | → 종목 수 |
| `snapshot() -> CatalogSnapshot` | 검증용 목록 (상장 · 매수 가능, 마지막 갱신 시각) | → 목록 |
| `search_tradable(query: str, limit: int = 20) -> list[Instrument]` | 매수 가능 종목 검색 | 검색어 → 종목 목록 |

### C12 RebalancePlanService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `compute() -> RebalancePlan \| PlanUnavailable` | 최근 스냅샷 + 현재 포트폴리오로 계획 계산 | → 계획 또는 사유 (스냅샷 없음 · 포트폴리오 없음) |

### C13 WebUI (HTTP 엔드포인트 개요)

| 메서드 · 경로 | 목적 | 호출 서비스 |
| --- | --- | --- |
| `GET /` | 현황 화면 | C8 |
| `POST /classifications/{code}` | 분류 수정 | C8 |
| `POST /collect` · `GET /jobs/{id}` | 수집 시작 · 진행 상태 (htmx 조회) | C6, C5 |
| `GET /snapshot/manual` · `POST /snapshot/manual` | 직접 입력 | C7 |
| `GET /snapshot/csv/template` · `POST /snapshot/csv` · `POST /snapshot/csv/{preview_id}/confirm` | CSV | C7 |
| `GET /recommend` · `POST /recommend` · `GET /recommend/{job_id}` | 추천 조건 · 요청 · 결과 | C9 |
| `POST /portfolio/draft` · `POST /portfolio/draft/recheck` · `POST /portfolio/confirm` | 편집 · 확정 | C10 |
| `GET /instruments/search?q=` · `POST /instruments/refresh` | 종목 검색 · 목록 갱신 | C11 |
| `GET /plan` | 매매 계획 | C12 |
| `GET /settings` | LLM 상태 · 목록 갱신 시각 | C9, C11 |

### 포트 (Ports)

| 포트 · 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| P1 `BrokerageCollectorPort.open_login() -> BrokerSession` | 브라우저 창 열고 로그인 화면 표시 | → 세션 |
| P1 `BrokerSession.wait_logged_in(timeout_s: int) -> bool` | 사용자 로그인 완료 대기 | 시간 제한 → 성공 여부 |
| P1 `BrokerSession.read_dc_balance() -> RawBalance` | 퇴직연금 잔고 · 보유 종목 읽기 (실패 시 `ReadFailure(field, selector)`) | → 원시 잔고 |
| P1 `BrokerSession.read_dc_tradable() -> list[Code]` | 퇴직연금 매수 가능 종목 읽기 | → 종목코드 |
| P1 `BrokerSession.close() -> None` | 브라우저 닫기 | |
| P2 `LlmRecommenderPort.open_session(req: RecommendationRequest, rules: DcRules, catalog_lines) -> LlmSession`, `LlmSession.attempt(feedback, progress) -> RawRecommendation` (NFR Design RNP-04) | 추천 요청 (재요청이면 이전 위반 전달). 오류는 `LlmUnavailable(reason)` | 조건 · 규칙 · 위반 → 추천안 |
| P3 `InstrumentSourcePort.fetch_listed() -> list[Instrument]` | KRX 상장 ETF · 국채 목록 | → 종목 목록 |
| P4 `SnapshotRepo.save / latest / list` | 스냅샷 저장 · 최근 · 이력 | |
| P4 `ClassificationRepo.get_all / upsert` | 분류 | |
| P4 `PortfolioRepo.save_confirmed / current / history` | 목표 포트폴리오 | |
| P4 `CatalogRepo.replace_listed / replace_tradable / snapshot / search` | 종목 목록 | |
| P4 `JobRepo.save / get` | 작업 상태 | |
| P5 `SettingsPort.llm_api_key() -> SecretStr \| None` (고른 제공자의 키: `GEMINI_API_KEY` 또는 `ANTHROPIC_API_KEY`), `llm_provider()`, `llm_model()` 외 `data_dir`, `llm_timeout_s`, `login_timeout_s` | 설정 읽기 | |

---

<!-- 원본: services.md -->
## 서비스 (Services)

- 서비스 = 흐름을 조율하는 컴포넌트 (C5 ~ C12). 계산 · 판단은 도메인 (C2 ~ C4) 에 맡기고, 외부 연동은 포트 (P1 ~ P5) 로만 호출
- 오래 걸리는 작업 (수집 · 추천 · 목록 갱신) 은 C5 JobRunner 로 백그라운드 실행, 화면은 `GET /jobs/{id}` 를 1 ~ 2초마다 조회 (Q3 A)
- 시간 제한 · 재요청 횟수 같은 값은 설정 (P5) 으로 두고 Functional Design · NFR Design 에서 확정

### 서비스 목록

| 서비스 | 책임 | 사용하는 도메인 · 포트 | 스토리 |
| --- | --- | --- | --- |
| C5 JobRunner | 백그라운드 작업 실행 · 상태 · 시간 제한 · 종류별 1개 제한 | P4 JobRepo | US-01, US-02, US-10, US-14 |
| C6 CollectionService | 잔고 자동 수집 흐름 | C3, P1, P4, C11 | US-01, US-02, US-03 |
| C7 SnapshotInputService | 수동 입력 · CSV 흐름 | C3, P4 | US-04, US-05 |
| C8 HoldingsQueryService | 현황 조회 · 분류 수정 | C2, P4 | US-06, US-07, US-08 |
| C9 RecommendationService | LLM 추천 · 검증 · 재요청 · 대체 | C2, C3, P2, P5, C11 | US-09 ~ US-12, US-14 |
| C10 TargetPortfolioService | 편집 · 확정 · 이력 | C3, P4, C11 | US-13, US-14 |
| C11 InstrumentCatalogService | 종목 목록 저장 · 갱신 · 검색 | P1, P3, P4 | US-01, US-12, US-13, US-14 |
| C12 RebalancePlanService | 매매 계획 계산 | C4, P4 | US-15 ~ US-17 |

### 오케스트레이션

#### S1 잔고 자동 수집 (C6) — US-01, US-02, US-03

```text
화면 "잔고 수집" → POST /collect → C6.start_collection → C5.start(COLLECT)
  [작업]
  1. report("브라우저에서 직접 로그인해 주세요")       P1.open_login
  2. P1.wait_logged_in(login_timeout)                   실패 → 작업 CANCELLED, 저장 없음 (US-02-AC4)
  3. report("잔고 읽는 중")                              P1.read_dc_balance
       ReadFailure(field) → 작업 FAILED, 실패 항목 · 선택자 로그, 저장 없음 (US-02-AC1~3)
  4. C3.validate_snapshot_input                         위반 → FAILED, 저장 없음
  5. P4.SnapshotRepo.save(source=AUTO)                  (US-01-AC4)
  6. report("매수 가능 종목 목록 갱신 중")               P1.read_dc_tradable → C11.refresh_tradable  (Q5 B)
       실패해도 스냅샷은 유지, 경고만 남김
  7. P1.close
화면: GET /jobs/{id} 조회 → DONE 이면 현황 새로고침, FAILED 면 실패 항목 + 직접 입력 · CSV 버튼
```

#### S2 수동 입력 · CSV (C7) — US-04, US-05

```text
직접 입력: GET /snapshot/manual (C7.prefill) → POST → C3.validate_snapshot_input
           → 위반 있으면 행 표시 · 저장 안 함 / 없으면 SnapshotRepo.save(source=MANUAL)
CSV:      POST /snapshot/csv → C7.parse_csv (C3 검증 포함) → 미리보기 (위반 행 표시)
           → 위반 없을 때만 confirm → SnapshotRepo.save(source=CSV)
```

#### S3 현황 조회 · 분류 (C8) — US-06 ~ US-08

```text
GET / → C8.current_view → SnapshotRepo.latest + ClassificationRepo.get_all (없는 종목은 기본값)
      → C2.analyze → 화면 (종목 표, 자산군 비중, 위험자산 % · 70% 경고, 스냅샷 시각 · 출처)
POST /classifications/{code} → C8.update_classification → 현황 다시 계산
```

#### S4 LLM 추천 (C9) — US-09 ~ US-12, US-14

```text
GET /recommend → C9.llm_status (키 없음 → 요청 버튼 비활성, 직접 입력 안내)
POST /recommend → C3.validate_request (위험자산 0 ~ 70%) → C5.start(RECOMMEND, timeout=llm_timeout)
  [작업]
  catalog = C11.snapshot()
  feedback = []
  for attempt in 1..(1 + 최대 재요청 2):
      report("추천 생성 중 (시도 n)")                  Claude 첫 시도는 "웹 검색 · 추천 생성 중"
      draft = session.attempt(feedback)   # session = P2.open_session(req, DcRules, catalog 시세), 추천 1회에 1번 (RNP-04)   요청에는 조건 + 규칙 + 공개 시세 정보만 (보유 정보 없음)
            LlmUnavailable → 작업 FAILED(원인), 대체 안내 (S6)
      violations = C3.validate_weights(draft) + C3.validate_tradable(draft.codes, catalog)
      if 없음: 결과 보관 → DONE
      feedback = violations
  마지막 draft + violations 보관 → DONE (위반 표시, 확정 불가)
  시간 초과 (전체) → C5 가 작업 FAILED("응답 시간 초과") → 대체 안내 (S6)
GET /recommend/{job_id} → C9.outcome_view → 추천안 + C2.compare_to_target (현재 보유와 차이) + 참고용 문구
```

#### S5 목표 포트폴리오 편집 · 확정 (C10) — US-13

```text
POST /portfolio/draft (추천 작업 ID 또는 직접 입력) → C10.draft_from_recommendation | draft_manual
편집 (비중 수정 · 종목 삭제 · 추가) → 추가 종목은 C11.search_tradable 결과에서만 (US-13-AC5)
   → POST /portfolio/draft/recheck → C10.recheck (합계 · 위험자산 · 위반 즉시 표시)
POST /portfolio/confirm → C3.validate_weights + validate_tradable → 위반 시 거부
   → PortfolioRepo.save_confirmed (이전 것은 이력으로 유지)
```

#### S6 LLM 을 쓸 수 없을 때 (C9 + C10) — US-14

```text
원인 (네트워크 · API 오류 · 키 없음 · 시간 초과) 표시
  C10.current() 있음 → "YYYY-MM-DD 확정 포트폴리오를 계속 사용합니다" + 계획 화면 이동 가능
  C10.current() 없음 → "직접 입력" (C10.draft_manual) → S5 와 같은 검사 · 확정
```

#### S7 매매 계획 (C12) — US-15 ~ US-17

```text
GET /plan → C12.compute
   SnapshotRepo.latest 없음 → "먼저 잔고를 입력하세요"
   C10.current 없음 → "먼저 목표 포트폴리오를 확정하세요" + 추천 화면 버튼 (US-15-AC9)
   C4.plan(snapshot, target, classes, prices) → 계획
       계획 후 위험자산 > 70% → 계획 미표시 + 경고 (US-16-AC2)
화면: 종목별 매도 · 매수 · 유지 · 수량 · 금액 · 순서, 지금 매수 가능분, 계획 후 비중, 가격 기준 시각,
      "주문은 삼성증권에서 직접", "수수료 · 세금 제외 참고용", T+2 도움말
```

#### S8 종목 목록 갱신 (C11) — US-12, US-13

```text
"종목 목록 갱신" 버튼 → POST /instruments/refresh → C11.start_refresh → C5.start(CATALOG)
  [작업] P3.fetch_listed → CatalogRepo.replace_listed
         로그인 브라우저 (P1) 로 read_dc_tradable → CatalogRepo.replace_tradable  (사용자 로그인 필요)
잔고 수집 (S1 단계 6) 때도 매수 가능 목록 함께 갱신
설정 화면에 상장 목록 · 매수 가능 목록의 마지막 갱신 시각 표시
```

### 작업 동시성 규칙 (C5)

| 규칙 | 내용 |
| --- | --- |
| 종류별 1개 | 같은 kind (COLLECT · RECOMMEND · CATALOG) 작업이 RUNNING 이면 새 시작 거부, 진행 중 작업 ID 반환 |
| 브라우저 공유 금지 | COLLECT 와 CATALOG (브라우저 사용) 는 동시에 실행하지 않음 |
| 앱 재시작 | RUNNING 상태로 남은 작업은 시작 시 FAILED("앱 재시작") 로 정리 |

---

<!-- 원본: component-dependency.md -->
## 컴포넌트 의존성 (Component Dependency)

### 의존 규칙

- 의존 방향: Web → 서비스 → 도메인 · 포트 ← 어댑터. 조립 (C19) 만 모든 것을 앎
- 도메인 (C1 ~ C4) 은 다른 컴포넌트에 의존하지 않음 (C2 ~ C4 는 C1 만)
- 서비스는 어댑터 (C14 ~ C18) 를 직접 import 하지 않음 → 테스트 때 포트에 가짜 구현 주입 (NFR-9)

### 의존성 매트릭스

행 = 의존하는 쪽, 열 = 의존받는 쪽. `●` = 직접 의존 (호출 · import)

| ↓ 의존 \ → 대상 | C1 | C2 | C3 | C4 | C5 | C8 | C9 | C10 | C11 | P1 | P2 | P3 | P4 | P5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C2 PortfolioAnalyzer | ● | | | | | | | | | | | | | |
| C3 RuleValidator | ● | | | | | | | | | | | | | |
| C4 RebalancePlanner | ● | | | | | | | | | | | | | |
| C5 JobRunner | ● | | | | | | | | | | | | ● | |
| C6 CollectionService | ● | | ● | | ● | | | | ● | ● | | | ● | ● |
| C7 SnapshotInputService | ● | | ● | | | | | | | | | | ● | |
| C8 HoldingsQueryService | ● | ● | | | | | | | | | | | ● | |
| C9 RecommendationService | ● | ● | ● | | ● | | | | ● | | ● | | ● | ● |
| C10 TargetPortfolioService | ● | | ● | | | | | | ● | | | | ● | |
| C11 InstrumentCatalogService | ● | | | | ● | | | | | ● | | ● | ● | |
| C12 RebalancePlanService | ● | | | ● | | | | ● | | | | | ● | |
| C13 WebUI | ● | | | | ● | ● | ● | ● | ● | | | | | |
| C14 SamsungBrokerageCollector | ● | | | | | | | | | ○ | | | | ● |
| C15 LLM 추천 어댑터 | ● | | | | | | | | | | ○ | | | ● |
| C16 KrxInstrumentSource | ● | | | | | | | | | | | ○ | | |
| C17 SqliteRepositories | ● | | | | | | | | | | | | ○ | ● |
| C18 EnvSettings | | | | | | | | | | | | | | ○ |

- `○` = 포트 구현 (implements)
- C13 은 C6 · C7 · C12 도 호출 (표 폭 때문에 열 생략): C13 → C6, C7, C12 ●
- C12 → C10: 현재 기준 포트폴리오 조회 (`current()`), C10 → C12 의존 없음
- C19 AppBootstrap → 전체 (조립)

### 순환 의존 점검

| 확인 쌍 | 결과 |
| --- | --- |
| C6 ↔ C11 | C6 → C11 (`refresh_tradable`) 만. C11 은 C6 을 모름 → 순환 없음 |
| C9 ↔ C10 | 서로 직접 의존 없음. 추천안 → 초안 변환은 C10 이 C9 의 결과 (작업 결과, P4 JobRepo 에 저장된 것) 를 읽음 → 순환 없음 |
| C12 ↔ C10 | C12 → C10 만 → 순환 없음 |
| 서비스 ↔ C5 | 서비스 → C5 만 (C5 는 실행 함수만 받음) → 순환 없음 |
| 어댑터 ↔ 서비스 | 어댑터는 포트 · C1 만 의존 → 순환 없음 |

- 결론: 순환 의존 없음

### 통신 패턴

| 구간 | 방식 |
| --- | --- |
| 브라우저 ↔ C13 | HTTP (`127.0.0.1`), 서버 렌더링 HTML. 부분 갱신 · 진행 상태는 htmx 요청 (1 ~ 2초 간격 조회) |
| C13 → 서비스 | 같은 프로세스 안의 함수 호출 (async) |
| 서비스 → C5 | 작업 등록 후 즉시 반환 (비동기 백그라운드 태스크). 상태는 P4 JobRepo 에 기록 |
| 서비스 → 도메인 | 동기 함수 호출 (순수 함수, 부작용 없음) |
| C14 → 삼성증권 웹 | Playwright (보이는 브라우저 창), 조회 화면만 |
| C15 → Gemini API (기본) 또는 Claude API | HTTPS (Google GenAI SDK / Anthropic SDK), 구조화 출력, 전체 시간 제한. 웹 검색 도구는 Claude 만 |
| C16 → KRX 목록 출처 | HTTPS (출처 세부는 Functional Design) |
| C17 → SQLite | 로컬 파일 (데이터 폴더, 버전 관리 제외) |

### 데이터 흐름 다이어그램

```mermaid
flowchart LR
    User(["사용자 (브라우저)"])

    subgraph Web["C13 WebUI"]
        UI["화면 · HTTP"]
    end

    subgraph Svc["서비스"]
        JOB["C5 JobRunner"]
        COL["C6 Collection"]
        INP["C7 SnapshotInput"]
        QRY["C8 HoldingsQuery"]
        REC["C9 Recommendation"]
        TGT["C10 TargetPortfolio"]
        CAT["C11 InstrumentCatalog"]
        PLN["C12 RebalancePlan"]
    end

    subgraph Dom["도메인 (순수)"]
        ANA["C2 Analyzer"]
        VAL["C3 RuleValidator"]
        PLA["C4 Planner"]
    end

    subgraph Ext["어댑터 · 외부"]
        SAM["C14 Samsung 수집기"]
        CLA["C15 LLM (Gemini · Claude)"]
        KRX["C16 KRX 목록"]
        DB[("C17 SQLite")]
    end

    User --> UI
    UI --> COL
    UI --> INP
    UI --> QRY
    UI --> REC
    UI --> TGT
    UI --> PLN
    UI --> CAT
    UI -->|"상태 조회"| JOB

    COL --> JOB
    REC --> JOB
    CAT --> JOB

    COL -->|"잔고 · 매수 가능 목록"| SAM
    COL --> VAL
    COL -->|"매수 가능 목록"| CAT
    INP --> VAL
    QRY --> ANA
    REC -->|"조건 + 규칙만"| CLA
    REC --> VAL
    REC --> ANA
    REC -->|"목록 조회"| CAT
    TGT --> VAL
    TGT --> CAT
    PLN --> PLA
    PLN -->|"현재 포트폴리오"| TGT
    CAT --> KRX
    CAT --> SAM

    COL --> DB
    INP --> DB
    QRY --> DB
    TGT --> DB
    CAT --> DB
    PLN --> DB
    JOB --> DB
```

- LLM (Gemini · Claude) 으로 가는 화살표는 "조건 + 규칙 + 공개 시세 정보만" (보유 종목 · 수량 · 금액 · 계좌번호 없음, NFR-3)
- 삼성증권 수집기는 C6 (잔고 수집) 과 C11 (목록 갱신 버튼) 이 사용하며, 동시에 쓰지 않음 (services.md 동시성 규칙)

---
