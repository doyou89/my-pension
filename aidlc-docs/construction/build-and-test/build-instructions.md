# 빌드 안내 (Build Instructions)

## 사전 조건 (Prerequisites)
- **빌드 도구 (Build Tool)**: uv 0.13 이상 (확인한 버전 0.13.9), 빌드 백엔드 hatchling
- **Python**: 3.13 이상 (확인한 버전 3.13.17) — uv 가 없으면 내려받음
- **의존성 (Dependencies)**: `pyproject.toml` · `uv.lock` 에 고정 (57개). 실행: fastapi · uvicorn · jinja2 · python-multipart · pydantic-settings · tzdata · httpx · google-genai · anthropic · playwright. 개발: pytest · pytest-asyncio · pytest-cov · ruff
- **환경 변수 (Environment Variables)**: 빌드 · 기본 테스트에는 필요 없음. 실행할 때만 `.env` (README "설정" 절) — `GEMINI_API_KEY` · `ANTHROPIC_API_KEY` · `PM_DATA_GO_KR_KEY` 는 해당 기능을 쓸 때만
- **시스템 요구사항 (System Requirements)**: Windows 10 이상. 잔고 수집 (U2) 은 설치된 Microsoft Edge (없으면 Chrome) 가 필요. Playwright 의 브라우저 내려받기 (`playwright install`) 는 하지 않음

## 빌드 단계 (Build Steps)

### 1. 의존성 설치
```powershell
uv sync
```

### 2. 환경 구성
```powershell
Copy-Item .env.example .env   # 처음 한 번. 필요한 값만 채움 (.env 는 버전 관리 제외)
```

### 3. 모든 unit 빌드
unit 4개 (core · collection · recommendation · rebalance) 는 패키지 1개 (`pension_manager`) 로 함께 빌드된다.
```powershell
uv run ruff check            # 린트
uv run ruff format --check   # 포맷 검사
uv build                     # dist/ 에 wheel · sdist (실행만 할 때는 필요 없음 — `uv run pension-manager`)
```

### 4. 빌드 성공 확인
- **예상 출력 (Expected Output)**: `All checks passed!`, `148 files already formatted`, `Successfully built dist\pension_manager-0.1.0.tar.gz` · `…-py3-none-any.whl`
- **빌드 산출물 (Build Artifacts)**: `dist/pension_manager-0.1.0-py3-none-any.whl` (파일 118개: 파이썬 80 · 템플릿 27 · SQL 3 · 정적 파일 4), `dist/pension_manager-0.1.0.tar.gz`. `dist/` 는 `.gitignore` 에 있음
- **포함 확인**: wheel 에 템플릿 · SQL (`core_v1` · `recommendation_v1` · `recommendation_v2`) · 정적 파일이 들어 있음. sdist 에 `.env` · `data/` · 화면 탐색 출력 · 브라우저 프로필은 들어 있지 않음
- **흔한 경고 (Common Warnings)**: `Failed to hardlink files; falling back to full copy` — 캐시와 작업 폴더의 드라이브가 달라서 나오는 안내 (무시해도 됨, `UV_LINK_MODE=copy` 로 끌 수 있음)

## 실행
```powershell
uv run pension-manager       # http://127.0.0.1:8765/ (사용 중이면 빈 포트), 브라우저 자동 열림
```
- 시작할 때 DB 무결성 검사 → 스키마 적용 (core 1, recommendation 2) → 하루 1회 백업 순으로 실행된다

## 문제 해결 (Troubleshooting)

### 의존성 오류로 빌드 실패
- **원인 (Cause)**: 인터넷 연결 없음 · 사내 프록시, Python 3.13 미만
- **해결 (Solution)**: 연결 확인 뒤 `uv sync` 다시 실행. `uv python list` 로 3.13 이 있는지 확인

### 린트 · 포맷 검사 실패
- **원인 (Cause)**: 고친 코드가 규칙에 맞지 않음 (줄 길이 110 — 한글은 2칸으로 셈)
- **해결 (Solution)**: `uv run ruff format` · `uv run ruff check --fix`, 남은 것은 손으로 고침

### 테스트가 `PM_*` 환경 변수 때문에 실패
- **원인 (Cause)**: 셸에 `PM_DATA_DIR` · `PM_PORT` 같은 값이 남아 있으면 설정 기본값을 보는 테스트 2개가 실패함 (2026-11-27 확인)
- **해결 (Solution)**: 새 셸에서 실행하거나 `PM_*` 변수를 지운 뒤 실행
