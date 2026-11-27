# 단위 테스트 실행 (Unit Test Execution)

## 단위 테스트 실행

### 1. 모든 단위 테스트 실행
```powershell
uv run pytest --cov --cov-report=term-missing
```
- 인터넷 · API 키 · 브라우저 없이 통과한다 (LLM · 공공데이터포털 · 삼성증권 화면은 가짜 구현, 화면 견본의 값은 지어낸 것)
- `live` · `browser` 표시 테스트는 기본 실행에서 빠진다 (`pyproject.toml` 의 `addopts`)

### 2. 테스트 결과 검토
- **기대 결과 (Expected)**: 603개 통과, 실패 0, 제외 7 (live 5 · browser 2). 약 50초
- **unit 별**: core 168 · collection 114 · recommendation 270 · rebalance 51
- **테스트 커버리지 (Test Coverage)**: 기준 = 전체 70% 이상 · `core/domain` 90% 이상 (CNFR-MAINT-03). 2026-11-27 결과 = 전체 **96%**, `core/domain` 은 `validation.py` 99% · 나머지 100%
- **테스트 보고서 위치 (Test Report Location)**: 콘솔 출력 (Missing 열). HTML 이 필요하면 `--cov-report=html` → `htmlcov/index.html`

### 3. 구조 검사 (같은 실행에 포함)
`tests/core/test_architecture.py` (18개) 가 다음을 검사한다.
- 도메인 계층은 웹 · DB · SDK 를 import 하지 않음, unit 끼리의 import 방향
- LLM SDK 는 어댑터 2개에만, Playwright 는 `collection/adapters/samsung.py` 한 곳에만
- 잔고 수집 코드에 입력 · 쿠키 함수가 없고, 누르기 · 이동 · 고르기는 `safe_actions.py` 에만
- 삼성증권 주소 · 선택자는 `selectors.py` 한 곳에만

### 4. 실패한 테스트 수정
1. 콘솔의 실패 줄 (`FAILED tests/...::이름`) 과 `E` 로 시작하는 줄을 본다
2. 한 개만 다시 실행: `uv run pytest tests/경로::이름 -x -q`
3. 코드를 고친 뒤 전체를 다시 실행한다
4. 견본 화면 (`tests/collection/fixtures/`) 을 바꿨으면 `uv run python -m tests.collection.helpers` 로 다시 만든다
