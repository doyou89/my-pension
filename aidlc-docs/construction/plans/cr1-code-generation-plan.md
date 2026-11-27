# Code Generation 계획 — CR-1 (U3 recommendation: LLM 제공자 · 모델을 설정 화면에서 선택)

> **이 계획이 CR-1 코드 수정의 유일한 기준 (single source of truth) 이다.** Part 2 는 아래 Step 을 순서대로만 실행하고, 끝난 Step 은 바로 `[x]` 로 표시한다.

## 1. 맥락

| 항목 | 내용 |
| --- | --- |
| 대상 | U3 recommendation 의 설정 부분 (기존 파일을 그 자리에서 고침). U1 은 조립 (`app.py`) 과 설정 값의 뜻만, U2 · U4 는 손대지 않음 |
| 스토리 | US-09 AC4 (키 · 웹 검색 표시), AC5 (저장 즉시 적용 · 재시작 뒤 유지), AC6 (키 없는 제공자 · 잘못된 값) + AC1 · AC3 문구 변경 |
| 설계 입력 | [cr1-llm-selection-plan.md](cr1-llm-selection-plan.md) 답변 (Q1 ~ Q5 A), FD recommendation BR-LLM-01 ~ 06 · F11 · frontend-components CR-1 절, NFR RNFR-SEC-10 · REL-10 · MNT-08, NFR Design RNP-15 (개정) · RNP-23 · RNP-24, RLC-03 (개정) · RLC-13 · RLC-14 |
| 소유 DB 표 | `app_setting` 추가 (U3 스키마 버전 2). 기존 표 · 데이터는 그대로 |
| 경계 밖 | Gemini 웹 검색 (Google 검색 연동), 새 제공자, API 키를 화면에서 입력 · 저장, 제공자 API 에서 모델 목록 조회 |

## 2. 코드 위치

```text
src/pension_manager/
├── app.py                                             ← 수정 (선택 저장소 · 어댑터 고르기를 서비스에 넘김)
├── core/adapters/settings.py                          ← 수정 (제공자별 API 키 조회 — 값은 그대로, 뜻만 "처음 값")
└── recommendation/
    ├── domain/llm_models.py                           ← 새로 만듦 (모델 목록 · 웹 검색 지원 · 이름 검사, RLC-14)
    ├── domain/messages.py                             ← 수정 (저장 결과 · 오류 문구)
    ├── services/repositories.py                       ← 수정 (LlmSelectionRepository 포트)
    ├── services/recommendation.py                     ← 수정 (어댑터를 추천 · 연결 확인 때 고름, 선택 보기 · 저장)
    ├── adapters/llm/factory.py                        ← 수정 (RecommenderSelector: 저장된 선택 → 어댑터, RLC-03)
    ├── adapters/repositories.py                       ← 수정 (SqliteLlmSelectionRepository, 스키마 버전 2 등록, RLC-13)
    ├── adapters/sql/recommendation_v2.sql             ← 새로 만듦 (`app_setting`)
    └── web/routes.py · templates/settings.html · llm_settings.html (새 조각)  ← 수정 · 추가
tests/recommendation/ (domain · adapters · services · web), tests/fakes/  ← 수정 · 추가
README.md · .env.example · aidlc-docs/construction/recommendation/code/*.md  ← 수정
```

## 3. 실행 Step

### Step 1 — 모델 목록 (RLC-14)
- [x] SDK 문서로 모델 이름 · Claude 웹 검색 도구 지원 모델을 다시 확인 (claude-api 참고 자료, Gemini 는 지금 코드의 기본 모델만)
- [x] `domain/llm_models.py`: `ModelOption` · `ProviderOption`, 제공자별 목록 (Gemini 기본 모델, Claude Opus · Sonnet · Haiku), `supports_web_search(provider)`, `validate_model_name` (영문 · 숫자 · `-` · `.` · `_` 1 ~ 80자), `default_model(provider)` — 기본 모델 상수는 이 파일 한 곳 (U1 Settings 의 표와 맞춤)
- [x] `domain/messages.py`: 저장 결과 · 오류 문구 (BR-LLM-02 · 06)
- [x] `tests/recommendation/domain/test_llm_models.py`
- 스토리: US-09-AC4 · AC6

### Step 2 — 선택 저장 (RLC-13)
- [x] `adapters/sql/recommendation_v2.sql` (`app_setting (name PRIMARY KEY, value, updated_at)`), `register_schema` 에 버전 2 등록
- [x] `services/repositories.py`: `LlmSelection` · `LlmSelectionRepository` 포트 (`get` · `save`), `adapters/repositories.py`: `SqliteLlmSelectionRepository` (2줄을 트랜잭션 1개로, 값이 온전하지 않으면 `None`)
- [x] `tests/fakes/`: 메모리 구현. `tests/recommendation/adapters/test_repositories.py`: 저장 · 읽기 · 덮어쓰기 · 깨진 값 → `None`, **버전 1 DB 에서 시작해 버전 2 가 적용되고 기존 데이터가 남는지** (RNFR-MNT-08)
- 스토리: US-09-AC5

### Step 3 — 어댑터 고르기 (RLC-03)
- [x] `core/adapters/settings.py`: `api_key_for(provider)` (기존 `llm_api_key` 는 이것을 씀)
- [x] `adapters/llm/factory.py`: `RecommenderSelector.current()` — 저장된 선택 (없으면 `.env` 처음 값) → 어댑터. 제공자 · 모델 · 키가 같으면 만들어 둔 것을 다시 씀, 고르지 않은 제공자의 클라이언트는 만들지 않음, 키가 없으면 `NoKeyRecommender`
- [x] `tests/recommendation/adapters/`: 선택 없음 → 처음 값, 선택 바뀜 → 새 어댑터, 같은 선택 → 같은 객체, 키 없음, 저장소 오류 → 처음 값 (RNFR-REL-10)
- 스토리: US-09-AC5 · AC6

### Step 4 — 서비스 (C9)
- [x] `services/recommendation.py`: 어댑터를 `llm_status` · 추천 시작 · 연결 확인 때 받아 씀. 추천 1회는 시작 때 받은 어댑터를 끝까지 (BR-LLM-05). `llm_settings()` (제공자 · 모델 목록 · 키 여부 · 웹 검색 · 지금 선택), `save_llm_selection(provider, model)` (검사 → 저장 → 이전 연결 확인 결과 지움, BR-LLM-06)
- [x] 테스트에서 쓰는 가짜 LLM 끼우기 (`rec.llm = …`) 는 그대로 동작하게 둠
- [x] `tests/recommendation/services/`: 저장 뒤 다음 추천이 새 제공자 · 모델로 기록됨, 진행 중 추천은 시작 때의 것, 잘못된 값은 저장 안 됨, 연결 확인이 새 선택으로 감, 웹 검색 규칙 (BR-REC-09) 이 고른 제공자를 따름
- 스토리: US-09-AC5 · AC6

### Step 5 — 화면
- [x] `web/routes.py`: `POST /settings/llm`, 설정 화면 문맥에 `llm_settings`
- [x] `templates/settings.html` + `llm_settings.html` (조각): 제공자 고르기 (키 설정 여부 · 웹 검색 지원), 모델 목록 (웹 검색 지원 · 설명) + 직접 입력 칸, 저장 버튼 · 결과 문구 · 오류, 안내 문구 교체 ("API 키는 `.env` 에 둡니다"), data-testid (frontend-components CR-1 절)
- [x] `tests/recommendation/web/`: AC4 (표시), AC5 (저장 → 추천 화면 상태가 바뀜 · 앱을 다시 만들어도 유지), AC6 (키 없는 제공자 → 안내 · 버튼 비활성, 잘못된 값 400), 다른 출처 POST 거절, 스크립트 글자 이스케이프
- 스토리: US-09-AC4 ~ AC6

### Step 6 — 조립 · 문서
- [x] `app.py`: 선택 저장소 · `RecommenderSelector` 조립
- [x] `tests/core/test_architecture.py`: 기존 U3 규칙 유지 확인 (도메인 순수, SDK 는 어댑터 2개에만)
- [x] `README.md` (설정 화면에서 고르기, `.env` 두 값은 처음 값), `.env.example`, `aidlc-docs/construction/recommendation/code/` 요약 문서에 CR-1 절

### Step 7 — 전체 점검
- [x] `ruff check` · `ruff format --check`, `pytest` 전체, 커버리지
- [x] 앱 실행 확인 (임시 data 폴더): 설정 화면 표시 → 저장 → 추천 화면 상태 변경 → 앱 재시작 뒤 유지, 기존 (버전 1) DB 사본으로 시작해 스키마가 올라가는지
- 실제 LLM 호출은 하지 않음 (무료 한도 · 요금). 필요하면 사용자가 "연결 확인" 으로 확인

## 4. 스토리 추적

| AC | 구현 Step | 테스트 Step | 완료 |
| --- | --- | --- | --- |
| US-09-AC1 · AC3 (문구: 고른 제공자 = 화면 선택) | 4, 5 | 4, 5 | [x] |
| US-09-AC4 (키 · 웹 검색 표시) | 1, 4, 5 | 1, 5 | [x] |
| US-09-AC5 (저장 즉시 적용 · 유지) | 2, 3, 4, 5 | 2, 3, 4, 5, 7 | [x] |
| US-09-AC6 (키 없는 제공자 · 잘못된 값) | 1, 3, 4, 5 | 1, 3, 4, 5 | [x] |

- 전체 7 Step. 질문 없음 (CR-1 계획 답변으로 모두 정해짐)
