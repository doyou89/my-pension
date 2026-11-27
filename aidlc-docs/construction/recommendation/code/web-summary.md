# 화면 요약 — U3 recommendation

- 위치: `src/pension_manager/recommendation/web/` (routes.py · templates/ · static/draft.js)
- 붙이는 방법: `install_recommendation(app, RecommendationWeb)` (app.py 에서 호출) — 라우터 등록, 템플릿 폴더 추가 (U1 base · macros 재사용), `/static/rec` 정적 파일, 메뉴 켜기 ("포트폴리오 추천" · "설정") · 추가 ("목표 포트폴리오"), 작업 결과 링크 (RECOMMEND → 결과 화면 자동 이동, CATALOG → 설정 화면)
- 테스트: `tests/recommendation/web/test_pages.py` (19개, 실제 앱 조립 + 가짜 LLM · 포털)

## 1. 엔드포인트 (frontend-components 4절)

| 메서드 · 경로 | 응답 | 서비스 |
| --- | --- | --- |
| `GET /recommend` | 추천 화면 (LLM 상태 · 목록 상태 · 조건 폼 또는 진행 상태 · 현재 확정 · 최근 기록) | C9 `llm_status` · `last_request` · `running_job` · `list_records`, C11 `snapshot`, C10 `current` |
| `POST /recommend` | 위반: 폼 + 위반 (400) / 시작: 303 → `/recommend` (진행 상태 표시) | C9 `start_recommendation` |
| `GET /recommend/job/{job_id}` | 303 → `/recommend/{record_id}` (기록이 없으면 `/recommend`) | C9 `record_by_job` |
| `GET /recommend/{record_id}` | 결과 화면 (없으면 404) | C9 `outcome_view` |
| `GET /portfolio/edit?from=` · `?manual=1` | 편집 화면 (실패 · 취소 기록이면 303 → `/recommend`) | C10 `draft_from_recommendation` · `draft_manual` · `recheck` |
| `POST /portfolio/draft/recheck` | 합계 · 위험자산 · 위반 · 비교 · 확정 버튼 조각 | C10 `parse_form` · `recheck` |
| `GET /portfolio/draft/row?code=` | 줄 조각 (매수 가능 종목이 아니면 404) | C10 `new_line` |
| `GET /instruments/search?q=` | 검색 결과 조각 (최대 20, 매수 가능 종목만) | C11 `search_tradable` |
| `POST /portfolio/confirm` | 성공 303 → `/portfolio` / 위반: 편집 화면 (400) | C10 `confirm` |
| `GET /portfolio` · `GET /portfolio/{id}` | 현재 기준 · 이력 상세 (없는 ID 404) + 이력 목록 | C10 `current` · `get` · `history` · `comparison` |
| `GET /settings` | 설정 화면 (LLM 카드 · 종목 목록 카드) | C9 `llm_status`, C11 `snapshot` · `key_set` · `running_job` |
| `POST /settings/llm-check` | 연결 확인 결과 조각 | C9 `check_connection` |
| `POST /instruments/refresh` | 작업 상태 조각 (인증키 없으면 400 + 안내) | C11 `start_refresh` |
| `POST /jobs/{id}/cancel` (U1 에 추가) | 작업 상태 조각 | C5 `cancel` |

- 추천 요청은 htmx 조각 대신 일반 폼 POST → 303 으로 구현 (추천 화면이 실행 중 작업을 진행 상태로 보여 줌). 진행 상태는 U1 작업 조각이 1.5초마다 조회하고, 끝나면 `data-auto-redirect` 로 결과 화면으로 이동

## 2. 템플릿

| 파일 | 내용 |
| --- | --- |
| `recommend.html` | LlmStatusBanner, CatalogStatusBanner, RecommendConditionForm (칸 옆 위반, 외부 전송 안내 + 도움말, Claude 1회 예상 비용), JobStatusPanel, CurrentTargetSummary, ManualEntryButton, RecommendationHistory |
| `recommend_result.html` | DisclaimerNote, 상태 · 시도 · adjustments, FallbackPanel, ViolationList (등급별 아이콘 · 색 · 숨은 글), RecommendationTable (구분 다름 배지, 현재 · 차이, 보유만 있는 종목, 현금 줄), 전략 요약, 근거 데이터, SourceLinks (Claude 만, 새 탭 · noopener), UsageNote, EditButton |
| `portfolio_edit.html` · `draft_row.html` · `draft_check.html` · `search_results.html` | 편집 표 (비중 · 자산군 · 위험 · 삭제), 현금, 종목 검색 · 추가, 다시 계산 조각 (확정 버튼 포함) |
| `portfolio.html` | 현재 기준 · 이력 상세, 비교, 전략 요약 · 근거 · 출처, 이력 목록, 빈 상태 |
| `settings.html` · `llm_check.html` · `catalog_message.html` | LLM 카드 (제공자 · 모델 · 연결 확인), 종목 목록 카드 (인증키 상태 · 갱신 시각 · 개수 · 기준일 · 출처 · 갱신 버튼) |
| `u3_macros.html` | catalog_banner, violation_items, comparison_note |

- U1 변경: `base.html` 에 `{% block head %}`, `job_status.html` 에 취소 버튼 · 결과 링크 · 자동 이동, `shell.py` 에 `enable_nav` · `add_nav` · `add_template_dir` · `JOB_RESULT_LINKS`, `app.js` 자동 이동, `app.css` U3 스타일

## 3. 화면 보조 스크립트 (`static/draft.js`)

| 동작 | 규칙 |
| --- | --- |
| 줄 삭제 → 다시 계산 요청 | BR-TP-02 · 03 |
| 이미 있는 종목을 다시 추가하면 요청하지 않고 그 줄로 이동 | BR-TP-02 |
| 줄 추가 후 다시 계산 요청 | BR-TP-03 |
| 확정하지 않고 떠나면 확인 창 | BR-TP-08 |
| 자산군을 바꾸면 위험 · 안전 기본값 (U1 `app.js` 의 `class-select` 동작 재사용) | BR-RISK-U3-05 |

## 4. data-testid

frontend-components 6절의 목록을 그대로 씀. 더한 것: `llm-status`, `llm-key-hint`, `recommend-form`, `recommend-violations-list`, `recommend-running`, `recommend-cost-range`, `recommend-current-target`, `recommend-summary`, `recommend-status`, `recommend-adjustments`, `recommend-fallback`, `recommend-fallback-link`, `recommend-table`, `recommend-sources`, `recommend-no-sources`, `recommend-evidence-text`, `recommend-usage`, `recommend-cost`, `comparison-empty-text`, `comparison-base-text`, `draft-table`, `draft-check`, `draft-comparison`, `instrument-search-results`, `portfolio-table`, `portfolio-cash-row`, `settings-llm-card`, `settings-catalog-card`, `catalog-message`, `job-cancel-button`, `job-result-link`
