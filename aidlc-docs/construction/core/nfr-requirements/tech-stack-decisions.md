# 기술 스택 결정 (Tech Stack Decisions) — 앱 공통 (U1 core 에서 확정)

- 근거: [core-nfr-requirements-plan.md](../../plans/core-nfr-requirements-plan.md) Q1 A · Q2 A · Q6 A · Q7 A · Q9 A, [application-design.md](../../../inception/application-design/application-design.md) (Q1 A 포트 · 어댑터, Q2 A 서버 렌더링 + htmx, Q6 A SQLite), 사용자 PC 환경 (2026-11-26 확인)
- requirements.md NFR-11 (기술 스택 "제안" 상태, 추적 점검 Deferred) 을 이 문서로 확정
- 라이브러리 **정확한 버전**은 Code Generation (core) 에서 설치 시점의 안정 버전으로 정하고 `uv.lock` 으로 고정 (이 문서는 선택과 최소 조건만)

## 결정 표

| 영역 | 결정 | 근거 | 검토한 대안 · 제외 이유 |
| --- | --- | --- | --- |
| 언어 | **Python 3.13** | PC 에 설치된 유일한 버전 (`py -0`), 요구사항 단계 제안 (3.12) 보다 새 버전이고 필요한 라이브러리 모두 지원. Q1 A | 3.12 — 추가 설치 필요, 이점 없음 |
| 패키지 · 가상 환경 | **uv** (`pyproject.toml` + `uv.lock`) | 설치됨 (0.13), 의존성 잠금 · 가상 환경 · 실행을 한 도구로. Q1 A | pip + venv + requirements.txt — 잠금 수동 |
| 웹 프레임워크 | **FastAPI** + **Uvicorn** (ASGI 서버) | 비동기 백그라운드 작업 (JobRunner, Playwright async, LLM SDK async) 과 잘 맞음, 테스트 클라이언트 내장. Application Design Q2 A | Flask — 비동기 지원 약함; Django — 개인 도구에 과함 |
| 화면 템플릿 | **Jinja2** (FastAPI 템플릿) | 서버 렌더링, 자동 이스케이프 (CNFR-SEC-06) | — |
| 화면 부분 갱신 | **htmx** (JS 파일 1개를 앱 정적 파일로 포함, CDN 미사용) | 빌드 도구 · Node 없이 행 추가 · 작업 상태 조회 · 행 갱신 (CNFR-USE-06). Node 12 는 오래되어 사용 안 함 | React SPA — Application Design Q2 에서 제외 |
| 화면 스타일 | 직접 작성한 CSS 파일 1개 (프레임워크 없음) | 화면 4 ~ 8개, 의존성 최소 | CSS 프레임워크 — 필요 시 나중에 |
| 폼 처리 | FastAPI 폼 (`python-multipart`) | CSV 업로드 · 폼 POST 처리에 필요 | — |
| DB | **SQLite** (파일 1개, `data/pension.db`) | 로컬 · 단일 사용자 · 설치 불필요. Application Design Q6 A | — |
| DB 접근 | 표준 라이브러리 **`sqlite3`** + Repository 안 직접 SQL (매개변수 바인딩) | 테이블이 적음 (U1 4개 + U3 3 ~ 4개), 의존성 최소. Q2 A | SQLAlchemy + Alembic — 학습 · 의존성 증가 (Q2 B 제외) |
| 스키마 변경 | unit 별 버전 번호 + SQL 스크립트를 앱 시작 때 순서대로 적용 (자체 구현, 수십 줄) | CNFR-MAINT-06, Units Q4 A (테이블 unit 별 소유) | Alembic — Q2 에서 제외 |
| 백업 | `sqlite3` 의 온라인 백업 기능 (`Connection.backup`) | 쓰기 중에도 일관된 복사본 (CNFR-REL-03), 추가 의존성 없음 | 파일 복사 — 쓰기 중 손상 위험 |
| 금액 · 비율 계산 | 금액 = `int` (원), 비율 = `decimal.Decimal` (표시 때만 반올림) | BR-CALC-09 · Q9 A (정밀 값 판정), 부동소수 오차 방지 | `float` — 70% 경계 판정 오차 위험 |
| 설정 · 비밀 | **pydantic-settings** (환경 변수 + `.env`), API 키는 `SecretStr` | 마스킹 타입으로 로그 · 화면 노출 방지 (CNFR-SEC-05). FastAPI 와 같은 pydantic 계열 | os.environ 직접 — 마스킹 직접 구현 필요 |
| CSV 읽기 | 표준 라이브러리 `csv` + 인코딩 판별 (UTF-8 BOM → UTF-8 → CP949 순 시도) | BR-CSV-01, 추가 의존성 없음 | pandas — 과함 |
| 로그 | 표준 라이브러리 `logging` + `TimedRotatingFileHandler` (날짜별, 14개 보관) + 가림 필터 | CNFR-LOG-01 ~ 04, 추가 의존성 없음 | loguru — 의존성 증가 |
| 시간 | 저장 UTC, 표시 한국 시간 (`zoneinfo` "Asia/Seoul" + Windows 용 `tzdata` 패키지) | BR-FMT-04. Windows 에는 시간대 DB 가 없어 `tzdata` 필요 | — |
| 실행 진입점 | `pyproject.toml` 스크립트 `pension-manager` → 빈 포트 찾기 → Uvicorn 시작 → `webbrowser` 로 브라우저 열기 | CNFR-USE-01 · 02, Q7 A | .bat 바로가기 — Q7 B 제외 (필요 시 추가) |
| 테스트 | **pytest** + **pytest-asyncio** (비동기 서비스) + FastAPI **TestClient** (httpx) + **pytest-cov** | CNFR-MAINT-02 · 03, Q6 A | unittest — 표현력 낮음 |
| 린트 · 포맷 | **ruff** (check + format) | CNFR-MAINT-05, Q6 A. 타입 검사 (mypy) 는 하지 않음 | black + flake8 — 도구 2개 |
| 버전 관리 | git (작업 공간 루트에서 `git init`, `.gitignore`: `data/`, `.env`, `.venv/`) — 사용자 확인 후 Code Generation 에서 | CNFR-SEC-02 | — |

## unit 별 추가 라이브러리 (해당 unit NFR Requirements 에서 세부 확정)

| unit | 라이브러리 | 비고 |
| --- | --- | --- |
| U3 recommendation | Google GenAI SDK (Gemini API, 기본) · Anthropic Python SDK (Claude API, 웹 검색 도구), 구조화 출력, HTTP 클라이언트 httpx (공공데이터포털 목록) | 확정 (2026-11-27): [recommendation tech-stack-decisions.md](../../recommendation/nfr-requirements/tech-stack-decisions.md) |
| U2 collection | Playwright (Python) + 설치된 Edge (2026-11-27 NFR Requirements (collection) 에서 변경: Chromium 내려받기 없음) | 디버깅 포트로 띄운 Edge 에 붙음, 세부는 U2 tech-stack-decisions |
| U4 rebalance | 추가 없음 (도메인 계산만) | — |

## 프로젝트 기본 구조 (unit-of-work.md 코드 구성 전략 적용)

```text
pyproject.toml          ← 의존성 · 스크립트 (pension-manager) · ruff · pytest 설정
uv.lock                 ← 잠금 파일
.env.example            ← GEMINI_API_KEY= · ANTHROPIC_API_KEY= 등 견본
.gitignore              ← data/, .env, .venv/
README.md
src/pension_manager/
  app.py                ← 조립 · 실행 (FastAPI 앱 생성, 라우터 등록, 시작 시 스키마 · 백업 · 작업 정리)
  core/{domain,ports,services,adapters,web}/
  core/web/static/      ← htmx.min.js, app.css
  core/web/templates/   ← 공통 레이아웃 · U1 화면
tests/core/, tests/fakes/
data/                   ← 실행 시 생성 (pension.db, backup/, logs/)
```
