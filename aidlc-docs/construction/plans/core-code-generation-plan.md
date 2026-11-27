# Code Generation 계획 — U1 core

> **이 계획이 U1 core 코드 생성의 유일한 기준 (single source of truth) 이다.** Part 2 는 아래 Step 을 순서대로만 실행하고, 끝난 Step 은 바로 `[x]` 로 표시한다.

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 프로젝트 유형 · 위치 | Greenfield, workspace 루트 `e:\pension_manager` (aidlc-state.md). 다중 unit 모놀리스 → `src/pension_manager/core/`, `tests/core/` (unit-of-work.md 코드 구성 전략) |
| 구현 스토리 | US-04 직접 입력, US-05 CSV, US-06 종목별 현황, US-07 분류 지정, US-08 자산군 비중 · 위험자산 한도 (AC 18개) |
| 설계 입력 | functional-design (domain-entities · business-rules · business-logic-model · frontend-components, R1 ~ R10 반영본), nfr-requirements (CNFR 37), tech-stack-decisions, nfr-design (NP-01 ~ 23, LC-01 ~ 12) |
| 의존 unit | 없음 (U1 은 기반). U3 · U4 · U2 가 U1 의 모델 · 포트 · Db · JobRunner · 웹 골격을 사용 |
| 제공 계약 (다른 unit 용) | 도메인 모델 (C1), C2 `analyze` · `compare_to_target`, C3 검증 함수 (BR-IN · BR-W), 포트 P1 ~ P5 인터페이스, Db · SchemaMigrator (unit 별 SQL 등록), JobRunner `start/get/cancel`, 웹 레이아웃 · 공통 부품 · 라우터 등록 방식 |
| 소유 DB 테이블 | `schema_version`, `snapshot`, `snapshot_holding`, `asset_class`, `classification`, `job` |
| 경계 밖 | 자동 수집 (U2), 추천 · 종목 목록 · 목표 포트폴리오 (U3), 매매 계획 (U4). 해당 메뉴는 U1 레이아웃에 자리만 (비활성) |
| 미결 결정 영향 | OD-1 · 2 · 4 는 U3 · U4 소관이라 U1 코드에 영향 없음. OD-3 결정 (R10 B) 은 `cost_override` · `eval_amount_override` 로 이미 설계에 반영 |

## 2. 코드 위치

```text
e:\pension_manager\
├── pyproject.toml · uv.lock · .gitignore · .env.example · README.md
├── src/pension_manager/
│   ├── __init__.py · app.py (LC-11 Launcher, create_app)
│   └── core/
│       ├── domain/   models.py · classification.py · analyzer.py · validation.py · formatting.py
│       ├── ports/    repositories.py · settings.py · brokerage.py · llm.py · instruments.py · clock.py
│       ├── services/ jobs.py · snapshot_input.py · csv_parser.py · holdings_query.py
│       ├── adapters/ settings.py · logging_setup.py · db.py · schema.py · sql/core_v1.sql · repositories.py · backup.py
│       └── web/      shell.py · middleware.py · routes.py · templates/*.html · static/{htmx.min.js, app.css}
└── tests/
    ├── fakes/        memory_repos.py · fixed_settings.py · fixed_clock.py
    └── core/         domain/ · services/ · adapters/ · web/ · test_architecture.py · test_launcher.py
```

- `aidlc-docs/` 에는 코드를 두지 않음. 코드 요약 (markdown) 만 `aidlc-docs/construction/core/code/`

## 3. 실행 Step

### Step 1 — 프로젝트 구조 구성 (Greenfield)
- [x] `pyproject.toml`: Python ≥ 3.13, 의존성 (fastapi, uvicorn, jinja2, python-multipart, pydantic-settings, tzdata), 개발 의존성 (pytest, pytest-asyncio, pytest-cov, httpx, ruff), 스크립트 `pension-manager = pension_manager.app:main`, ruff · pytest · coverage 설정
- [x] `.gitignore` (`data/`, `.env`, `.venv/`, `__pycache__/`, `.coverage`), `.env.example` (포트 · 데이터 경로 · 시간 제한 · `ANTHROPIC_API_KEY=` 자리)
- [x] 패키지 디렉터리 · `__init__.py`
- [x] `uv sync` 로 가상 환경 · `uv.lock` 생성 (설치 시점 안정 버전으로 잠금)
- [x] git 저장소 초기화 — **Question 1 답에 따름**
- 근거: tech-stack-decisions, CNFR-SEC-02, CNFR-USE-01

### Step 2 — 도메인 모델 (C1)
- [x] `core/domain/models.py`: `Kind` (ETF · STOCK · BOND · DEPOSIT), `Risk`, `Source`, `Holding` (price · avg_price · eval_amount_override · cost_override · reported_*), `Snapshot`, `AssetClass` (default_risk), `Classification`, `EffectiveClassification`, `Violation`, `Job` · `JobKind` · `JobStatus`, 뷰 (`HoldingsView`, `HoldingRow`, `AssetClassRow`, `RiskSummary`, `WeightDiff`), U3 · U4 용 공통 타입 자리 (`DcRules`, `WeightLine`, `RecommendationRequest`, `TargetPortfolio`)
- [x] 파생 값: `price_unit`, `eval_amount`, `cost`, `pnl`, `return_ratio`, `unit_value` (BR-CALC-01 ~ 04, int · Decimal)
- 스토리: US-04 ~ US-08 공통

### Step 3 — 분류 규칙 (C1 · C8 도메인 부분)
- [x] `core/domain/classification.py`: 기본 자산군 8개 정의 (BR-CL-10), 종류 → 기본 자산군 (BR-CL-02), 적용 분류 계산 (저장값 또는 기본값, BR-CL-01 · 04), 자산군 변경 시 위험 · 안전 기본값 (BR-CL-10), 현금 고정 (BR-CL-05), 자산군 이름 검증 (BR-CL-06)
- 스토리: US-07 (AC1 · AC2), US-08

### Step 4 — 입력 · 비중 검증 (C3)
- [x] `core/domain/validation.py`: `validate_snapshot_input` (BR-IN-01 ~ 11, 행 정리 · 쉼표 · 대문자 · 0 수량 제외 · 중복 · 종류별 필수 · 직접 입력 허용 범위), `validate_weights` · `validate_tradable` · `validate_request` (BR-W-01 ~ 05, U3 용)
- 스토리: US-04 (AC3), US-05 (AC3), (U3 용 BR-W)

### Step 5 — 현황 계산 · 표시 형식 (C2)
- [x] `core/domain/analyzer.py`: `analyze` (BR-CALC-01 ~ 09, BR-RISK-01 ~ 04), `compare_to_target` (U3 용)
- [x] `core/domain/formatting.py`: 금액 · % · %p · 시각 · 출처 표시 (BR-FMT-01 ~ 06)
- 스토리: US-06 (AC2 · AC5), US-08 (AC1 ~ AC4)

### Step 6 — 비즈니스 로직 단위 테스트
- [x] `tests/core/domain/`: 모델 파생 값 (예시 3 국고채 14,110,000 · 17,000,000 · −17.00%, 예금), 분류 기본값 · 변경, 검증 규칙별 (BR-IN 11개 · BR-W 5개), 현황 계산 (US-06-AC2 예시 1, US-08-AC1 ~ AC3 예시 2 · 경계값 70.00%), 표시 형식
- 테스트 이름 · docstring 에 AC · BR ID (CNFR-MAINT-04)
- 스토리: US-04-AC2 · AC3, US-05-AC3, US-06-AC2 · AC5, US-07-AC1, US-08-AC1 ~ AC4

### Step 7 — 비즈니스 로직 요약
- [x] `aidlc-docs/construction/core/code/business-logic-summary.md` (모듈 · 함수 · 규칙 ID 대응)

### Step 8 — 포트 (P1 ~ P5)
- [x] `core/ports/`: 저장소 프로토콜 (Snapshot · Classification · AssetClass · Job), 설정 · 시계 프로토콜, P1 브라우저 · P2 LLM · P3 종목 목록 인터페이스 (U2 · U3 가 구현, U1 은 정의만)
- 근거: NFR-9, component-methods 포트 표

### Step 9 — 설정 · 로그 어댑터 (LC-01, LC-08)
- [x] `core/adapters/settings.py`: pydantic-settings, `SecretStr`, 데이터 경로 · 포트 · 시간 제한 기본값
- [x] `core/adapters/logging_setup.py`: 콘솔 + 날짜별 파일 14개, 가림 필터 (비밀 값 · 계좌번호 형태)
- 근거: CNFR-SEC-05, CNFR-LOG-01 ~ 04, NP-13 · NP-21

### Step 10 — DB · 스키마 · 마이그레이션 스크립트 (LC-02, LC-04, LC-06)
- [x] `core/adapters/db.py`: 연결 열기 (WAL · busy_timeout 5초 · 외래 키), 트랜잭션 컨텍스트, 무결성 검사
- [x] `core/adapters/schema.py` + `sql/core_v1.sql`: `schema_version`, U1 테이블 6개, 색인 `(taken_at, id)`, 기본 자산군 8개 넣기. unit 별 스크립트 등록 방식 (U3 · U4 · U2 가 추가)
- 근거: NP-01 · 02 · 03 · 07 · 23, CNFR-MAINT-06, CNFR-SEC-03

### Step 11 — Repository · 백업 (LC-03, LC-05)
- [x] `core/adapters/repositories.py`: Snapshot (저장 = 트랜잭션 1개, 최근 · 이력 목록), Classification (조회 · 저장 · 삭제), AssetClass (목록 · 추가 · 삭제 · 사용 중 확인), Job (저장 · 조회 · RUNNING 정리 · 20개 보관). 매개변수 SQL 만
- [x] `core/adapters/backup.py`: 하루 1회 온라인 백업 → 무결성 검사 → 확정, 7개 보관
- 스토리: US-04 · US-05 (저장), US-06 (조회 · 이력), US-07 (분류)

### Step 12 — Repository 계층 단위 테스트
- [x] `tests/core/adapters/`: 임시 폴더 SQLite 로 저장 · 조회 왕복, 저장 중 오류 시 일부 행 없음 (CNFR-REL-05), 최근 스냅샷 규칙 (BR-HIST-02), 스키마 적용 (빈 DB · 재실행), 금지 열 이름 검사 (NP-14), 백업 생성 · 7개 보관 · 무결성, 설정 마스킹 · 로그 가림
- 근거: CNFR-REL-02 · 03 · 05, CNFR-SEC-03 · 05, CNFR-LOG-03

### Step 13 — Repository 계층 요약
- [x] `aidlc-docs/construction/core/code/repository-summary.md` (테이블 · 열 · 색인 · 스키마 버전)

### Step 14 — 서비스 (C5, C7, C8)
- [x] `core/services/jobs.py` (LC-07 JobRunner): asyncio 작업, 전체 시간 제한, 종류별 · 브라우저 작업 잠금, 상태 DB 기록, 시작 시 RUNNING 정리 (BR-JOB-01 ~ 07)
- [x] `core/services/csv_parser.py`: 인코딩 판별 · 머리글 · CASH 행 · 빈 행 · 크기 제한 · 행 번호 (BR-CSV-01 ~ 07)
- [x] `core/services/snapshot_input.py` (C7): `prefill`, `save_manual`, `parse_csv` (미리보기 보관), `save_csv`, `csv_template` (BR-CSV-07, BR-HIST-04)
- [x] `core/services/holdings_query.py` (C8): `current_view`, `snapshot_history`, `list_classifications`, `update_classification`, `reset_classification`, `add_asset_class`, `delete_asset_class`
- 스토리: US-04 (AC1 · AC3), US-05 (AC1 ~ AC3), US-06 (AC3 · AC4), US-07 (AC2), US-08

### Step 15 — 서비스 단위 테스트
- [x] `tests/core/services/` (가짜 저장소 · 고정 시계): 직접 입력 저장 · 미리 채움 · 위반 시 저장 안 함, CSV (UTF-8 BOM · UTF-8 · CP949, 필수 열 누락, CASH 행, 위반 행, 500행 2초), 분류 수정 · 되돌리기 · 자산군 추가 · 삭제 거부, 작업 (중복 시작 · 브라우저 작업 상호 배제 · 시간 초과 · 취소 · 재시작 정리)
- 스토리: US-04-AC1 · AC3, US-05-AC1 ~ AC3, US-07-AC2, (BR-JOB)

### Step 16 — 웹 골격 · 미들웨어 (LC-09, LC-10)
- [x] `core/web/shell.py`: FastAPI 앱 생성, 템플릿 (자동 이스케이프), 정적 파일, 전역 오류 처리 (CNFR-REL-06), DB 손상 안내 화면, 라우터 등록 방식 (다른 unit 용)
- [x] `core/web/middleware.py`: Origin · Referer 검사 (POST 403, NP-12)
- [x] `templates/base.html` (메뉴: 현황 · 잔고 입력 · 종목 분류 + U3 · U4 · 설정 자리 비활성, 작업 상태 패널 자리), 공통 부품 매크로 (금액 · % · 도움말 툴팁 · 위반 목록 · 출처 표시), `static/app.css` (접근성: 포커스 표시 · 경고 아이콘 + 문구), `static/htmx.min.js` — **Question 2 답에 따름**
- 근거: NP-06 · 12 · 15 · 19 · 20, CNFR-USE-05 · 06

### Step 17 — 화면 · API 계층 (C13, frontend-components)
- [x] `core/web/routes.py` + 템플릿: `GET /` 현황 (SnapshotHeader · EmptyState · HoldingsTable · AssetClassTable · RiskSummaryCard), `GET/POST /snapshot/manual` (행 추가 · 삭제 htmx, 종류별 평가금액 · 매입금액 칸 활성), `GET /snapshot/csv` · `/template` · `POST /snapshot/csv` · `/{preview_id}/confirm`, `GET /classifications` · `POST /classifications/{code}` · `/reset`, `POST /asset-classes` · `/{id}/delete`, `GET /jobs/{id}`
- [x] 모든 상호작용 요소에 `data-testid` (`{component}-{element-role}`, 예: `manual-entry-save-button`)
- [x] 도움말 문구 RISK_SAFE · RISK_RATIO · EVAL_OVERRIDE · CASH_EQUIV
- 스토리: US-04 ~ US-08 전체 (화면 AC)

### Step 18 — 화면 · API 단위 테스트
- [x] `tests/core/web/` (TestClient + 임시 DB): 현황 (US-06-AC2 · AC3 · AC4 · AC5, US-08-AC1 ~ AC4 문구 · 경고), 직접 입력 (US-04-AC1 ~ AC3), CSV (US-05-AC1 ~ AC3), 분류 (US-07-AC1 ~ AC3), Origin 다른 POST 403, 종목명 `<script>` 이스케이프, 오류 페이지에 내부 정보 없음, `data-testid` 존재
- 스토리: US-04 ~ US-08 (AC 18개 중 화면 쪽)

### Step 19 — 화면 · API 요약
- [x] `aidlc-docs/construction/core/code/web-summary.md` (엔드포인트 · 템플릿 · 부품 · data-testid 목록)

### Step 20 — 실행기 · 조립 (LC-11, C19)
- [x] `app.py`: `create_app` (설정 → 로그 → 무결성 검사 → 스키마 → 백업 → 작업 정리 → 라우터), `main` (127.0.0.1 바인딩, 기본 포트 8765 → 사용 중이면 빈 포트, 주소 출력, 브라우저 열기)
- [x] `tests/core/test_launcher.py`: 바인딩 주소가 127.0.0.1 (US-06-AC1), 포트 점유 시 다른 포트, 손상 DB 로 시작 시 안내 화면 · 백업 안 함, 시작 5초 이내
- 스토리: US-06-AC1 · 근거: CNFR-SEC-01, CNFR-USE-01 · 02, CNFR-PERF-03, NP-03 · 18

### Step 21 — 아키텍처 검사 테스트 · 테스트 지원
- [x] `tests/fakes/` (메모리 저장소 · 고정 설정 · 고정 시계), `tests/conftest.py` (임시 DB · TestClient 픽스처)
- [x] `tests/core/test_architecture.py`: `core/domain` 이 fastapi · sqlite3 · jinja2 · pydantic_settings 를 import 하지 않음, `core` 가 다른 unit 패키지를 import 하지 않음 (NP-17)
- 근거: CNFR-MAINT-01 · 02

### Step 22 — 문서
- [x] `README.md`: 요구 환경, 설치 (`uv sync`), 실행 (`uv run pension-manager`), `.env` 설정, 데이터 위치 · 암호화 없음 전제 (CNFR-SEC-04), 백업 복구 절차 (CNFR-REL-04), 테스트 · 검사 명령, CSV 형식
- [x] `aidlc-docs/construction/core/code/README.md` (코드 요약 목차 · 스토리 ↔ 파일 · 테스트 대응표)

### Step 23 — 배포 산출물 · 검사 실행
- [x] 실행 진입점 확인 (`uv run pension-manager --help` 또는 시작 · 종료 확인)
- [x] `uv run ruff check` · `uv run ruff format --check` · `uv run pytest --cov` 실행, 결과 (통과 · 실패 수, 커버리지) 를 코드 요약에 기록 (정식 테스트 보고는 Build and Test)
- 근거: CNFR-MAINT-03 · 05, 로컬 실행이라 패키지 배포 · 컨테이너 없음

## 4. 스토리 · AC ↔ Step 추적

| AC | 구현 Step | 테스트 Step |
| --- | --- | --- |
| US-04-AC1 | 14 (prefill · save_manual), 17 | 15, 18 |
| US-04-AC2 | 2 (eval_amount) | 6 |
| US-04-AC3 | 4, 14, 17 | 6, 15, 18 |
| US-05-AC1 | 14 (csv_template), 17 | 15, 18 |
| US-05-AC2 | 14 (parse · save_csv), 17 | 15, 18 |
| US-05-AC3 | 4, 14 (csv_parser), 17 | 6, 15, 18 |
| US-06-AC1 | 20 | 20 |
| US-06-AC2 | 2, 5, 17 | 6, 18 |
| US-06-AC3 | 5 (formatting), 17 | 18 |
| US-06-AC4 | 14 (current_view None), 17 | 18 |
| US-06-AC5 | 5, 17 | 6, 18 |
| US-07-AC1 | 3, 17 | 6, 18 |
| US-07-AC2 | 3, 11, 14, 17 | 12, 15, 18 |
| US-07-AC3 | 16 (도움말), 17 | 18 |
| US-08-AC1 | 5, 17 | 6, 18 |
| US-08-AC2 | 5, 17 | 6, 18 |
| US-08-AC3 | 5 | 6 |
| US-08-AC4 | 16 (도움말), 17 | 18 |

- 18 / 18 AC 가 구현 · 테스트 Step 에 배정됨. 전체 23 Step

## 5. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 계획 승인과 함께 알려 주세요.

## Question 1
작업 공간에 git 저장소를 만들까요? (작업 공간은 아직 git 저장소가 아님)

A) **만든다 (권장)**: `git init` + `.gitignore` (data/ · .env · .venv/ 제외). 커밋은 하지 않음 (커밋은 요청할 때만)

B) 만들지 않는다

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2
화면 부분 갱신 라이브러리 htmx 를 어떻게 넣을까요? (인터넷 없이 동작하도록 앱에 파일로 포함 — CNFR-USE-06)

A) **코드 생성 때 공개 CDN (cdnjs 또는 unpkg) 에서 htmx 2.x 안정 버전 파일 1개를 내려받아 `static/htmx.min.js` 로 저장 (권장)**. 버전은 README · 코드 요약에 기록

B) htmx 를 쓰지 않고 필요한 동작 (행 추가 · 작업 상태 조회 · 행 갱신) 을 직접 작성한 작은 JavaScript 로 처리

X) Other (please describe after [Answer]: tag below)

[Answer]: A
