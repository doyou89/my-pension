# 논리 컴포넌트 (Logical Components) — U3 recommendation

- 근거: [nfr-design-patterns.md](nfr-design-patterns.md) (RNP-01 ~ 22), [components.md](../../../inception/application-design/components.md) (C3 · C9 · C10 · C11 · C15 · C16 · C17), [core logical-components.md](../../core/nfr-design/logical-components.md) (LC-01 ~ 12)
- 외부 인프라 컴포넌트 (메시지 큐, 캐시 서버, 서킷 브레이커) 없음. 아래는 모두 **앱 안의 모듈**이고, 밖에 있는 것은 Gemini API · Claude API · 공공데이터포털뿐
- `RLC-nn` = U3 논리 컴포넌트, 괄호 안 = Application Design 컴포넌트

## 1. 목록

| ID | 논리 컴포넌트 | 책임 | 패턴 | 위치 (예정) |
| --- | --- | --- | --- | --- |
| RLC-01 | PromptBuilder (C9 보조) | 지시문 · 종목 표 (줄 형식) · 재요청 글 만들기. LLM 에 보내는 글을 만드는 유일한 곳 | RNP-08, RNP-11 | `recommendation/services/prompt` |
| RLC-02 | ResponseSchema (C15 공통) | 응답 JSON 스키마 1개, JSON → `RawRecommendation` 변환 (실패하면 `LlmFormatError`) | RNP-05 | `recommendation/adapters/llm/schema` |
| RLC-03 | RecommenderFactory (조립) | **(CR-1 개정)** 추천 시작 · 연결 확인 때 저장된 LLM 선택 (없으면 `.env` 처음 값) 으로 어댑터를 고름. 같은 선택이면 만들어 둔 것을 다시 씀. 키가 없으면 `NO_KEY` 만 내는 어댑터 | RNP-15, RNP-21, RNP-23 | `recommendation/adapters/llm/factory` (app 조립에서 호출) |
| RLC-04 | GeminiRecommender (C15) | P2 구현: `open_session` · `check`. 시도마다 새 요청, 생각 깊이 `HIGH`, 구조화 출력, 오류 분류, 사용량 | RNP-03, RNP-04, RNP-05, RNP-18 | `recommendation/adapters/llm/gemini` |
| RLC-05 | ClaudeRecommender (C15) | P2 구현: 대화 이어 보내기, 첫 시도 웹 검색 (최대 5회), 스트리밍 · 검색 단계 알림, 인정 주소 목록, 프롬프트 캐시, 오류 분류, 사용량 | RNP-03, RNP-04, RNP-05, RNP-09, RNP-14, RNP-18 | `recommendation/adapters/llm/claude` |
| RLC-06 | RetryExecutor + Deadline (C9 보조) | 마감 시각, 남은 시간 계산, 원인별 재시도 · 대기, 대기 중 취소 | RNP-01, RNP-02 | `recommendation/services/retry` |
| RLC-07 | RecommendationService (C9) | 추천 작업 흐름: 전송 전 검사 → 대화 열기 → 시도 (요청 → 정규화 · 검증 → 재요청) → 기록 저장. 진행 문구, 요약 로그 | RNP-01, RNP-07, RNP-09, RNP-13 | `recommendation/services/recommendation` |
| RLC-08 | UsageMeter + PriceTable (C9 보조) | 사용량 합산, Claude 예상 비용 계산, 모델별 가격표 | RNP-17 | `recommendation/domain/usage` |
| RLC-09 | RequestCounter (C17 U3) | `llm_request_count` 표 올리기 · 오늘 값 읽기 · 30일 지난 줄 지우기 | RNP-16 | `recommendation/adapters/repositories` |
| RLC-10 | DataGoKrClient (C16) | P3 구현: 기준일 탐색, 페이지 조회 (httpx 비동기, 30초 · 2번 재시도), 필드 대응표, 국채 이름 거르기, 요청 주소 로그 끄기 | RNP-06, RNP-08, RNP-12 | `recommendation/adapters/data_go_kr` |
| RLC-11 | U3 Repositories + 스키마 (C17 U3) | 종목 목록 (통째 교체 트랜잭션), 추천 기록 (최근 20건), 확정 포트폴리오, 요청 수. U3 SQL 스크립트를 SchemaMigrator 에 등록 | RNP-06, RNP-07, RNP-10 | `recommendation/adapters/repositories`, `recommendation/adapters/sql/` |
| RLC-12 | U3 TestSupport | 가짜 P2 (응답 순서 지정) · 가짜 P3 · 가짜 시계, 가짜 SDK · HTTP 응답, 어댑터 계약 테스트 묶음, 전송 내용 검사, `live` 표시 | RNP-11, RNP-19, RNP-20 | `tests/fakes/`, `tests/recommendation/` |

- 도메인 C3 (정규화 · 검증 · 위험 판정) 와 서비스 C10 (편집 · 확정) · C11 (종목 목록 · 검색) 은 Functional Design 그대로이며, 위 컴포넌트를 포트 (P2 · P3 · P4 · P5) 로만 씀
- 화면 (C13 의 U3 부분) 은 U1 WebShell (LC-10) 에 라우터를 등록하고 문구 표 (RNP-22) 를 씀

## 2. 연결 관계

```mermaid
flowchart TD
    W["화면 C13 (U3 라우터)"]
    J["LC-07 JobRunner"]
    RS["RLC-07 RecommendationService"]
    CS["C11 InstrumentCatalogService"]
    DM["도메인 C3 (정규화 · 검증)"]
    PB["RLC-01 PromptBuilder"]
    RE["RLC-06 RetryExecutor + Deadline"]
    F["RLC-03 RecommenderFactory"]
    G["RLC-04 GeminiRecommender"]
    C["RLC-05 ClaudeRecommender"]
    SC["RLC-02 ResponseSchema"]
    UM["RLC-08 UsageMeter + PriceTable"]
    RC["RLC-09 RequestCounter"]
    DG["RLC-10 DataGoKrClient"]
    RP["RLC-11 U3 Repositories"]
    DB["LC-02 Db"]
    ST["LC-01 Settings"]
    LG["LC-08 Logging (가림 필터)"]
    XG(["Gemini API"])
    XC(["Claude API"])
    XD(["공공데이터포털"])

    W -->|"작업 시작 · 상태 조회"| J
    J -->|"RECOMMEND"| RS
    J -->|"CATALOG"| CS
    RS --> PB
    RS --> RE
    RS --> DM
    RS --> UM
    RS -->|"P4"| RP
    RE -->|"P2"| G
    RE -->|"P2"| C
    RE --> RC
    F -.->|"설정에 따라 하나만 만듦"| G
    F -.-> C
    F --> ST
    G --> SC
    C --> SC
    G --> XG
    C --> XC
    CS -->|"P3"| DG
    CS -->|"P4"| RP
    DG --> XD
    RC --> DB
    RP --> DB
    ST -->|"키 값 등록"| LG
```

- 글로 풀면: 화면이 JobRunner 에 작업을 맡기고, 추천 작업은 RecommendationService 가 PromptBuilder 로 글을 만들어 RetryExecutor 를 거쳐 고른 어댑터 (Gemini 또는 Claude) 로 보냄. 응답은 도메인 C3 가 검증하고 결과는 U3 저장소에 저장. 목록 갱신 작업은 InstrumentCatalogService 가 DataGoKrClient 로 받아 저장소에 통째로 바꿔 넣음

## 3. 추천 1회의 호출 순서

| 순서 | 컴포넌트 | 하는 일 | 실패 시 |
| --- | --- | --- | --- |
| ① | RLC-07 | 조건 검증, 전송 전 검사 (숫자 8자리 이상), 종목 목록 읽기 | 작업을 시작하지 않음 (LLM 요청 0회) |
| ② | RLC-06 | 마감 시각 정함 (시작 + 180초) | — |
| ③ | RLC-01 | 지시문 · 종목 표 만들기 (1번만) | — |
| ④ | RLC-04 · 05 | 대화 열기 (`open_session`) | 키 없음 → `NO_KEY` |
| ⑤ | RLC-06 → RLC-09 → 어댑터 | 요청 수 올림 → 요청 보냄 (시간 제한 = 남은 시간) | 원인별 재시도 (RNP-02), 끝내 실패 → ⑧ 로 (FAILED) |
| ⑥ | RLC-02 → 도메인 C3 | JSON → `RawRecommendation` → 정규화 · 검증 | 형식 오류 · 위반 → ⑦ |
| ⑦ | RLC-07 | 위반이 있고 시도 < 3 이고 남은 시간 ≥ 30초면 재요청 글을 만들어 ⑤ 로 | 시간 부족 → `TIMEOUT` |
| ⑧ | RLC-08 → RLC-11 | 사용량 합산 · 예상 비용 → 추천 기록 저장 (트랜잭션 1개), 요약 로그 | 저장 실패 → 작업 FAILED, 이전 기록 유지 |

## 4. U3 가 U1 컴포넌트에 더하는 것

| U1 컴포넌트 | 더하는 것 |
| --- | --- |
| LC-01 Settings | `data_go_kr_key` (`PM_DATA_GO_KR_KEY`, `SecretStr`) 추가, `secret_values()` 에 포함. `llm_provider` · `llm_model` · `gemini_api_key` 는 추가돼 있음 |
| LC-04 SchemaMigrator | U3 SQL 스크립트: 종목 목록, 추천 기록, 확정 포트폴리오, `llm_request_count` |
| LC-07 JobRunner | 작업 종류 `RECOMMEND` (180초) · `CATALOG` (600초) 의 작업 함수 등록 |
| LC-08 Logging | `httpx` · `httpcore` · `google_genai` · `anthropic` 로거를 WARNING 으로, 포털 인증키의 주소 인코딩 모양을 가림 목록에 추가 |
| LC-10 WebShell | U3 라우터 · 템플릿 등록 |
| LC-12 TestSupport | 가짜 P2 · P3 · 시계, 계층 import 검사에 `google.genai` · `anthropic` · `httpx` 금지 규칙 (서비스 · 도메인 · 화면) |
| `pyproject.toml` | 실행 의존성 `google-genai` · `anthropic` · `httpx`, pytest 표시 `live` 와 기본 제외 |

## 5. 저장 구조 (U3 가 더하는 표, 이름은 Code Generation 에서 확정)

| 표 | 내용 | 패턴 |
| --- | --- | --- |
| 종목 목록 | 표준 코드 (기본 키), ISIN, 종목명, 종류, 기초지수 이름, 매수 가능 여부 · 제외 사유, 종가, 기준일, 시세 부가 정보 (등락률 · 순자산 · 수익률 · 만기) | RNP-06, RNP-08 |
| 목록 갱신 정보 | 마지막 갱신 시각, 기준일, 출처 (`RULE` · `BROKER`) | RNP-06 |
| 추천 기록 | 조건, 시도 목록 (JSON), 상태, 실패 원인, 제공자 · 모델, 시세 기준일, 사용량 · 예상 비용. 최근 20건 | RNP-07, RNP-17 |
| 확정 포트폴리오 | FD 의 TargetPortfolio · TargetLine | RNP-07 |
| `llm_request_count` | 날짜 (한국 시간), 제공자, 요청 수. 30일 보관 | RNP-16 |

- Functional Design 의 Instrument 에 시세 부가 정보 (등락률 · 순자산 · 수익률 · 만기) 가 더해짐 (Q2 A). 모두 공개 정보이며 LLM 전달과 화면 표시에만 씀

## CR-1 (2026-11-27) 추가 컴포넌트

| ID | 논리 컴포넌트 | 책임 | 패턴 | 위치 (예정) |
| --- | --- | --- | --- | --- |
| RLC-13 | LlmSelectionStore | 설정 표 `app_setting` 읽기 · 쓰기 (제공자 · 모델 2줄, 트랜잭션 1개), 스키마 버전 2 | RNP-23 | `recommendation/adapters/repositories` + `sql/recommendation_v2.sql`, 포트는 `recommendation/services/repositories` |
| RLC-14 | ModelCatalog (모델 목록) | 제공자별 모델 목록 · 표시 이름 · 설명 · 웹 검색 지원, 모델 이름 형식 검사, 기본 모델 | RNP-24 | `recommendation/domain/llm_models` |

- RecommendationService (C9) 는 어댑터 1개 대신 "선택을 읽어 어댑터를 주는 것" (RLC-03) 을 받음. `llm_status` · `start` · `check_connection` 이 그때그때 받아 씀
- 화면: `POST /settings/llm` 추가, 설정 화면 LLM 카드에 선택 칸 (frontend-components CR-1 절)
- U1 `Settings.llm_provider` · `llm_model` 은 그대로 (뜻만 "처음 값" 으로 바뀜), `app.py` 조립에서 저장소 · 팩토리를 서비스에 넘김
- 새 표:

| 표 | 내용 | 근거 |
| --- | --- | --- |
| `app_setting` | 이름 (기본 키), 값, 고친 시각. 지금은 `llm_provider` · `llm_model` 2줄만 | RNP-23 |
