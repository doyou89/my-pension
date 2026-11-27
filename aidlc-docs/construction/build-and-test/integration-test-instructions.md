# 통합 테스트 안내 (Integration Test Instructions)

## 목적 (Purpose)
unit 4개가 한 프로세스에서 함께 올바르게 동작하는지 확인한다. 별도 서비스 · 컨테이너는 없다 (로컬 단일 앱, SQLite 파일 1개).

## 통합 테스트 환경 구성
- 따로 띄울 것이 없다. 화면 테스트는 `create_app()` 으로 **실제 앱 전체** 를 임시 data 폴더에 조립하고 (실제 SQLite · 스키마 적용 · 작업 실행기), 외부 (LLM · 공공데이터포털 · 삼성증권 브라우저) 만 가짜로 바꿔 끼운다
- 기본 `uv run pytest` 에 포함된다

## 테스트 시나리오 (Test Scenarios)

### 시나리오 1: collection (U2) → core (U1)
- **설명**: 수집한 잔고가 U1 입력 검증을 거쳐 스냅샷 (출처 자동 수집) 으로 저장되고 현황 화면에 나온다
- **테스트**: `tests/collection/web/test_collect_pages.py` (수집 시작 → 로그인 완료 → 저장 → `/?collected=` 알림 · 현황 표), `tests/collection/services/test_collection_service.py`
- **기대 결과**: 성공이면 스냅샷 1건, 실패 원인마다 저장 0건 · 이전 스냅샷 유지

### 시나리오 2: core (U1) → recommendation (U3)
- **설명**: 스냅샷 · 종목 분류를 바탕으로 추천 결과의 현재 비중 비교가 계산되고, 확정하면 분류가 함께 저장된다
- **테스트**: `tests/recommendation/web/test_pages.py` (추천 요청 → 결과 → 편집 → 확정), `tests/recommendation/adapters/test_repositories.py` (확정 + 분류 저장 트랜잭션)

### 시나리오 3: recommendation (U3) → rebalance (U4)
- **설명**: 확정 포트폴리오와 종목 목록 종가로 매매 계획이 계산된다
- **테스트**: `tests/rebalance/web/test_plan_pages.py`, `tests/rebalance/services/test_plan_service.py`

### 시나리오 4: 설정 변경이 다음 추천에 반영 (CR-1)
- **설명**: 설정 화면에서 제공자 · 모델을 저장하면 추천 화면 상태와 다음 추천 기록이 바뀌고, 앱을 다시 만들어도 유지된다
- **테스트**: `tests/recommendation/test_llm_selection.py::test_save_changes_recommend_page_and_survives_restart`

### 시나리오 5: 스키마 올리기
- **설명**: 버전 1 DB 에서 시작해도 버전 2 (설정 표) 가 적용되고 기존 데이터가 남는다
- **테스트**: `tests/recommendation/test_llm_selection.py::test_version_1_database_is_upgraded_and_keeps_data`. 2026-11-27 에 실제 DB 의 사본으로도 확인 (스냅샷 유지)

### 시나리오 6: 작업 동시 실행
- **설명**: 수집 · 종목 목록 갱신 · 추천을 동시에 실행할 수 있고, 같은 종류는 하나만 실행된다
- **테스트**: `tests/core/services/test_jobs.py`

## 통합 테스트 실행
```powershell
uv run pytest tests/collection/web tests/recommendation/web tests/rebalance/web tests/core/web tests/recommendation/test_llm_selection.py -q
```
- **기대 결과**: 모두 통과
- **로그 위치**: 테스트는 임시 폴더를 쓰므로 남지 않음. 실제 실행 로그는 `data/logs/`

## 외부와 닿는 검사 (기본 실행에서 빠짐)

| 명령 | 내용 | 필요한 것 | 2026-11-27 |
| --- | --- | --- | --- |
| `uv run pytest -m browser` | 설치된 Edge 를 화면 없이 띄워 견본 화면을 읽음 (삼성증권 접속 없음 — 요청을 가로채 견본을 돌려줌) | Edge | 2개 통과 (약 50초) |
| `uv run pytest -m live` | 실제 Gemini · Claude · 공공데이터포털 호출 | API 키 · 인증키, 무료 한도 · 요금 사용. Claude 는 `PM_LIVE_CLAUDE=1` 일 때만 | 사용자 실행: 4 통과 · 1 건너뜀 (Claude — 키 없음) |

## 사람이 하는 확인 (자동화할 수 없음)

| 확인 | 방법 | 2026-11-27 |
| --- | --- | --- |
| 실제 삼성증권 잔고 수집 | README "잔고 수집" 순서대로 (직접 로그인) | 성공 — 스냅샷 1건 (종목 6개), 작업 전체 46.6초 |
| LLM 실제 연결 | 설정 화면에서 모델 저장 → "연결 확인" | CR-1 뒤로는 아직 하지 않음 |

## 정리
- 테스트는 임시 폴더만 쓴다. `uv run pytest -m browser` 가 띄운 Edge 는 테스트가 닫는다
