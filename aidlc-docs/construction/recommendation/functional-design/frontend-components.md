# 프런트엔드 컴포넌트 (Frontend Components) — U3 recommendation

- 방식: U1 과 같음 (서버 렌더링 HTML + htmx 부분 갱신, U1 Layout · 공통 부품 재사용). "props" = 템플릿에 넘기는 값, "state" = 화면 안에서 바뀌는 값
- U3 가 만드는 것: 추천 화면, 추천 결과 화면, 편집 · 확정 화면, 목표 포트폴리오 화면 (현재 · 이력), 설정 화면. 메뉴 "포트폴리오 추천" · "설정" 활성화, "목표 포트폴리오" 메뉴 추가
- 규칙 ID: [business-rules.md](business-rules.md), 흐름 F1 ~ F10: [business-logic-model.md](business-logic-model.md)

## 1. 화면 계층

```text
Layout (U1)
├── NavBar: 현황 · 잔고 입력 · 종목 분류 · 포트폴리오 추천 · 목표 포트폴리오 · 매매 계획 (U4) · 설정
└── 본문
    ├── RecommendPage              GET /recommend                     F1 · F2
    │   ├── LlmStatusBanner        (키 설정됨 / 없음 + 안내)
    │   ├── CatalogStatusBanner    (비어 있음 · 오래됨 · 규칙 추정)
    │   ├── RecommendConditionForm (목표 위험 · 성향 · 선호 · 제외 · 요청문 · 종목 수)
    │   ├── JobStatusPanel (U1)    (진행 중일 때)
    │   ├── CurrentTargetSummary   (현재 확정 포트폴리오 요약, 없으면 안내)
    │   ├── ManualEntryButton      ("직접 입력", 항상)
    │   └── RecommendationHistory  (최근 20건)
    ├── RecommendationResultPage   GET /recommend/{record_id}         F4 · F8
    │   ├── DisclaimerNote         ("AI 추천은 참고용…")
    │   ├── AttemptSummary         (시도 n/3, 상태, adjustments)
    │   ├── ViolationList (U1 확장: 등급별 색 · 아이콘)
    │   ├── RecommendationTable    (종목 · 목표 · 구분 · 이유 · 현재 · 차이 + 현금 줄)
    │   ├── StrategySummary · SourceLinks
    │   ├── FallbackPanel          (FAILED 일 때 원인 + 대체 안내)
    │   └── EditButton             ("이 안으로 편집 · 확정")
    ├── PortfolioEditPage          GET /portfolio/edit                F5 · F6
    │   ├── DisclaimerNote · CatalogStatusBanner
    │   ├── DraftTable             (줄마다 DraftRowEditor)
    │   ├── CashWeightInput
    │   ├── InstrumentSearch       (검색 → 결과 → 추가)
    │   ├── DraftCheckPanel        (합계 · 위험자산 · 위반 · 비교 — recheck 로 바뀜)
    │   └── ConfirmButton
    ├── PortfolioPage              GET /portfolio · /portfolio/{id}   F7
    │   ├── TargetDetail           (줄 · 현금 · 확정 시각 · 출처 · 요약 · 출처 링크 · 비교)
    │   └── TargetHistory
    └── SettingsPage               GET /settings                       F9 · F10
        ├── LlmSettingsCard        (키 상태 · 연결 확인 버튼 · 결과)
        ├── CatalogSettingsCard    (인증키 상태 · 상장 / 매수 가능 갱신 시각 · 종목 수 · 종가 기준일 · 출처 · 갱신 버튼 · JobStatusPanel)
        └── (U1 · U2 설정 자리)
공통 부품 (U1): MoneyText · PctText · DiffText · DateTimeText · HelpTooltip · ViolationList · JobStatusPanel
```

## 2. 부품

| 부품 | props | state · 동작 | 규칙 |
| --- | --- | --- | --- |
| LlmStatusBanner | llm_status | 키 있음: "LLM 사용 가능 (키 설정됨)". 제공자 · 모델 이름 표시. 없음: "{제공자} API 키가 설정되지 않았습니다" + `.env` 설정 방법 (README 링크) | BR-FB-03 |
| CatalogStatusBanner | catalog (갱신 시각 · is_empty · is_stale · tradable_source) | 비어 있음: 오류 문구 + 설정 화면의 갱신 버튼 링크. 오래됨: "N일 전 기준" 경고. RULE: BR-MSG-03 문구 + HelpTooltip `TRADABLE_ESTIMATE` | BR-CAT-05, BR-MSG-03 |
| RecommendConditionForm | 미리 채울 조건, 위반 목록, can_submit | 칸: 목표 위험자산 비중 (숫자, 0 ~ 70, 0.01 단위), 투자 성향 (선택 상자 5단계), 선호 조건 (200자), 제외 조건 (200자), 요청문 (여러 줄, 1,000자, 옆에 외부 전송 안내), 종목 수 최소 · 최대 (1 ~ 15). 글자 수 표시. 버튼은 can_submit (키 있음 · 목록 있음) 일 때만 활성. 브라우저 검사 (min · max · maxlength) + 서버 검사 (최종) | BR-REQ-01 ~ 05, BR-PRIV-04 · 05 |
| RecommendationTable | lines, comparison, cash | 열: 종목명 · 종목코드 · 목표 비중 · 위험/안전 (다르면 "구분 다름 (AI: …)" 배지) · 추천 이유 · 현재 비중 · 차이. 위반 종목 줄은 빨강 (BLOCK) · 노랑 (CONDITION) + 아이콘 + 사유 (색만으로 구분하지 않음). 비교 기준 문구 ("정기예금 N원 제외 기준" / "잔고가 없어 비교할 수 없습니다") | US-11-AC1 · AC2, BR-CMP, BR-RISK-U3-03 |
| SourceLinks | sources, price_date, provider | 항상 "근거 데이터: 공공데이터포털 (기준일)" 표시. Claude 면 웹 출처 (제목 + 주소, 새 탭, `rel="noopener noreferrer"`), 없으면 "출처 없음" 경고. Gemini 면 웹 출처 영역을 그리지 않음 | BR-REC-09, BR-MSG-04 · 05 |
| UsageNote | usage, today_requests, provider | "토큰 입력 n · 출력 m · 오늘 요청 k회". Claude 면 "예상 비용 $0.00" 추가 | BR-MSG-05 |
| FallbackPanel | failure, current_target | 원인 문구 (BR-FB-01). 확정 포트폴리오가 있으면 "YYYY-MM-DD 확정 포트폴리오를 계속 사용합니다" + 링크, 없으면 "직접 입력" 버튼 | BR-FB-02 |
| DraftRowEditor | line (code · name · weight · asset_class · risk · reason), row_index | 비중 입력 (0 ~ 100, 0.01), 자산군 선택 (바꾸면 위험 · 안전 기본값 따라감 — U1 `app.js` 동작 재사용), 위험 · 안전 선택, 이유 (읽기만), 삭제 버튼. 값이 바뀌면 recheck 요청 | BR-TP-02, BR-RISK-U3-05 |
| InstrumentSearch | — | 검색어 입력 (300ms 지연 후 요청), 결과 목록 (코드 · 이름 · 종류, 최대 20), 고르면 DraftTable 에 줄 추가 (이미 있으면 그 줄로 포커스). 목록이 비어 있으면 비활성 | BR-CAT-08, US-13-AC5 |
| DraftCheckPanel | check (합계 · 위험 % · 위반 · 비교) | recheck 응답으로 이 조각만 바뀜. 합계 ≠ 100 · 위험 > 70 이면 경고 아이콘 + 문구 | BR-TP-03 |
| ConfirmButton | can_confirm | 위반이 있으면 비활성 (서버에서도 다시 검사). 누르면 POST, 성공 시 목표 포트폴리오 화면으로. 확정 전에 떠나면 확인 창 | BR-TP-04 · 08 |
| LlmSettingsCard | llm_status, last_check | **(CR-1)** 제공자 고르기 (Gemini · Claude, 각각 API 키 설정 여부 · 웹 검색 지원 표시), 모델 고르기 (목록 + 직접 입력 칸, 모델마다 웹 검색 지원 · 설명), "저장" 버튼 → 저장 결과 문구 · 새 상태. "연결 확인" 버튼 → 결과 조각 ("연결 확인됨 (HH:MM)" / 원인) | BR-FB-03, BR-LLM-01 ~ 06, F10 · F11 |
| CatalogSettingsCard | catalog, catalog_key_set, running_job | 갱신 버튼 (인증키 없으면 비활성 + 안내), 진행 중이면 JobStatusPanel, 끝나면 결과 ("ETF n개 · 국채 m개 · 매수 가능 k개 · 종가 기준일") | BR-CAT-06, BR-FB-04 |

### HelpTooltip 문구 (U3 추가)

| topic | 문구 | 근거 |
| --- | --- | --- |
| EXTERNAL_SEND | "요청문 · 선호 · 제외 조건은 외부 LLM (Google Gemini 또는 Claude, 설정에서 고른 쪽) 으로 그대로 전송됩니다. Gemini 무료 등급에서는 Google 이 입력 내용을 제품 개선에 사용할 수 있습니다. 보유 종목 · 금액 · 계좌번호는 앱이 보내지 않으니, 직접 적지 마세요." | BR-PRIV-04 · 05 |
| TRADABLE_ESTIMATE | "삼성증권 매수 가능 목록을 아직 읽지 않아, 상장 ETF 중 레버리지 · 인버스를 뺀 목록과 국채를 매수 가능으로 추정합니다. 파생 비중이 높은 ETF 등 실제로는 DC 계좌에서 살 수 없는 종목이 섞일 수 있으니 주문 전에 확인하세요." | BR-CAT-04 |
| OPERATING_BASE | "목표 비중 100% 는 정기예금을 뺀 운용 부분 (ETF · 국채 · 현금) 기준입니다. 정기예금은 매매하지 않고 그대로 둡니다." | BR-CMP-01, Q6 A |
| RISK_FLOOR | "추천은 목표 위험자산 비중에서 5%p 아래까지 허용합니다. 확정할 때는 70% 한도만 검사합니다." | BR-REC-06 |
| RISK_SAFE (U1) | 편집 화면의 위험 · 안전 열에 재사용 | US-07-AC3 |

## 3. 화면별 상태 · 빈 상태

| 화면 | 빈 상태 · 예외 |
| --- | --- |
| RecommendPage | 키 없음 → 버튼 비활성 + 직접 입력 안내 (US-09-AC3 · US-14-AC3). 목록 비어 있음 → 버튼 비활성. 실행 중 작업 → 폼 대신 진행 상태 + 취소 버튼 |
| RecommendationResultPage | 없는 기록 ID → 404 (U1 오류 화면). FAILED · CANCELLED → FallbackPanel 만 (편집 버튼 없음) |
| PortfolioEditPage | `from` 기록이 FAILED → 추천 화면으로 이동. 스냅샷 없음 → 비교 열 대신 안내 |
| PortfolioPage | 확정 없음 → 안내 + 추천 · 직접 입력 버튼 |
| SettingsPage | 키 · 인증키 없음 → 설정 방법 안내 |

## 4. 엔드포인트 (U3)

| 메서드 · 경로 | 화면 · 부품 | 서비스 메서드 | 응답 |
| --- | --- | --- | --- |
| `GET /recommend` | RecommendPage | C9 `llm_status`, C11 `snapshot`, 추천 기록 목록 (추가 `list_records`), C10 `current` | 전체 페이지 |
| `POST /recommend` | 요청 | C9 `start_recommendation` | 성공: 진행 상태 조각 / 위반: 폼 다시 표시 (400) |
| `GET /jobs/{id}` | JobStatusPanel (U1) | C5 `get` | 상태 조각. RECOMMEND 가 끝나면 결과 링크 (`/recommend/{record_id}`) |
| `POST /jobs/{id}/cancel` | 취소 | C5 `cancel` | 상태 조각 |
| `GET /recommend/{record_id}` | RecommendationResultPage | C9 `outcome_view` | 전체 페이지 |
| `GET /portfolio/edit?from={record_id}` · `?manual=1` | PortfolioEditPage | C10 `draft_from_recommendation` · `draft_manual` | 전체 페이지 |
| `POST /portfolio/draft/recheck` | DraftCheckPanel | C10 `recheck` | 조각 |
| `GET /portfolio/draft/row?code=` | 추가할 줄 | C11 종목 1개 + 프로그램 구분 | DraftRowEditor 조각 |
| `GET /instruments/search?q=` | InstrumentSearch | C11 `search_tradable` | 결과 조각 |
| `POST /portfolio/confirm` | 확정 | C10 `confirm` | 성공: 303 → `/portfolio` / 위반: 편집 화면 (400) |
| `GET /portfolio` · `GET /portfolio/{id}` | PortfolioPage | C10 `current` · 이력 (추가 `history` · `get`) | 전체 페이지 |
| `GET /settings` | SettingsPage | C9 `llm_status`, C11 `snapshot` | 전체 페이지 |
| `POST /settings/llm` | LlmSettingsCard (CR-1) | C9 `save_llm_selection` | LLM 설정 카드 조각 (오류면 400) |
| `POST /settings/llm-check` | LlmSettingsCard | C9 연결 확인 (추가 `check_connection`) | 결과 조각 |
| `POST /instruments/refresh` | CatalogSettingsCard | C11 `start_refresh` | 진행 상태 조각 |

- 모든 POST 는 U1 OriginGuard (Origin · Host 검사) 를 거침
- 서비스에 추가되는 메서드 (`list_records`, `history`, `get`, `check_connection`) 는 Application Design C9 · C10 책임 (추천 기록 · 확정 이력 · LLM 상태) 범위 안

## 5. 폼 검증 (브라우저 → 서버)

| 폼 | 브라우저 (편의) | 서버 (최종) |
| --- | --- | --- |
| 추천 조건 | 숫자 범위 · maxlength · 필수 | BR-REQ-01 ~ 04, BR-PRIV-04 |
| 편집 · 확정 | 비중 숫자 0 ~ 100 · 0.01 단위 | BR-TP-03 · 04 (위반 시 확정 안 함) |
| 검색 | 1자 이상 | BR-CAT-08 |

## 6. data-testid (주요)

- 추천 `llm-status-text` · `catalog-status-text` · `recommend-target-risk-input` · `recommend-profile-select` · `recommend-preferences-input` · `recommend-exclusions-input` · `recommend-free-text-input` · `recommend-external-notice` · `recommend-min-count-input` · `recommend-max-count-input` · `recommend-submit-button` · `recommend-manual-entry-button` · `recommend-history-row-{id}` · `job-cancel-button`
- 결과 `recommend-disclaimer` · `recommend-row-{code}` · `recommend-weight-{code}` · `recommend-risk-{code}` · `recommend-risk-mismatch-{code}` · `recommend-current-{code}` · `recommend-diff-{code}` · `recommend-cash-row` · `recommend-strategy-text` · `recommend-source-link-{n}` · `recommend-violation-list` · `recommend-fallback-text` · `recommend-edit-button`
- 편집 `draft-row-{code}` · `draft-weight-{code}-input` · `draft-class-{code}-select` · `draft-risk-{code}-select` · `draft-remove-{code}-button` · `draft-cash-input` · `instrument-search-input` · `instrument-search-result-{code}` · `draft-total-value` · `draft-risk-value` · `draft-violation-list` · `portfolio-confirm-button`
- 목표 포트폴리오 `portfolio-confirmed-at` · `portfolio-origin-badge` · `portfolio-row-{code}` · `portfolio-history-row-{id}` · `portfolio-empty-text`
- 설정 `settings-llm-status` · `settings-llm-check-button` · `settings-llm-check-result` · `settings-catalog-key-status` · `settings-catalog-refreshed-at` · `settings-catalog-source` · `settings-catalog-refresh-button`

## CR-1 (2026-11-27) — 설정 화면 LLM 카드

- 화면 모양 (Code Generation 에서 확정): 제공자마다 묶음 (fieldset) 1개 — 머리에 API 키 설정 여부 · 웹 검색 지원, 그 아래 모델을 고르는 단추 (radio) 줄과 "다른 모델 (이름 직접 입력)" 줄. **단추 하나가 제공자와 모델을 함께 정하므로** (값 `제공자:모델`) 제공자와 모델이 어긋나게 고를 수 없고 스크립트도 필요 없음. 처음 설계의 "제공자 고르기 + 모델 선택 상자" 를 이렇게 바꿈
- data-testid: `settings-llm-form`, `settings-llm-provider-{제공자}` (묶음), `settings-llm-key-{제공자}` (키 설정 여부), `settings-llm-websearch-{제공자}` (웹 검색 지원 표시), `settings-llm-model-{모델}` (단추), `settings-llm-model-custom-{제공자}` · `settings-llm-model-custom-{제공자}-input` (직접 입력), `settings-llm-save-button`, `settings-llm-save-message`, `settings-llm-error`
- 기존 안내 문구 "제공자 · 모델은 `.env` 의 … 로 바꾸고 앱을 다시 시작합니다" 는 지우고, "API 키는 `.env` 에 둡니다 (화면에서 입력하지 않음)" 로 바꿈
