# NFR Requirements 계획 — U3 recommendation

- 입력: [recommendation functional-design](../recommendation/functional-design/) (domain-entities, business-rules, business-logic-model, frontend-components), [requirements.md](../../inception/requirements/requirements.md) (U3 NFR: NFR-3 LLM 미전송, NFR-5a 추천 180초, NFR-8, NFR-9, NFR-12), [core nfr-requirements](../core/nfr-requirements/) (앱 공통 CNFR 은 그대로 따름)
- 산출물: `aidlc-docs/construction/recommendation/nfr-requirements/` — nfr-requirements.md, tech-stack-decisions.md
- 공통 기술 스택 (Python 3.13 · uv · FastAPI · Jinja2 · htmx · sqlite3 · pytest · ruff) 은 core 에서 확정. 여기서는 U3 고유 항목 (LLM API 호출, 공공데이터포털 목록 조회) 만 정함
- **2차 개정 (2026-11-27)**: Question 1 답변 = "Gemini API 무료 등급" (Claude 대신 사용). 1-1절 (Gemini 확인 사실) · 1-2절 (바꿀 부분 검토) 을 추가하고 Question 2 이후를 Gemini 기준으로 다시 씀
  - 1차 질문 (Claude 기준 14개) 에 적으신 답: Q1 "Gemini API 무료 등급", Q2 A (생각 깊이 보통), Q3 A (웹 검색 첫 시도 최대 5회). Q2 답은 아래 Question 5 에 옮겨 적었고, Q3 답은 무료 등급에서 웹 검색을 쓸 수 없어 Question 3 으로 다시 여쭙니다

## 1. 확인한 사실 (2026-11-27)

| 항목 | 결과 |
| --- | --- |
| 공공데이터포털 ETF 시세 API (`GetSecuritiesProductInfoService/getETFPriceInfo`) | 주소 응답 확인. 키 없이 호출 → `SERVICE_KEY_IS_NULL` (HTTP 401) |
| 공공데이터포털 채권 시세 API (`GetBondSecuritiesInfoService/getBondPriceInfo`) | 위와 같음 |
| 인증키를 넣은 시험 호출 | `.env` 에 키를 넣고 호출 → 두 API 모두 HTTP 403 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR` (등록되지 않은 서비스키). 포털에서 두 API 활용 신청이 승인됐는지 확인 필요 (승인 직후에는 반영까지 시간이 걸릴 수 있음). 건수 · 기준일 · 필드 확인은 아직 못 함 |

## 1-1. Gemini API 확인 사실 (2026-11-27, Google 공식 문서 기준)

| 항목 | 결과 |
| --- | --- |
| 무료 등급에서 쓸 수 있는 모델 | `gemini-4-hydrogen` · `gemini-3.8-flash` · `gemini-3.6-flash` · `gemini-3.5-flash-lite` (입력 · 출력 무료). `gemini-4-carbon` · `argon` · `neon` 은 무료 등급에서 못 씀 |
| **무료 등급의 Google 검색 연동** | **못 씀** — 위 무료 모델 4개 모두 "Not available". 예전 `gemini-2.5-flash` 는 무료 검색이 됐지만 2026-12-01 부터 `gemini-3.5-flash-lite` 로 자동 전환됨 |
| 유료 등급의 Google 검색 연동 | 월 5,000회 무료, 이후 1,000회당 $14 (하루 1,500회 한도). 유료 등급은 토큰 요금이 붙음 (예: `gemini-3.8-flash` 입력 $0.75 / 출력 $3.75, 2027-01-01 부터 $1.50 / $7.50, 100만 토큰당) |
| 무료 등급의 입력 내용 사용 | **Google 이 제품 개선에 사용함** ("Content used to improve our products"). 유료 등급은 사용하지 않음 |
| 무료 등급 요청 한도 (분당 · 하루) | 문서에 모델별 숫자가 없음 ("AI Studio 에서 확인"). 한도를 넘으면 HTTP 429 `RESOURCE_EXHAUSTED`, 하루 한도는 태평양 시간 자정 (한국 시간 오후 4 ~ 5시) 에 초기화. 한도는 키가 아니라 프로젝트 단위 |
| 구조화 출력 (JSON 스키마) | Gemini 3 · 4 계열에서 지원, 도구와 함께 쓸 수 있음. 스키마의 길이 제한 (`minLength` 등) 은 강제되지 않아 프로그램 검증이 필요 |
| Python SDK | `google-genai` (`from google import genai`, `genai.Client()`), API 키 환경 변수 `GEMINI_API_KEY`. 토큰 사용량은 응답의 `usage` 에 있음 |
| 문서로 확인 못 한 것 | 무료 한도 숫자, 생각 깊이 (thinking) 설정 이름, SDK 의 시간 제한 · 자동 재시도 설정, 한국에서의 무료 등급 제한 여부 → NFR Design 에서 키를 넣고 시험 호출로 확인 |

## 1-2. Claude → Gemini 전환으로 바꿀 부분 (검토 결과)

아래는 **답변을 받은 뒤** 한꺼번에 고칩니다 (지금은 고치지 않음). 지난 계획 · 질문 파일과 audit.md 는 기록이므로 그대로 둡니다.

| 대상 | 바꿀 내용 | 영향을 주는 질문 |
| --- | --- | --- |
| [requirements.md](../../inception/requirements/requirements.md) | 개요 · FR-4.3 · NFR-1 · NFR-3 · NFR-12 의 "Claude API" → Gemini API. 가정 ("사용량 요금은 사용자가 부담") → 무료 등급 · 한도 · 입력 내용이 제품 개선에 쓰임. 변경 이력 ④ 추가 | Q1 (결정됨) |
| requirements.md **FR-4.4 (웹 검색) · FR-4.6 (출처 표시) · NFR-5a · 위험 항목** | 무료 등급에서 웹 검색이 안 되므로 Question 3 답에 따라 삭제 · 대체 · 유지가 갈림 | **Q3** |
| [stories.md](../../inception/user-stories/stories.md) · personas.md | US-09 제목 · AC3 ("Claude API 키"), US-10-AC3 · AC4 (전송 안내 문구). **US-10-AC1 (진행 문구 "웹 검색 중") · US-10-AC5 (웹 검색 출처 1개 이상) · US-14-AC2** 는 Q3 에 따라 | Q1, **Q3** |
| Application Design 5개 파일 (application-design · components · component-dependency · component-methods · unit-of-work 계열) | C15 `ClaudeRecommender` → `GeminiRecommender` (Google GenAI SDK), P5 `anthropic_api_key()` → `llm_api_key()`, 그림의 "Claude" 표기. 포트 P2 `LlmRecommenderPort` 는 그대로 (제공자와 무관하게 설계돼 있음) | Q1 |
| [recommendation FD](../recommendation/functional-design/) | BR-PRIV-01 · 05, BR-MSG-02, BR-FB-01 · 03 (문구의 "Claude", `ANTHROPIC_API_KEY`), 화면 문구 2곳. **BR-REC-09 (출처 없으면 재요청) · BR-REC-14 (진행 문구) · `sources` 필드** 는 Q3 에 따라. BR-FB-01 에 `QUOTA` (무료 한도 초과) 원인 추가는 Q6 에 따라 | Q1, **Q3**, Q6 |
| core 문서 (tech-stack-decisions · nfr-requirements · repository-summary) | "Anthropic SDK" · `ANTHROPIC_API_KEY` 언급 5곳 | Q1 |
| **core 코드 (이미 완료된 unit)** | `core/adapters/settings.py` 의 `anthropic_api_key` → `llm_api_key` (환경 변수 `GEMINI_API_KEY`), `core/ports/external.py` 주석, `tests/core/adapters/test_backup_settings_logging.py`, `.env.example`, `README.md`. 고친 뒤 core 테스트 전체 재실행 | Q1 |
| 추적 점검 결과 (`verification/phase-check-inception.md`) | 요구 · 스토리 문구가 바뀌므로 문서 수정 후 `/traceability-check inception` 재실행 권장 | — |

- 구조 영향은 작음: LLM 호출은 포트 P2 뒤의 어댑터 하나 (C15) 에만 있고, 검증 · 재요청 · 기록 · 화면 로직은 제공자와 무관
- **가장 큰 영향은 웹 검색**: 요구 FR-4.4 와 AC (US-10-AC5) 를 무료 등급으로는 그대로 지킬 수 없음 → Question 3 에서 결정

## 2. 인증키 넣기 (질문 아님, 준비 사항)

### 2-1. 공공데이터포털
- `.env` 의 `PM_DATA_GO_KR_KEY` 는 이미 넣었음. 시험 호출이 403 (등록되지 않은 서비스키) 이므로, 포털 마이페이지에서 "금융위원회_증권상품시세정보" 와 "금융위원회_채권시세정보" **두 API 모두** 활용 신청 · 승인 상태인지 확인해 주세요

### 2-2. Gemini API 키
1. [Google AI Studio](https://aistudio.google.com/apikey) 에서 API 키를 만듭니다 (결제 수단을 등록하지 않으면 무료 등급)
2. `.env` 에 아래 한 줄을 넣고 `=` 뒤에 키를 붙여 넣습니다

   ```
   GEMINI_API_KEY=
   ```

3. 키 값을 채팅에 붙여 넣지 마세요. `.env` 는 버전 관리에서 빠져 있고, 시험 호출 때 저는 파일에서 읽기만 하고 값을 출력하지 않습니다
4. AI Studio 의 사용량 화면에서 고른 모델의 무료 한도 (분당 · 하루 요청 수) 를 볼 수 있습니다

## 3. 실행 체크리스트

- [x] 3.1 질문 답변 반영 · 모호한 답 확인 (Q15 B → 명확화 C1 B · C2 C + 선택 가능 · C3 A)
- [x] 3.2 Claude → Gemini 전환 반영 (1-2절 표): requirements · stories · Application Design · FD (recommendation) · core 문서 · core 코드, core 테스트 재실행 — Q15 B · C1 B 에 따라 "교체" 가 아니라 "Gemini 기본 + Claude 선택" 으로 반영 (`anthropic_api_key` 유지, `gemini_api_key` · `llm_provider` · `llm_model` 추가). ruff 통과, pytest 150개 통과
- [ ] 3.3 공공데이터포털 시험 호출 (키 사용): ETF · 국채 건수, 최신 기준일, 필드 (단축코드 · 종목명 · 종가 · 순자산 등), 페이지 크기 — **못 함 (2026-11-27 3회 시도 모두 HTTP 403 등록되지 않은 서비스키). NFR Design 으로 넘김** (nfr-requirements.md 9절)
- [x] 3.4 nfr-requirements.md: 성능 · 신뢰성 · 보안 (LLM 전송 범위 · 비밀 키 · 무료 등급 데이터 사용) · 사용 한도 · 유지보수성 · 사용성 측정 기준 (`RNFR-*`)
- [x] 3.5 tech-stack-decisions.md: Google GenAI SDK · 모델 · 응답 형식 · 웹 검색 처리 · 시간 제한 · 재시도 · HTTP 클라이언트, 각 근거와 대안
- [x] 3.6 점검: U3 NFR (NFR-3, 5a, 8, 9, 12) 이 모두 들어갔는지, 결정마다 근거가 있는지 (nfr-requirements.md 8절 대응 표)

## 4. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1 (기술 스택 — LLM 제공자) — 결정됨
추천에 어떤 LLM 을 쓸까요?

[Answer]: X) Gemini API 무료 등급 (Claude 대신 사용, 2026-11-27 결정)

## Question 2 (기술 스택 — Gemini 모델)
무료 등급 모델 중 무엇을 쓸까요? (모델별 무료 한도 숫자와 추천 품질은 문서로 확인하지 못해, NFR Design 의 시험 호출에서 확인합니다)

A) **설정에서 고를 수 있게, 기본 `gemini-4-hydrogen` (권장)**: 최신 Gemini 4 계열 중 무료로 쓸 수 있는 유일한 모델이고 공식 시작 문서의 기본 예시. `.env` 의 `PM_LLM_MODEL` 로 다른 무료 모델로 바꿀 수 있어, 한도나 품질이 맞지 않으면 코드 수정 없이 교체

B) `gemini-3.8-flash` 고정: Flash 계열의 최신. 가격표에 "2026-12-31 까지" 라는 기간 표시가 있어 그 뒤 조건이 바뀔 수 있음

C) `gemini-3.5-flash-lite` 고정: 가장 가벼운 모델. 빠르지만 규칙 위반 · 형식 오류가 가장 많을 것으로 예상

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (기능 범위 — 웹 검색) ★ 요구사항 변경
무료 등급에서는 Google 검색 연동을 쓸 수 없습니다. FR-4.4 ("LLM 이 추천 시점에 웹 검색으로 최근 시장 상황 · ETF 정보를 찾아본다") 와 US-10-AC5 ("웹 검색 출처 1개 이상") 를 어떻게 할까요? (1차 질문에서는 "웹 검색 첫 시도 최대 5회" 를 고르셨습니다)

A) **웹 검색을 빼고, 프로그램이 공공데이터포털 시세 정보를 목록과 함께 넘김 (권장)**: 완전 무료. 매수 가능 목록의 종목마다 종가 · 등락률 · 순자산 · 기초지수 같은 숫자를 붙여 보내고 (실제 필드는 3.3 시험 호출로 확인), LLM 은 그 안에서 고름. FR-4.4 → "프로그램이 넘긴 시세 정보 (기준일 표시) 를 근거로 추천", 출처 표시 → "근거 데이터: 공공데이터포털 (기준일)", "출처 없으면 재요청" 규칙 (BR-REC-09) 삭제. 뉴스 · 시장 해설 같은 최신 소식은 반영되지 않음

B) 유료 등급으로 바꿔 Google 검색 연동 사용: 요구사항을 그대로 지킴. Google 에 결제 수단을 등록해야 하고 토큰 요금이 붙음 (`gemini-3.8-flash` 기준 1회 약 $0.02 ~ 0.05, 2027 년부터 약 2배). 검색은 월 5,000회까지 무료. 입력 내용이 제품 개선에 쓰이지 않음. 이 경우 "무료 등급" 결정 (Q1) 을 "Gemini 유료 등급" 으로 바꿈

C) 웹 검색을 빼고 LLM 이 학습한 지식만으로 추천: 가장 단순하지만 근거 숫자가 없어 오래된 정보로 추천할 수 있음

D) A 로 시작하되 설정으로 검색을 켤 수 있게 (`PM_LLM_WEB_SEARCH`, 기본 꺼짐): 나중에 유료 등급 키로 바꾸면 검색 사용 (첫 시도 최대 5회). 두 경로를 모두 구현 · 테스트해야 해 작업량 증가

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (보안 — 무료 등급의 입력 내용 사용)
무료 등급은 보낸 내용 (추천 조건 문구 · 매수 가능 목록 · LLM 응답) 을 Google 이 제품 개선에 사용합니다. 보유 종목 · 금액 · 계좌번호는 애초에 보내지 않습니다 (NFR-3).

A) **받아들이고, 요청문 칸 옆 안내에 명시 (권장)**: "입력 내용은 외부 LLM (Google Gemini) 으로 전송되며, 무료 등급에서는 Google 이 제품 개선에 사용할 수 있습니다. 개인 정보를 적지 마세요"

B) 받아들이되 안내는 지금처럼 "외부 LLM 으로 전송됩니다" 까지만

C) 받아들일 수 없음 → 유료 등급 (Question 3 의 B) 또는 다른 제공자를 다시 검토

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (성능 — 생각 깊이)
Gemini 가 답하기 전에 얼마나 깊이 생각하게 할까요? (설정 이름과 단계는 시험 호출 때 확인)

A) **모델 기본값 (권장)**: 따로 설정하지 않음. 180초 안에 재요청 2번이 들어가는지 시험 호출로 확인하고, 모자라면 NFR Design 에서 낮춤

B) 높음: 규칙 준수가 나아질 수 있지만 느려지고, 무료 한도 (분당 토큰) 를 더 빨리 씀

C) 낮음: 빠르지만 규칙 위반 · 형식 오류가 늘 수 있음

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 6 (신뢰성 — 무료 한도 초과 · 일시 오류)
Gemini API 가 한도 초과 (429 `RESOURCE_EXHAUSTED`) 나 일시 오류 (서버 오류 5xx, 연결 끊김) 를 내면 어떻게 할까요? (형식 · 규칙 위반 재요청 3회와는 별개)

A) **한도 초과는 따로 안내, 일시 오류는 2번 재시도 (권장)**: 429 는 20초 기다려 1번만 다시 시도하고 (분당 한도일 수 있으므로), 또 429 면 새 원인 `QUOTA` "무료 사용 한도를 넘었습니다. 잠시 후 또는 한국 시간 오후 5시 이후 다시 시도하세요" 로 끝냄. 5xx · 연결 끊김은 대기 시간을 늘려 가며 2번 재시도 후 `NETWORK` · `API` 오류. 인증 오류는 재시도 없이 `AUTH`. 모든 재시도는 180초 안에서만

B) 429 도 일반 `API` 오류로 처리 ("Gemini API 오류가 발생했습니다"), 일시 오류 재시도는 A 와 같음

C) 재시도 없음 (바로 오류 화면, 사용자가 다시 요청)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7 (사용성 — 사용량 표시)
무료 등급이라 요금 표시는 필요 없어졌습니다. 사용량을 어떻게 보여줄까요?

A) **결과 화면에 이번 추천의 토큰 사용량과 "오늘 요청 n회" 표시, 기록에도 저장 (권장)**: 하루 한도에 얼마나 가까운지 가늠할 수 있음. 정확한 남은 한도는 AI Studio 에서 확인 (API 가 남은 한도를 알려 주지 않음)

B) A + 하루 요청 수 한도 설정 (`PM_LLM_DAILY_LIMIT`, 기본값 없음). 넘으면 추천 요청을 막음 (나중에 유료 등급으로 바꿨을 때 과금 방지용)

C) 표시 없음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8 (성능 — 추천 시간 제한)
NFR-5a 는 "전체 180초 넘으면 중단" 입니다. 시도마다 시간을 어떻게 나눌까요?

A) **전체 180초만 지킴 (권장)**: 첫 시도에 남은 시간을 다 쓸 수 있고, 재요청은 남은 시간이 30초 미만이면 하지 않고 "시간 부족으로 재요청 못 함" 으로 끝냄 (FR-4.13 처리). 진행 상태는 단계 (추천 생성 중 · 검증 중 · 재요청 n/2) 로 표시

B) 시도마다 60초 (3번 × 60초 = 180초). 시간 예측은 쉽지만 응답이 길면 첫 시도가 잘림

C) 전체를 300초로 늘림 (NFR-5a 변경, `PM_RECOMMEND_TIMEOUT_S` 기본값 변경)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9 (신뢰성 — 응답 형식 강제)
추천안을 받는 형식을 어떻게 할까요?

A) **구조화 출력 (JSON 스키마) 으로 받고 프로그램이 다시 검증 (권장)**: 형식 오류가 크게 줄어듦. Gemini 는 스키마의 길이 제한 등을 강제하지 않으므로 종목코드 형식 · 비중 합계 · 추천 이유 길이는 프로그램이 검증 (FD 규칙 그대로). Question 3 이 B · D 면 출처 URL 은 그 시도의 검색 결과에 실제로 있던 주소만 인정

B) 일반 텍스트 (JSON) 로 받고 프로그램이 파싱 · 검증 (형식 오류 재요청에 의존)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10 (보안 · 유지보수성 — 로그에 남길 내용)
Gemini 요청 · 응답을 로그 파일에 어디까지 남길까요?

A) **요약만 (권장)**: 시각 · 모델 · 시도 번호 · 토큰 사용량 · 소요 시간 · 결과 (성공 · 위반 종류 · 오류 종류). 요청 문구와 응답 본문은 로그에 남기지 않음 (추천 기록 DB 에는 FD 대로 저장)

B) A + 요청 문구 · 응답 본문 전체를 DEBUG 수준으로 (기본 설정에선 안 남고, 문제 조사 때만 켬)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 11 (기술 스택 — 공공데이터포털 조회)
종목 목록 갱신 (CATALOG 작업) 을 어떻게 구현할까요?

A) **`httpx` (이미 테스트용으로 설치됨, 실행 의존성으로 옮김) 로 1,000건씩 페이지 조회, 최신 기준일 자동 탐색 (권장)**: 오늘부터 하루씩 거슬러 최대 10일 안에서 데이터가 있는 가장 최근 날짜 사용 (공휴일 · 반영 지연 대비). 요청마다 30초 제한, 실패한 페이지는 2번 재시도, 하나라도 끝내 실패하면 갱신 전체 취소 (기존 목록 유지)

B) A 와 같되 표준 라이브러리 `urllib` 사용 (의존성 추가 없음, 코드 조금 더 김)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 12 (기능 범위 — 국채 범위)
채권 시세 API 에서 어떤 채권을 "국채" 로 매수 가능 목록에 넣을까요? (FD Q2 · Q5: 국채 = 안전자산)

A) **이름이 "국고" 로 시작하는 국고채권 (물가연동국고채 포함) (권장)**: 퇴직연금 DC 에서 흔히 사는 국채. 국민주택채권 · 재정증권 · 지방채 · 특수채 (예: 산금채) 는 제외

B) A + 제1종 국민주택채권

C) 국채가 아니어도 채권 시세 API 의 상장 채권 전부 (회사채 포함, 위험 · 안전 구분은 FD 규칙대로 사용자가 조정)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 13 (성능 — 종목 목록 갱신 시간)
"종목 목록 갱신" 버튼을 눌렀을 때 목표 시간을 어떻게 둘까요? (작업 시간 제한 `PM_CATALOG_TIMEOUT_S` 600초는 core 에서 정함)

A) **60초 이내 목표, 600초 넘으면 중단 (권장)**: ETF 약 1,000건 + 채권 수천 건 = 페이지 수십 번 호출 예상. 진행 상태는 "ETF n/N 페이지 · 채권 n/N 페이지" 로 표시, 취소 가능

B) 목표 없음 (600초 제한만)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 14 (유지보수성 — 테스트 방식)
Gemini · 공공데이터포털 같은 외부 호출을 어떻게 테스트할까요?

A) **자동 테스트는 외부 호출 없이 가짜 (fake) 포트로, 실제 호출 시험은 별도 표시 (`-m live`) 로 기본 실행에서 빠짐 (권장)**: 기본 `pytest` 는 인터넷 · 키 없이 통과. US-10-AC3 (보유 정보 미전송) 은 실제 SDK 에 넘기는 요청 내용을 가로채 검사. live 시험은 사용자가 원할 때만 실행 (무료 한도에서 요청 몇 회를 씀)

B) 자동 테스트만 (실제 호출 시험 없음, 실제 동작은 화면에서 수동 확인)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 15 (유지보수성 — 제공자 교체 대비)
나중에 Claude 등 다른 LLM 으로 다시 바꿀 가능성에 어떻게 대비할까요?

A) **Gemini 어댑터 하나만 만듦 (권장)**: 포트 P2 (`LlmRecommenderPort`) 뒤에 있으므로 나중에 어댑터 파일 하나를 추가하면 교체 가능. 설정 이름은 제공자와 무관하게 둠 (`PM_LLM_MODEL`, 코드 안에서는 `llm_api_key`)

B) 지금 Claude · Gemini 어댑터를 둘 다 만들고 `PM_LLM_PROVIDER` 로 선택: 바로 바꿔 쓸 수 있지만 작업량 · 테스트 약 2배, SDK 의존성 2개

X) Other (please describe after [Answer]: tag below)

[Answer]: B
