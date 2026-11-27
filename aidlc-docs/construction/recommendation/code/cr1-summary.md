# 코드 요약 — CR-1 (U3 recommendation: LLM 제공자 · 모델을 설정 화면에서 선택)

- 계획: [cr1-code-generation-plan.md](../../plans/cr1-code-generation-plan.md) (7 Step), 변경 요청 계획: [cr1-llm-selection-plan.md](../../plans/cr1-llm-selection-plan.md)
- 결과 (2026-11-27): `ruff check` · `ruff format --check` 통과, `pytest` 전체 **603개 통과** (CR-1 35개 추가), 커버리지 전체 96%
- 앱 실행 확인 (지금 쓰는 DB 의 사본 + 임시 포트): 시작 로그 "스키마 적용: recommendation v2", 기존 스냅샷 그대로, 설정 화면에 제공자 · 모델 · 웹 검색 표시, 저장 → 추천 화면 상태가 바로 바뀜, 잘못된 모델 이름 400, 앱을 다시 띄워도 선택 유지 (`app_setting` 2줄)
- 실제 LLM 호출은 하지 않음 (무료 한도 · 요금). 실제 연결은 설정 화면의 "연결 확인" 으로 확인

## 1. 파일

| 구분 | 파일 | 내용 |
| --- | --- | --- |
| 도메인 | `recommendation/domain/llm_models.py` (새로 만듦) | 제공자 · 모델 목록 (`MODEL_OPTIONS`), 웹 검색 지원 (제공자로 정해짐), 모델 이름 검사, `LlmSelection` |
| | `recommendation/domain/messages.py` | 저장 결과 · 오류 · 제공자 안내 · 웹 검색 표시 문구 |
| 서비스 | `recommendation/services/recommendation.py` | 어댑터를 추천 시작 · 연결 확인 때 받아 씀 (`llm` · `key_set` 이 속성이 됨), 추천 1회는 시작 때의 어댑터를 끝까지, `llm_settings()` · `save_llm_selection()` · `LlmSelectorPort` |
| | `recommendation/services/repositories.py` | `LlmSelectionRepository` 포트 |
| 어댑터 | `recommendation/adapters/llm/factory.py` | `RecommenderSelector` (저장된 선택 → 어댑터, 같은 선택이면 재사용, 키 없으면 `NoKeyRecommender`), `build_recommender` |
| | `recommendation/adapters/repositories.py` · `sql/recommendation_v2.sql` (새로 만듦) | `SqliteLlmSelectionRepository`, 표 `app_setting`, 스키마 버전 2 등록 |
| 화면 | `recommendation/web/routes.py` | `POST /settings/llm`, 설정 화면 문맥 |
| | `templates/settings.html` · `llm_settings.html` (새로 만듦) | 제공자 묶음 · 모델 단추 · 직접 입력 · 저장 · 연결 확인 |
| U1 | `core/adapters/settings.py` | `api_key_for(provider)` (`PM_LLM_PROVIDER` · `PM_LLM_MODEL` 은 처음 값) |
| | `core/web/static/app.css` | 제공자 묶음 모양 |
| | `app.py` | 선택 저장소 · `RecommenderSelector` 조립 |
| 테스트 | `tests/recommendation/test_llm_selection.py` (35) | 모델 목록, 저장소 · 버전 1 → 2, 어댑터 고르기, 서비스, 화면 |
| 문서 | `README.md`, `.env.example` | 설정 화면에서 고르기, `.env` 값의 뜻 |

## 2. 설계와 다르게 한 것 · 구현하며 정한 것

| 항목 | 내용 |
| --- | --- |
| 화면 모양 | 설계는 "제공자 고르기 + 모델 선택 상자" 였으나, **단추 하나가 제공자와 모델을 함께 정하는 목록** 으로 구현. 제공자와 모델을 어긋나게 고를 수 없고 스크립트가 필요 없음 (FD frontend-components 에 반영) |
| 모델 이름 확인 | Anthropic 공식 문서 (웹 검색 도구 지원 모델 목록) 에서 `claude-opus-5-5` · `claude-sonnet-5-5` · `claude-haiku-5-5` 가 모두 지원됨을 확인 → Claude 모델은 모두 "웹 검색 지원". Gemini 는 지금까지 써 온 `gemini-4-hydrogen` 만 목록에 둠 (다른 Gemini 모델 이름은 확인하지 않아 넣지 않음 — 직접 입력으로 사용) |
| 직접 적은 모델 | 형식만 검사. 그 제공자에 없는 이름이면 저장은 되고, 추천 · 연결 확인 때 API 오류 문구로 알려 줌. 가격표에 없는 Claude 모델은 예상 비용을 표시하지 않음 (기존 동작) |
| 테스트의 가짜 LLM | 기존 테스트는 `rec.llm = 가짜` 로 끼움 → 직접 준 어댑터가 저장된 선택보다 우선하도록 해 기존 테스트 568개를 고치지 않음 |
| 어댑터 보관 | 마지막으로 쓴 어댑터 1개만 보관. 선택이 바뀌면 이전 제공자의 어댑터 (SDK 클라이언트) 는 버림 |

## 3. AC ↔ 테스트

| AC | 테스트 |
| --- | --- |
| US-09-AC1 · AC3 (고른 제공자 = 화면 선택) | `test_selector_uses_env_values_until_something_is_saved`, `test_key_missing_provider_can_be_chosen_but_blocks_requests`, 기존 U3 화면 테스트 |
| US-09-AC4 (키 · 웹 검색 표시) | `test_settings_view_shows_keys_web_search_and_current_choice`, `test_settings_page_shows_providers_models_and_web_search`, `test_web_search_follows_provider`, `test_model_catalog_matches_settings_defaults_and_price_table` |
| US-09-AC5 (저장 즉시 적용 · 유지) | `test_save_applies_to_status_check_and_next_recommendation`, `test_running_recommendation_keeps_its_adapter_when_selection_changes`, `test_selector_follows_saved_selection_without_restart`, `test_save_changes_recommend_page_and_survives_restart`, `test_selection_repository_roundtrip_and_overwrite`, `test_version_1_database_is_upgraded_and_keeps_data` |
| US-09-AC6 (키 없는 제공자 · 잘못된 값) | `test_invalid_selection_is_not_saved`, `test_custom_model_bad_values_and_key_missing_provider`, `test_selector_without_key_and_with_broken_store`, `test_model_name_format`, `test_save_needs_same_origin` |
