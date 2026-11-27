# 저장소 · 어댑터 요약 — U3 recommendation

- 위치: `src/pension_manager/recommendation/adapters/` (repositories · sql · data_go_kr · llm/{schema, gemini, claude, factory})
- 테스트: `tests/recommendation/adapters/` (test_repositories 8 · test_data_go_kr 13 · test_llm_contract 32)

## 1. 테이블 (`sql/recommendation_v1.sql`, SchemaMigrator 에 unit `recommendation` 버전 1 로 등록)

| 표 | 열 (요약) | 패턴 |
| --- | --- | --- |
| `instrument` | code (PK, 표준 코드) · isin · name · type (ETF · GOV_BOND) · underlying_index · tradable · exclusion_reason · close_price · price_date · change_rate · net_assets · yield_rate · maturity | RNP-06 · 08 |
| `catalog_meta` | id = 1 한 줄: listed_refreshed_at · tradable_refreshed_at · tradable_source (RULE · BROKER) · price_date | RNP-06 |
| `recommendation_record` | id · job_id (색인) · requested_at · finished_at · status · provider · model · price_date · payload (조건 · 시도 · 실패 · 사용량 JSON) | RNP-07 · 17 |
| `target_portfolio` | id · confirmed_at (색인) · origin · recommendation_id (외래 키 없음) · cash_weight_pct · strategy_summary · sources (JSON) · price_date · target_risk_pct | BR-TP-04 · 05 |
| `target_line` | portfolio_id · seq · code · name · kind (ETF · BOND) · weight_pct · risk · asset_class · reason | BR-TP-04 |
| `llm_request_count` | day (한국 시간) · provider · count (PK day + provider) | RNP-16 |

- 키 · 인증키 · 계좌번호 열 없음 (`test_no_forbidden_columns`)
- 비율 · 금리는 Decimal 을 문자열로 저장 (반올림 오차 없음)

## 2. 저장소 (`repositories.py`)

| 클래스 | 메서드 | 규칙 |
| --- | --- | --- |
| `SqliteInstrumentRepository` | `replace_all` (지우고 넣기 + meta, 트랜잭션 1개), `all`, `meta`, `set_tradable` (U2: 상장 ∩ 삼성증권 목록, 레버리지 · 인버스는 계속 제외) | BR-CAT-02 · 04 |
| `SqliteRecommendationRecordRepository` | `save` (저장 후 최근 20건만 남김), `get`, `by_job`, `recent` | Q15 A |
| `SqliteTargetPortfolioRepository` | `confirm` (확정 + U1 `classification` 저장을 트랜잭션 1개로), `current`, `history`, `get` | BR-TP-04 · 05, BR-RISK-U3-04 |
| `SqliteRequestCounterRepository` | `increment` (1 올림 + 30일 지난 줄 지움), `count` | RNP-16 |

## 3. 공공데이터포털 (`data_go_kr.py`, P3 구현)

| 항목 | 구현 |
| --- | --- |
| API | ETF `GetSecuritiesProductInfoService/getETFPriceInfo`, 채권 `GetBondSecuritiesInfoService/getBondPriceInfo`, `resultType=json` |
| 기준일 | 오늘 (한국 시간) 부터 하루씩 최대 10일, ETF 1건 조회로 `totalCount > 0` 인 첫 날짜. 채권도 같은 날짜 |
| 페이지 | 1,000건씩 차례로, 진행 문구 "ETF n/N 페이지 받는 중 (기준일 …)" |
| 재시도 | 요청당 30초, 연결 · 시간 초과 · 5xx 는 2번 (2초 → 6초), 그 밖은 바로 실패 |
| 국채 | 이름이 "국고" 로 시작하는 것만, 만기는 이름의 `-YYMM` 표기 → `20YY-MM` |
| 오류 | `SERVICE_KEY_IS_NOT_REGISTERED` → API "인증키가 등록되지 않았습니다 (활용 신청 승인 · 인증키 확인)", JSON 아님 → FORMAT, `resultCode` ≠ 00 → API. 예외 문구에 주소 · 키를 넣지 않음 |

필드 대응 (`FIELDS`, 공식 명세 기준 — **실제 응답 미확인**, 인증키 승인 뒤 live 시험으로 확인):

| 종류 | 코드 | ISIN | 이름 | 종가 | 기준일 | 추가 |
| --- | --- | --- | --- | --- | --- | --- |
| ETF | `srtnCd` | `isinCd` | `itmsNm` | `clpr` | `basDt` | 등락률 `fltRt`, 순자산 `nPptTotAmt`, 기초지수 `bssIdxIdxNm` |
| 국채 | (ISIN) | `isinCd` | `itmsNm` | `clprPrc` (액면 10,000원당, 원 단위 반올림) | `basDt` | 수익률 `clprBnfRt` |

## 4. LLM 어댑터 (`llm/`, P2 구현)

| 항목 | Gemini (`gemini.py`) | Claude (`claude.py`) |
| --- | --- | --- |
| 클라이언트 | `genai.Client(api_key=)`, 재시도 설정 없음 (= 재시도 안 함) | `AsyncAnthropic(api_key=, max_retries=0)` |
| 대화 | 시도마다 새 요청: 종목 표 + 조건 (+ 재요청 글) | 같은 대화: 첫 시도 = 조건, 재요청 = 앞 대화 + 재요청 글 |
| 지시 · 종목 표 | `system_instruction` = 지시 | `system` = [지시, 종목 표 (`cache_control` ephemeral)] |
| 생각 | `ThinkingConfig(thinking_level="HIGH")` | `thinking={"type": "adaptive"}`, `output_config={"effort": "high"}` |
| 응답 형식 | `response_mime_type=application/json` + `response_json_schema` | JSON 을 글로 받아 읽음 (아래 메모) |
| 웹 검색 | 없음 | 첫 시도만 `web_search_20260209`, `max_uses` 5 |
| 출처 | 빈 목록 | 응답의 `web_search_result` · 인용의 주소 중 http(s) 만 (첫 시도에서 모은 목록, 재요청에도 적용) |
| 시간 제한 | `HttpOptions(timeout=남은 시간 ms)` | `timeout=남은 시간 초` |
| 진행 알림 | — | 스트리밍 `content_block_start`: `server_tool_use` → "웹 검색 중", `text` → "추천 생성 중" |
| 끝나지 않은 응답 | `finish_reason` ≠ STOP → 형식 오류 | `stop_reason` max_tokens · refusal → 형식 오류, `pause_turn` 은 최대 3번 이어 받음 |
| 사용량 | 입력 `prompt_token_count`, 출력 `candidates_token_count + thoughts_token_count` | 입력 = input + cache_creation + cache_read, 출력 `output_tokens`, 검색 `server_tool_use.web_search_requests` |
| 연결 확인 | `aio.models.get` (15초) | `models.retrieve` (15초) |

오류 분류 (RNP-03):

| 원인 | Gemini | Claude |
| --- | --- | --- |
| AUTH | 401 · 403, 400 + "API key not valid" | `AuthenticationError` · `PermissionDeniedError` |
| QUOTA | 429 | `RateLimitError` |
| API (일시) | 5xx (`ServerError`) | `InternalServerError` 등 5xx |
| API | 그 밖 4xx, 404 = "모델을 찾을 수 없습니다" | `BadRequestError`, `NotFoundError` = "모델을 찾을 수 없습니다" |
| TIMEOUT | 이름에 Timeout 이 든 httpx 예외 | `APITimeoutError` |
| NETWORK (일시) | httpx · httpx2 연결 예외 | `APIConnectionError` |

- `factory.py`: `PM_LLM_PROVIDER` 에 맞는 어댑터 1개만 만듦. 키가 없으면 `NoKeyRecommender` (요청 없이 NO_KEY)
- **메모 (설계와 다른 점)**: tech-stack-decisions 는 "Claude = `output_config.format` (JSON 스키마)" 였으나, 웹 검색 결과에는 인용이 항상 붙고 구조화 출력은 인용과 함께 쓰면 400 이라는 문서 (2026-11-27 확인) 에 따라 Claude 는 JSON 을 글로 받아 읽음. 응답 모양은 지시문의 JSON 예시 (prompt.py `RESPONSE_FORMAT`) 로 안내하고 프로그램이 다시 검증. 두 기능을 함께 쓸 수 있는지는 Claude live 시험으로 확인 가능
