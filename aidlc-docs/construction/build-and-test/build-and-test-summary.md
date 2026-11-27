# 빌드 및 테스트 요약 (Build and Test Summary)

- 실행일: 2026-11-27, 환경: Windows 10, uv 0.13.9, Python 3.13.17
- 대상: unit 4개 (core · collection · recommendation · rebalance) + 변경 요청 CR-1 (LLM 제공자 · 모델 설정 화면 선택)

## 빌드 상태 (Build Status)
- **빌드 도구 (Build Tool)**: uv (hatchling)
- **빌드 상태 (Build Status)**: Success
- **빌드 산출물 (Build Artifacts)**: `dist/pension_manager-0.1.0-py3-none-any.whl` (파일 118개 — 템플릿 27 · SQL 3 · 정적 파일 4 포함), `dist/pension_manager-0.1.0.tar.gz`. `.env` · `data/` · 브라우저 프로필 · 화면 탐색 출력은 들어 있지 않음
- **빌드 시간 (Build Time)**: `uv sync` 1초 미만 (이미 설치됨), `uv build` 약 12초
- **린트 · 포맷**: `ruff check` 통과, `ruff format --check` 통과 (148개 파일)

## 테스트 실행 요약 (Test Execution Summary)

### 단위 테스트 (Unit Tests)
- **실행 명령**: `uv run pytest --cov --cov-report=term-missing`
- **전체 테스트 (Total Tests)**: 603 (core 168 · collection 114 · recommendation 270 · rebalance 51), 제외 7 (live 5 · browser 2)
- **통과 (Passed)**: 603
- **실패 (Failed)**: 0
- **커버리지 (Coverage)**: TOTAL **96%** (줄 4,964 중 놓친 줄 168) — 기준 전체 70% 이상 · `core/domain` 90% 이상 (CNFR-MAINT-03). `core/domain` 은 `validation.py` 99% (268-269), 나머지 100%
- **Missing 요약**: 가장 낮은 파일은 `collection/adapters/samsung.py` 38% — 실제 브라우저를 다루는 코드라 기본 실행에서는 돌지 않고 `-m browser` 검사와 실제 수집으로 확인함. 그다음 `recommendation/adapters/llm/schema.py` 75%, 나머지는 90% 이상
- **상태 (Status)**: Pass

### 통합 테스트 (Integration Tests)
- **테스트 시나리오 (Test Scenarios)**: 6 (수집 → 스냅샷 · 현황, 스냅샷 → 추천 비교 · 확정, 확정 포트폴리오 → 매매 계획, 설정 변경 → 다음 추천, 스키마 버전 1 → 2, 작업 동시 실행) — 실제 앱 전체를 임시 data 폴더에 조립하는 테스트로 기본 실행에 포함
- **통과 (Passed)**: 6
- **실패 (Failed)**: 0
- **실제 Edge 검사** (`uv run pytest -m browser`): 2개 통과 (삼성증권 접속 없이 견본 화면)
- **실제 삼성증권 수집** (사람이 확인): 성공 — 스냅샷 1건 (종목 6개), 작업 전체 46.6초
- **실제 외부 호출** (`uv run pytest -m live`, 5개): 사용자가 2026-11-27 에 직접 실행 — **4 통과 · 1 건너뜀** (`4 passed, 1 skipped, 605 deselected`). 건너뛴 1개는 건너뛰는 조건으로 보아 Claude 추천 호출 (`PM_LIVE_CLAUDE=1` 과 `ANTHROPIC_API_KEY` 가 있어야 실행 — 이 PC 의 `.env` 에는 Claude 키가 없음). 통과 4개는 Gemini 추천 · Gemini 연결 확인 · 공공데이터포털 ETF · 채권 (출력 전체는 받지 않아 테스트별 결과는 조건으로 추정)
- **상태 (Status)**: Pass (live 4 통과 · Claude 1개 건너뜀)

### 성능 테스트 (Performance Tests)
- **응답 시간 (Response Time)**: 자동 성능 테스트 모두 통과 — 견본 50개 수집 해석 1초 이내, 매매 계획 50개 1초 이내, 현황 계산 100ms 이내, CSV 500행 2초 이내
- **실제 수집**: 작업 전체 46.6초 (로그인 완료를 누르기까지의 대기 포함), 읽기 흐름만 약 4초 (목표: 로그인 완료 뒤 60초)
- **앱 시작**: 앱 자체 3.4 ~ 3.5초 (스키마 올리기 · 백업 포함, 목표 5초). `uv run pension-manager` 로 띄우면 uv 준비 시간이 더해져 3.9 ~ 5.7초 (처음 실행이 가장 김)
- **처리량 · 오류율**: 해당 없음 (사용자 1명 로컬 앱, 부하 테스트 안 함)
- **상태 (Status)**: Pass

### 추가 테스트 (Additional Tests)
- **계약 테스트 (Contract Tests)**: Pass — LLM 어댑터 2개가 같은 포트 계약을 지키는지 (`tests/recommendation/adapters/test_llm_contract.py`), 기본 실행에 포함. 서비스 간 계약은 N/A (단일 프로세스)
- **보안 테스트 (Security Tests)**: Pass — 의존성 취약점 없음 (`pip-audit`, 56개), 보안 요구 자동 테스트 통과 (출처 검사, 조회 전용, 키 · 계좌번호 미노출, 디버깅 포트 127.0.0.1). 침투 테스트는 하지 않음 (외부에 열린 주소 없음)
- **E2E 테스트 (E2E Tests)**: 자동화된 브라우저 E2E 는 없음 (N/A). 화면 흐름은 TestClient 통합 테스트로, 실제 화면은 사람이 확인 (잔고 수집 1회)

## 확인되지 않은 것
- 실제 Claude 호출 (`-m live` 중 1개) 은 건너뜀 — Claude API 키가 없고 요금이 드는 테스트라 `PM_LIVE_CLAUDE=1` 일 때만 실행됨. Gemini · 공공데이터포털 실제 호출 4개는 통과 (2026-11-27 사용자 실행)
- CR-1 의 설정 화면 경로 (화면에서 모델 저장 → "연결 확인" → 추천) 는 실제로 해 보지 않음. live 테스트는 Gemini 어댑터를 직접 부르므로 Gemini 연결 자체는 확인됨. Claude 경로는 가짜 응답 테스트로만 확인됨
- 실제 수집에서 "다른 계좌가 골라져 있어 계좌 고르기 → 조회를 누르는 경로" 와 "현금잔고 표에 원화 줄이 있는 경우" 는 견본 · 단위 테스트로만 확인됨

## 실행 중 고친 것
- `.gitignore` 에 `dist/` 추가 (빌드 산출물)
- 테스트가 셸의 `PM_*` 환경 변수에 영향을 받음을 확인 (설정 기본값을 보는 테스트 2개) → build-instructions 의 문제 해결에 적음. 코드는 고치지 않음

## 전체 상태 (Overall Status)
- **빌드 (Build)**: Success
- **전체 테스트 (All Tests)**: Pass (603 / 603, 커버리지 96%)
- **Operations 준비 (Ready for Operations)**: 해당 없음 — 실행 계획에서 Operations 7개 stage 가 모두 SKIP (로컬 실행만, 배포 대상 없음)

## 생성한 안내서
- [build-instructions.md](build-instructions.md)
- [unit-test-instructions.md](unit-test-instructions.md)
- [integration-test-instructions.md](integration-test-instructions.md)
- [performance-test-instructions.md](performance-test-instructions.md)
- [security-test-instructions.md](security-test-instructions.md)

## 다음 단계 (Next Steps)
- 실행 계획의 Operations 7개 stage 는 모두 SKIP → Build and Test 가 승인되면 **workflow 완료**
- 그 전에 추적 점검을 할 수 있음: `/traceability-check construction` (요구 · AC → 스토리 → unit → 소스 · 테스트 연결 점검, 자동 실행되지 않음)
- 권장: 앱을 다시 시작해 (실제 DB 가 스키마 버전 2 로 올라감) 설정 화면의 "연결 확인" 과 추천 1회를 직접 해 보기
