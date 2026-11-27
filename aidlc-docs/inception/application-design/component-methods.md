# 컴포넌트 메서드 (Component Methods)

- 표기: Python 타입 힌트 스타일 시그니처 (구현 언어 확정은 NFR Requirements, 현재 제안 Python 3.12)
- 메서드의 상위 수준 목적과 입출력만 정의. **계산식 · 검증 세부 · 필드 목록은 Functional Design 에서 정의**
- 공통 타입: `Money = int` (원 단위 정수), `Pct = Decimal` (%, 소수점 둘째 자리 표시), `Code = str` (종목코드)

## C1 DomainModel (주요 타입)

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

## C2 PortfolioAnalyzer

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `analyze(snapshot: Snapshot, classes: dict[Code, Classification]) -> HoldingsView` | 종목별 · 자산군별 · 위험자산 비중 계산, 70% 초과 여부 | 스냅샷, 분류 → 현황 뷰 (행 목록, 자산군 합계, 총 적립금, 위험자산 %, 초과 여부) |
| `compare_to_target(view: HoldingsView, weights: Mapping[Code, Pct], cash_pct: Pct) -> list[WeightDiff]` | 현재 비중과 목표 비중 차이 | 현황 뷰, 목표 비중 → 종목별 (현재, 목표, 차이 %p) |

## C3 RuleValidator

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `validate_snapshot_input(rows: list[RawHoldingRow], cash: str) -> list[Violation]` | 수동 입력 · CSV 행 검증 | 원시 행 → 위반 목록 (빈 목록 = 통과) |
| `validate_request(req: RecommendationRequest) -> list[Violation]` | 추천 조건 검증 (위험자산 0 ~ 70%) | 조건 → 위반 목록 |
| `validate_weights(lines, cash_pct, classes, target_risk_pct: Pct \| None) -> list[Violation]` | 비중 합계 · 위험자산 한도 · 범위 검사 | 비중 · 분류 → 위반 목록 |
| `validate_tradable(codes: list[Code], catalog: CatalogSnapshot) -> list[Violation]` | KRX 상장 · DC 매수 가능 여부 | 종목코드, 종목 목록 → 위반 목록 |

## C4 RebalancePlanner

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `plan(snapshot: Snapshot, target: TargetPortfolio, classes: dict[Code, Classification], prices: Mapping[Code, Money]) -> RebalancePlan` | 결정적 매매 계획 계산 (정수 수량, 현금 범위, 계획 후 70% 검사, 실행 순서) | 스냅샷 · 목표 · 분류 · 가격 (보유 종목은 스냅샷 현재가, 미보유 목표 종목 가격 출처는 Functional Design) → 계획 (위반 시 warnings 와 계획 미표시 플래그) |

## C5 JobRunner

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `start(kind: JobKind, fn: Callable[[JobContext], Awaitable[Any]], timeout_s: int) -> Job` | 작업 시작 (같은 kind 가 실행 중이면 거부) | 종류, 실행 함수, 시간 제한 → 작업 |
| `get(job_id: str) -> Job` | 진행 상태 조회 (화면이 1 ~ 2초마다 호출) | 작업 ID → 작업 |
| `cancel(job_id: str) -> None` | 작업 취소 (브라우저 닫힘 · 사용자 취소) | 작업 ID |
| `JobContext.report(stage_message: str) -> None` | 작업 안에서 단계 메시지 갱신 | 메시지 |

## C6 CollectionService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `start_collection() -> Job` | 수집 작업 시작 (C5) | → 작업 |
| `run_collection(ctx: JobContext) -> CollectionResult` | 작업 본문: 로그인 대기 → 잔고 읽기 → 검증 → 저장 → 매수 가능 목록 갱신 | → 저장한 스냅샷 ID 또는 실패 항목 |

## C7 SnapshotInputService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `prefill() -> ManualForm` | 최근 스냅샷으로 입력 화면 미리 채움 | → 입력 폼 값 |
| `save_manual(rows: list[RawHoldingRow], cash: str) -> Snapshot \| list[Violation]` | 직접 입력 저장 | 행 · 예수금 → 스냅샷 또는 위반 |
| `parse_csv(file: bytes) -> CsvPreview` | CSV 읽어 미리보기 · 위반 표시 | 파일 → 미리보기 (행, 위반) |
| `save_csv(preview_id: str) -> Snapshot \| list[Violation]` | 미리보기 확인 후 저장 | 미리보기 ID → 스냅샷 또는 위반 |
| `csv_template() -> bytes` | 견본 CSV | → 파일 |

## C8 HoldingsQueryService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `current_view() -> HoldingsView \| None` | 최근 스냅샷 현황 (없으면 None) | → 현황 뷰 |
| `update_classification(code: Code, asset_class: str, risk: Risk) -> Classification` | 종목 분류 수정 · 저장 | 종목 · 자산군 · 구분 → 분류 |
| `list_classifications() -> list[EffectiveClassification]` | 분류 화면 대상 종목 (최근 스냅샷 보유 + 저장된 분류) 과 적용 분류 · 기본값 여부 | → 목록 (Functional Design core 추가) |
| `reset_classification(code: Code) -> EffectiveClassification` | 저장된 분류 삭제 → 기본값으로 | 종목 → 적용 분류 (Functional Design core 추가) |
| `add_asset_class(name: str, default_risk: Risk) -> AssetClass \| list[Violation]` | 사용자 자산군 추가 | 이름 · 기본 위험/안전 → 자산군 또는 위반 (Functional Design core 추가) |
| `delete_asset_class(asset_class_id: int) -> None \| list[Violation]` | 사용자 자산군 삭제 (사용 중이면 거부) | 자산군 ID → 없음 또는 위반 (Functional Design core 추가) |

## C9 RecommendationService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `llm_status() -> LlmStatus` | API 키 설정 여부 (키 값은 노출 안 함) | → 사용 가능 · 키 없음 |
| `start_recommendation(req: RecommendationRequest) -> Job \| list[Violation]` | 조건 검증 후 추천 작업 시작 | 조건 → 작업 또는 위반 |
| `run_recommendation(ctx: JobContext, req: RecommendationRequest) -> RecommendationOutcome` | 작업 본문: LLM 호출 → 검증 → 재요청 (최대 2회) | → 추천안 + 남은 위반, 또는 실패 원인 + 대체 안내 |
| `outcome_view(job_id: str) -> RecommendationView` | 추천안 + 현재 보유와 비교 (C2) | 작업 ID → 화면용 뷰 |

## C10 TargetPortfolioService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `draft_from_recommendation(job_id: str) -> PortfolioDraft` | 추천안으로 편집 초안 생성 | 작업 ID → 초안 |
| `draft_manual() -> PortfolioDraft` | 직접 입력용 빈 초안 (LLM 불가 · 포트폴리오 없음) | → 초안 |
| `recheck(draft: PortfolioDraft) -> DraftCheck` | 수정할 때마다 합계 · 위험자산 · 위반 다시 계산 | 초안 → 합계 · 위험자산 % · 위반 |
| `confirm(draft: PortfolioDraft) -> TargetPortfolio \| list[Violation]` | 확정 전 검사 후 저장 (이전 것은 이력) | 초안 → 확정 포트폴리오 또는 위반 |
| `current() -> TargetPortfolio \| None` | 현재 기준 포트폴리오 | → 포트폴리오 |

## C11 InstrumentCatalogService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `start_refresh() -> Job` | "종목 목록 갱신" 버튼 — KRX 목록 + (로그인 브라우저로) 매수 가능 목록 갱신 작업 | → 작업 |
| `refresh_tradable(codes: list[Code], at: datetime) -> None` | 수집 작업 (C6) 이 읽어 온 매수 가능 목록 저장 | 종목코드 목록, 시각 |
| `refresh_listed(ctx: JobContext) -> int` | KRX 상장 목록 갱신 | → 종목 수 |
| `snapshot() -> CatalogSnapshot` | 검증용 목록 (상장 · 매수 가능, 마지막 갱신 시각) | → 목록 |
| `search_tradable(query: str, limit: int = 20) -> list[Instrument]` | 매수 가능 종목 검색 | 검색어 → 종목 목록 |

## C12 RebalancePlanService

| 메서드 | 목적 | 입력 → 출력 |
| --- | --- | --- |
| `compute() -> RebalancePlan \| PlanUnavailable` | 최근 스냅샷 + 현재 포트폴리오로 계획 계산 | → 계획 또는 사유 (스냅샷 없음 · 포트폴리오 없음) |

## C13 WebUI (HTTP 엔드포인트 개요)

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

## 포트 (Ports)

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
