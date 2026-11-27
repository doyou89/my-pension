# 도메인 엔티티 (Domain Entities) — U3 recommendation

- 근거: [recommendation-functional-design-plan.md](../../plans/recommendation-functional-design-plan.md) 답변 (Q1 ~ Q17 모두 A), [requirements.md](../../../inception/requirements/requirements.md) FR-4 · FR-5.2 · NFR-3 · NFR-12, [stories.md](../../../inception/user-stories/stories.md) US-09 ~ US-14, U1 [domain-entities.md](../../core/functional-design/domain-entities.md) 4절 (U3 가 상세를 정하는 공통 타입)
- 비율 · 금액 표기는 U1 과 같음: 비중은 백분율 Decimal (소수 둘째 자리, 예: `40.00`), 금액은 원 단위 정수, 시각은 UTC 저장 · KST 표시
- **개정 (2026-11-27, NFR Requirements (recommendation) 답변 Q1 ~ Q15 · C1 ~ C3)**: LLM 제공자 = Gemini (기본, 무료 등급) · Claude 중 `PM_LLM_PROVIDER` 로 선택. 웹 검색은 Claude 일 때만 (첫 시도, 최대 5회), 두 제공자 모두 프로그램이 공공데이터포털 시세 정보를 넘김. 원인 `QUOTA` 추가, 사용량 (토큰 · 오늘 요청 수 · Claude 예상 비용) 기록 · 표시, 국채 범위 = 이름이 "국고" 로 시작
- **개정 (2026-11-27, CR-1)**: LLM 선택 · 모델 목록 엔티티 추가 (맨 아래 "CR-1" 절)
- 테이블 · 컬럼 세부는 NFR Design · Code Generation

## 1. 엔티티 관계

```text
Instrument (종목 목록의 한 줄) ──< CatalogSnapshot (검증 · 검색용 묶음, 파생)
        │ code (표준 코드, BR-CAT-01)
        │
RecommendationRequest ──1── RecommendationRecord (추천 1회, 저장 · 최근 20건)
                                  └──< Attempt (시도 1 ~ 3) ──1── RecommendationDraft (LLM 응답 정규화본)
                                                              └──< Violation (U1 타입)
RecommendationRecord ──→ PortfolioDraft (편집 초안, 화면에만) ──→ DraftCheck (다시 계산 결과, 파생)
PortfolioDraft ──(확정)──→ TargetPortfolio (확정 · 이력 전부 보관) ──< TargetLine
TargetPortfolio 확정 ──→ Classification (U1, 구분이 기본값과 다른 종목만 저장, BR-RISK-U3-04)
HoldingsView (U1) + TargetPortfolio | Draft ──→ OperatingComparison (예금 제외 기준 비교, 파생)
Job (U1, kind RECOMMEND · CATALOG) ──result──→ RecommendationRecord.id | 갱신 결과
```

## 2. 종목 목록

### Instrument (종목)

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| code | 문자열 | ✅ | 표준 코드 (BR-CAT-01): ETF 6자리 (예: `069500`, `0033P0`), 국채 12자리 ISIN (예: `KR1035010A12`) |
| isin | 문자열 | 선택 | ETF 의 ISIN (출처가 주면 저장, 표시 · 대조용) |
| name | 문자열 | ✅ | 종목명 (출처 그대로) |
| type | `ETF` · `GOV_BOND` (국채) | ✅ | 목록에는 이 두 종류만 둠 (BR-CAT-03) |
| underlying_index | 문자열 | 선택 | ETF 기초지수명 (위험 · 안전 판정 키워드에 사용, BR-RISK-U3-02) |
| tradable | 참 · 거짓 | ✅ | DC 매수 가능 여부 (BR-CAT-04) |
| exclusion_reason | `LEVERAGE` · `INVERSE` · 없음 | 선택 | 매수 불가 사유 (규칙 추정일 때). 위반 메시지에 사용 (US-12-AC2) |
| close_price | 정수 | 선택 | 기준일 종가. ETF 는 1주당 원, 국채는 액면 10,000원당 (U1 `price_unit` 과 같은 기준) — U4 가격 출처 (Q17, OD-1) |
| price_date | 날짜 | 선택 | 종가 기준일 (출처의 기준일자, 보통 전 영업일) |

- 목록은 갱신할 때 통째로 바꿈 (BR-CAT-02). 종목별 수정 기능 없음

### CatalogSnapshot (검증 · 검색용 묶음, 파생)

| 속성 | 설명 |
| --- | --- |
| instruments | 표준 코드 → Instrument |
| listed_refreshed_at | 상장 목록 마지막 갱신 시각 (없으면 "없음") |
| tradable_refreshed_at | 매수 가능 목록 마지막 갱신 시각 |
| tradable_source | `RULE` (규칙 추정, U3) · `BROKER` (삼성증권 화면, U2 이후) |
| price_date | 종가 기준일 (목록 전체 중 가장 최근) |
| is_empty | 상장 목록 또는 매수 가능 목록이 비어 있음 → 추천 · 확정 · 종목 추가 막음 (BR-CAT-05) |
| is_stale | 마지막 갱신이 7일보다 오래됨 → 경고만 (BR-CAT-05) |
| listed_codes · tradable_codes | U1 `validate_tradable` 입력 |

## 3. 추천

### DcRules (DC 규칙, 고정값)

| 속성 | 값 | 근거 |
| --- | --- | --- |
| risk_limit_pct | 70.00 | FR-4.3, BR-W-03 |
| allowed_types | 국내 상장 ETF, 국채 | FR-4.3 |
| excluded_types | 레버리지 ETF, 인버스 ETF | FR-4.3, US-12-AC2 |
| risk_floor_gap_pct | 5.00 (추천 위험자산 비중의 하한 = 목표 − 5%p, 0 미만이면 0) | Q8 A |
| sum_tolerance_pct | 0.10 (현금으로 맞추는 합계 오차 한도) | Q9 A |
| max_retries | 2 (시도 최대 3회) | FR-4.8 |

### RecommendationRequest (추천 조건) — U1 자리 타입 확정

| 속성 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| target_risk_pct | 백분율 | ✅ | 0 ~ 70, 소수 둘째 자리 (BR-REQ-01) |
| profile | `STABLE` 안정형 · `STABLE_PLUS` 안정추구형 · `NEUTRAL` 위험중립형 · `ACTIVE` 적극투자형 · `AGGRESSIVE` 공격투자형 | ✅ | 기본 `NEUTRAL` (BR-REQ-02) |
| preferences | 문자열 | 선택 | 선호 조건, 200자 이하 (BR-REQ-03) |
| exclusions | 문자열 | 선택 | 제외 조건, 200자 이하 (U1 자리 타입에 새로 추가) |
| free_text | 문자열 | 선택 | 요청문, 1,000자 이하 |
| min_count · max_count | 정수 | ✅ | 종목 수 범위 (현금 제외), 1 ~ 15, min ≤ max, 기본 3 · 8 (BR-REQ-04) |

### RecommendationDraft (LLM 응답 정규화본, 시도마다 1개)

| 속성 | 타입 | 설명 |
| --- | --- | --- |
| lines | DraftLine 목록 | 아래 |
| cash_weight_pct | 백분율 | 현금 목표 비중 (LLM 이 안 주면 0 으로 보고 합계 검사) |
| strategy_summary | 문자열 | 전체 전략 요약 |
| sources | Source 목록 (title, url) | 웹 검색 출처 (US-10-AC5). Claude 일 때만 채워짐, Gemini 는 빈 목록 (BR-REC-09) |
| adjustments | 문자열 목록 | 프로그램이 고친 내역 (예: "합계 맞춤: 현금 +0.01%p", "비중 반올림: 33.333 → 33.33") |

| DraftLine 속성 | 설명 |
| --- | --- |
| code | 표준 코드로 바꾼 값 (BR-CAT-01). 원래 응답 코드는 `raw_code` 로 보관 |
| name | 목록에 있으면 목록 종목명, 없으면 LLM 이 준 이름 |
| weight_pct | 소수 둘째 자리로 반올림한 비중 |
| llm_risk | LLM 이 낸 위험 · 안전 (참고용, BR-RISK-U3-03) |
| risk · asset_class | 프로그램 판정 (BR-RISK-U3-01) — 검증 (BR-W-03) 에 쓰는 값 |
| reason | 추천 이유 |

### Attempt (시도)

| 속성 | 설명 |
| --- | --- |
| n | 1 ~ 3 |
| draft | RecommendationDraft (형식 오류면 없음) |
| format_error | 형식 오류 내용 (있을 때) |
| violations | 이 시도의 위반 목록 (Violation, 등급 포함 — 아래 4절) |
| feedback_sent | 다음 시도에 보낸 위반 메시지 (재요청일 때) |

### RecommendationRecord (추천 1회 기록, 저장 · 최근 20건) — Q15 A

| 속성 | 타입 | 설명 |
| --- | --- | --- |
| id | 식별자 | |
| job_id | Job 참조 | |
| requested_at · finished_at | 시각 | |
| request | RecommendationRequest | 조건 원문 (내 PC 에만 저장. 다음 요청 때 미리 채움, BR-REQ-07) |
| attempts | Attempt 목록 | |
| status | `PASSED` · `VIOLATIONS` · `FAILED` · `CANCELLED` | BR-REC-11 |
| final_attempt | 화면 · 편집에 쓰는 시도 번호 | 통과한 시도, 아니면 마지막으로 형식이 맞은 시도 |
| failure | 원인 코드 + 메시지 | FAILED 일 때 (BR-FB-01, `QUOTA` 포함) |
| provider · model | 문자열 | 이 추천에 쓴 제공자 (`gemini` · `claude`) 와 모델 이름 |
| price_date | 날짜 | LLM 에 넘긴 시세 정보의 기준일 ("근거 데이터" 표시, BR-MSG-05) |
| usage | 입력 토큰 · 출력 토큰 · LLM 요청 수 · 웹 검색 횟수 · 예상 비용 (달러, Claude 만) | 시도 합계 (BR-MSG-05). "오늘 요청 n회" 의 집계 방법은 NFR Design |

- 21번째 기록이 생기면 가장 오래된 것부터 지움. 확정한 TargetPortfolio 는 기록이 지워져도 남음 (필요한 내용을 복사해 둠)

### LlmStatus (파생, 저장 안 함)

| 속성 | 설명 |
| --- | --- |
| key_set | API 키 설정 여부 (값은 다루지 않음, BR-PRIV-03) |
| last_check | "연결 확인" 결과 (성공 · 원인 코드, 확인 시각) — 앱 실행 중 메모리에만 (Q14 A) |

- 공공데이터포털 인증키 (Q1 A) 도 같은 모양의 상태 (`catalog_key_set`) 를 가짐

## 4. 위반 등급 (U1 Violation 에 추가)

| 등급 | 뜻 | 해당 규칙 |
| --- | --- | --- |
| `BLOCK` (확정 차단) | 이 상태로는 확정할 수 없음. 추천 단계에서는 재요청 사유 | BR-W-01 ~ 03 (70% 한도), BR-W-05 (매수 가능), BR-REC-03 (형식 · 중복) |
| `CONDITION` (추천 조건 미충족) | 추천 단계에서만 재요청 사유. 확정은 막지 않음 (사용자가 일부러 바꿀 수 있음) | BR-REC-05 (목표 초과), BR-REC-06 (목표 하한), BR-REC-08 (종목 수), BR-REC-09 (출처 없음, Claude 일 때만) |

- U1 의 기존 위반은 모두 `BLOCK` 으로 봄 (기본값)

## 5. 목표 포트폴리오

### PortfolioDraft (편집 초안, 화면 폼에만 — Q16 A)

| 속성 | 설명 |
| --- | --- |
| origin | `RECOMMEND` (record_id 와 함께) · `MANUAL` |
| record_id | 추천에서 왔으면 RecommendationRecord 참조 |
| lines | DraftEditLine 목록: code, name, type, weight_pct, risk, asset_class, reason (직접 추가한 종목은 빈칸) |
| cash_weight_pct | 현금 비중 |
| strategy_summary · sources · price_date | 추천에서 왔으면 그대로 (편집 화면에서는 읽기만) |

### DraftCheck (다시 계산 결과, 파생)

| 속성 | 설명 |
| --- | --- |
| total_pct | 종목 비중 합 + 현금 |
| risk_pct | 위험 종목 비중 합 |
| violations | BR-TP-03 의 위반 (모두 `BLOCK`) |
| can_confirm | 위반이 없으면 참 |
| comparison | OperatingComparison (잔고가 있으면) |

### TargetPortfolio (확정 포트폴리오) — U1 자리 타입 확정

| 속성 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| id | 식별자 | ✅ | |
| lines | TargetLine 목록 | ✅ (0개 가능 — 현금 100%) | |
| cash_weight_pct | 백분율 | ✅ | |
| confirmed_at | 시각 | ✅ | 최신 = 현재 기준 (BR-TP-05) |
| origin | `RECOMMEND` · `MANUAL` | ✅ | |
| recommendation_id | RecommendationRecord 참조 | 선택 | 기록이 지워지면 끊김 (아래 복사본으로 표시) |
| strategy_summary | 문자열 | 선택 | 추천에서 복사 |
| sources | Source 목록 | 선택 | 추천에서 복사 (Claude 일 때만 있음) |
| price_date | 날짜 | 선택 | 추천에서 복사 (근거 데이터 기준일) |
| target_risk_pct | 백분율 | 선택 | 추천 조건의 목표 (참고 표시) |

| TargetLine 속성 | 설명 |
| --- | --- |
| code · name · type | 표준 코드 · 종목명 · `ETF` / `GOV_BOND` |
| weight_pct | 0 ~ 100 (0% 줄도 저장 — U4 에서 "전량 매도 · 사지 않음" 의 근거) |
| risk · asset_class | 확정 때의 구분 (U1 Classification 에도 반영, BR-RISK-U3-04) |
| reason | 추천 이유 (직접 추가 · 직접 입력은 빈칸) |

- 확정한 포트폴리오는 고치거나 지우지 않음. 새로 확정하면 그것이 기준이 되고 이전 것은 이력으로 남음 (US-13-AC6)
- 목표의 100% = **정기예금을 뺀 운용 부분** (ETF · 국채 · 현금) (Q6 A)

## 6. 비교 뷰 (파생, 저장 안 함)

### OperatingComparison (현재 보유 ↔ 목표, US-11-AC2)

| 속성 | 설명 |
| --- | --- |
| base_amount | 운용 기준 금액 = 총 적립금 − 정기예금 평가금액 합 (BR-CMP-01) |
| excluded_deposit_amount | 뺀 정기예금 합 (0 이 아니면 화면에 "정기예금 N원 제외 기준" 표시) |
| rows | code, name, current_pct, target_pct, diff_pp (현재 보유에만 있는 종목은 목표 0, 목표에만 있는 종목은 현재 0) |
| cash_row | 현재 예수금 비중 ↔ 목표 현금 비중 |
| snapshot_taken_at | 비교에 쓴 스냅샷 시각 (없으면 비교 생략, BR-CMP-03) |

## 7. 포트 시그니처 확정 (U1 `core/ports/external.py` 를 U3 Code Generation 에서 고침)

| 포트 | 시그니처 (기술 중립 표기) | 오류 |
| --- | --- | --- |
| P2 LlmRecommenderPort | `open_session(request, rules, catalog_lines) -> LlmSession` (코드: 이 셋을 PromptBuilder 가 글로 만든 `LlmPrompt` 를 받음, RNP-11), `session.attempt(feedback, progress) -> RawRecommendation` (추천 1회 = 대화 1개, NFR Design Q3 A · RNP-04: Gemini 는 시도마다 새 요청, Claude 는 같은 대화를 이어 보냄) — 구현 2개 (GeminiRecommender · ClaudeRecommender, `PM_LLM_PROVIDER` 로 선택). catalog_lines = 매수 가능 종목의 (code, name, type) + 공개 시세 정보 (ETF: 종가 · 등락률 · 순자산총액 · 기초지수 이름, 국채: 종가 · 수익률 · 만기, 기준일 — NFR Design Q2 A · RNP-08) 만 (Q7 A, NFR-REQ Q3 A). feedback = 이전 시도의 초안 요약 (code, weight) + 위반 메시지. progress = 단계 알림 콜백 ("추천 생성 중", Claude 는 "웹 검색 중" 도) | `LlmUnavailableError(reason)` (NETWORK · NO_KEY · AUTH · API · QUOTA · TIMEOUT), `LlmFormatError(detail)` (재요청 대상, BR-REC-03) |
| P2 | `check() -> None` — 짧은 연결 확인 (Q14 A) | 위와 같음 |
| P3 InstrumentSourcePort | `fetch_listed(progress) -> list[ListedInstrument]` — code (원래 코드), isin, name, type, underlying_index, close_price, price_date | `SourceUnavailableError(reason)` (NO_KEY · NETWORK · API · FORMAT) |

- `RawRecommendation` = 정규화 전 응답 (종목 줄 · 현금 · 요약 · 출처 (Claude 만) · 사용량 (토큰 · 웹 검색 횟수)). 포트에 `supports_web_search` (Claude = 참, Gemini = 거짓) 를 두어 서비스가 BR-REC-09 적용 여부를 정함. 정규화 · 검증은 도메인 (NFR-9: LLM 없이 단위 테스트)

## 8. U1 영향 (U3 Code Generation 에서 함께 고칠 것)

| U1 위치 | 변경 |
| --- | --- |
| `domain/models.py` | `RecommendationRequest` 에 exclusions · min_count · max_count 추가, profile 을 5단계 값으로. `TargetPortfolio` · `WeightLine` 에 이 문서의 필드 추가 (reason, asset_class, type, strategy_summary, sources 등). `DcRules` 값 채움. `Violation` 에 등급 (기본 `BLOCK`) 추가 |
| `domain/validation.py` | `validate_weights` 에 목표가 있고 70% 와 목표를 모두 넘으면 "위험자산 75.00% 가 목표 60.00% · 한도 70% 초과" (US-12-AC4). `validate_tradable` 이 매수 불가 사유 (레버리지 · 인버스) 메시지를 낼 수 있게 |
| `domain/analyzer.py` | 운용 기준 (예금 제외) 비교 함수 추가 (`compare_to_target` 은 그대로 두거나 기준 금액 인자 추가) |
| `ports/external.py` | 7절 시그니처 |
| `web/shell.py` | 메뉴 "포트폴리오 추천" · "설정" 활성화 |

## CR-1 (2026-11-27) — LLM 선택 · 모델 목록

### LlmSelection (LLM 선택, DB 에 1건)

| 속성 | 타입 | 설명 |
| --- | --- | --- |
| provider | `gemini` · `claude` | 추천에 쓸 제공자 |
| model | 문자열 | 모델 이름 (목록의 모델 또는 직접 적은 이름, BR-LLM-02) |
| updated_at | 시각 | 저장한 시각. 한 번도 저장하지 않았으면 없음 (그때는 `.env` 값 = 처음 값, BR-LLM-01) |

### ModelOption (모델 목록의 1줄, 프로그램에 정해 둠 — 저장하지 않음)

| 속성 | 설명 |
| --- | --- |
| provider · model | 제공자와 모델 이름 |
| label | 화면에 보이는 이름 (예: "Claude Opus 5.5") |
| web_search | 웹 검색 지원 여부 (BR-LLM-03: 제공자로 정해짐) |
| note | 한 줄 설명 (무료 등급 · 요금 · 기본 모델 표시 등) |

- 정해 둔 목록 (Code Generation 에서 SDK 문서로 이름을 다시 확인): Gemini = 기본 모델 (`gemini-4-hydrogen`), Claude = `claude-opus-5-5` (기본) · `claude-sonnet-5-5` · `claude-haiku-5-5`
- 제공자별 표시 값 (ProviderOption): 이름, API 키 설정 여부, 웹 검색 지원, 안내 문구 (Gemini 무료 등급 데이터 사용 · Claude 요금)
- P2 포트는 그대로. 바뀌는 것은 "어느 어댑터를 쓰는지 정하는 시점" (앱 시작 → 추천 · 연결 확인 때)
