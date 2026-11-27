# NFR Design 계획 — U3 recommendation

- 입력: [nfr-requirements.md](../recommendation/nfr-requirements/nfr-requirements.md) (RNFR 46개), [tech-stack-decisions.md](../recommendation/nfr-requirements/tech-stack-decisions.md), [recommendation functional-design](../recommendation/functional-design/), [core nfr-design](../core/nfr-design/) (NP-01 ~ 23, LC-01 ~ 12)
- 산출물: `aidlc-docs/construction/recommendation/nfr-design/` — nfr-design-patterns.md, logical-components.md
- 깊이: standard. U3 는 외부 호출 (LLM 2종, 공공데이터포털) 이 있어 재시도 · 시간 배분 · 전송 범위 검사 패턴이 필요. 큐 · 캐시 서버 · 서킷 브레이커 같은 인프라 컴포넌트는 두지 않음 (로컬 단일 사용자, 추천은 하루 수회)

## 1. 시험 호출 결과 (2026-11-27)

| 항목 | 결과 | 설계 반영 |
| --- | --- | --- |
| Gemini 무료 등급 호출 (한국) | **성공**. `gemini-4-hydrogen`, 지어낸 종목 표 1,040줄 (ETF 1,000 + 국채 40, 줄마다 코드 · 이름 · 종류 · 종가 · 등락률 · 순자산) | 한국에서 무료 등급 사용 가능 확인 |
| 응답 시간 (생각 깊이 높음) | **14.1초** (1회 측정). 입력 39,590 토큰, 출력 729, 생각 1,961 | 180초 안에 3번 시도가 충분히 들어감 → RNFR-PERF-04 의 걱정 (첫 시도 150초 초과) 은 해당 없음. 시간 제한 · 생각 깊이 그대로 |
| 응답 품질 | 구조화 출력 (JSON 스키마) 통과, 종목 7개 · 비중 합계 100 · 위험자산 60 · 표에 없는 코드 0개 | 첫 시도 통과 가능성 높음. 프로그램 재검증은 그대로 유지 |
| Gemini 생각 깊이 설정 | `ThinkingConfig(thinking_level="HIGH")` (값: MINIMAL · LOW · MEDIUM · HIGH · XHIGH) | 높음 = `HIGH` |
| Gemini 시간 제한 · 재시도 | 시간 제한 = `HttpOptions(timeout=밀리초)`. 재시도 설정 (`retry_options`) 을 주지 않으면 **재시도 안 함** (SDK 기본) | RNFR-REL-05 충족 (설정 없이). 시간 초과는 httpx 예외로 옴 → `TIMEOUT` · `NETWORK` 로 분류 |
| Gemini 오류 모양 | 틀린 키 = HTTP **400** `INVALID_ARGUMENT` + "API key not valid" (401 이 아님). 사용량 = `usage_metadata` 의 `prompt_token_count` · `candidates_token_count` · `thoughts_token_count` | 400 중 키 오류 문구 · 사유만 `AUTH`, 나머지 400 은 `API` |
| Claude SDK | `AsyncAnthropic(max_retries=0)` 으로 자동 재시도 끔 (기본 2). 예외 클래스: `AuthenticationError` · `RateLimitError` · `APIConnectionError` · `APITimeoutError` · `InternalServerError` 등 | 오류 분류 표에 반영. 실제 호출은 하지 않음 (요금 발생, live 시험으로 넘김) |
| Gemini 무료 한도 숫자 | 확인 못 함 (시험 3회에서 429 없음). 숫자는 AI Studio 사용량 화면에서만 확인 가능 | 한도는 숫자로 가정하지 않고 429 처리 (RNFR-REL-01) 로만 대응 |
| **공공데이터포털** | **4번째 시도도 HTTP 403 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`** (ETF · 채권 모두) | 응답 필드 · 건수 미확인 → Question 6 |

- 쓴 SDK 버전 (시험용 임시 설치, 프로젝트 의존성은 아직 안 바꿈): `google-genai` 3.6.1, `anthropic` 2.14.0
- Claude 예상 비용 보정: 종목 표 전부 (약 4만 토큰) 를 넘기면 Opus 5.5 입력만 시도당 약 $0.16. 웹 검색 결과 · 생각 · 출력까지 합치면 **1회 약 $0.3 ~ 0.6** (NFR Requirements 의 $0.15 ~ 0.35 보다 큼). 산출물에서 고쳐 적음

## 2. 범주별 평가

| 범주 | 해당 여부 | 근거 | 질문 |
| --- | --- | --- | --- |
| 복원력 (Resilience) | 해당 | 재요청 · 재시도 · 180초 배분 (RNFR-REL-01 ~ 05, PERF-01 · 02), 목록 갱신 전부 아니면 안 함 (REL-08), 포털 미승인 | Q3, Q6 |
| 확장성 (Scalability) | **질문 없음** | 사용자 1명, 종목 1,000 ~ 2,000개, 추천 하루 수회 (RNFR-SCAL-01). 확장 패턴 불필요 → 설계에 기록만 | — |
| 성능 (Performance) | 해당 | 종목 표 크기가 응답 시간 · 무료 한도 · Claude 비용을 정함 (RNFR-PERF-01, USE-02) | Q1, Q2 |
| 보안 (Security) | 해당 (질문은 Q2 에 포함) | 전송 범위 (RNFR-SEC-01) 는 "LLM 에 넘길 시세 필드" 로 확정. 키 가림 · 주소 가림 · 링크 검사는 NFR Requirements 에서 방식이 정해져 패턴만 기록 | Q2 |
| 논리 컴포넌트 | 해당 | 요청 수 집계 저장 위치, 연결 확인 방식, 어댑터 내부 구조 | Q3, Q4, Q5 |

## 3. 질문 없이 정하는 것 (구현 방식)

- **재시도 관리**: 서비스 쪽 한 곳 (재시도 실행기) 에서 관리. 일시 오류 대기 = 2초 → 6초 (± 무작위 20%), 한도 초과 대기 = 20초 1번. 대기 전 남은 시간을 확인 (RNFR-REL-04)
- **시간 배분**: 작업 시작 때 마감 시각을 정하고, 요청마다 SDK 시간 제한 = 남은 시간. 전체 제한은 U1 JobRunner (LC-07) 가 한 번 더 겁
- **Claude 호출**: 스트리밍으로 받고, 웹 검색이 시작되면 진행 문구를 "웹 검색 중" 으로 바꿈. 종목 표는 프롬프트 캐시 대상으로 표시해 재요청 비용을 줄임
- **출처 검사 (Claude)**: 응답의 웹 검색 결과 블록에서 주소를 모아 두고, 추천이 든 출처 중 그 안에 있고 `http(s)` 인 것만 남김 (RNFR-REL-07 · SEC-08)
- **주소 속 인증키 가림**: 공공데이터포털 인증키는 요청 주소에 들어가므로 httpx 의 요청 로그 (INFO) 를 끄고 (WARNING 으로), 키를 U1 가림 필터 (LC-08) 에 등록
- **종목 목록 조회**: 페이지를 차례로 (동시 요청 없음) 받음. 승인 뒤 채권 API 의 이름 조건 (`국고` 로 시작) 이 되면 써서 페이지 수를 줄임
- **전송 범위 검사**: 프롬프트를 만드는 곳을 한 군데 (PromptBuilder) 로 두고, 입력 타입에 잔고 · 계좌 정보가 아예 없게 함. 두 어댑터는 그 결과만 보냄
- **캐시 · 큐 · 서킷 브레이커**: 두지 않음

## 4. 실행 체크리스트

- [x] 4.1 NFR Requirements 분석, 시험 호출 (Gemini 성공, 공공데이터포털 403)
- [x] 4.2 질문 답변 반영 · 모호한 답 확인 (Q1 ~ Q6 모두 A, 모호한 답 없음)
- [x] 4.3 nfr-design-patterns.md (RNP-01 ~ 22): RNFR 마다 대응 패턴 (시간 배분, 재시도 실행기, 오류 분류, 구조화 출력 + 재검증, 프롬프트 구성 · 전송 범위, 출처 검사, 키 · 주소 가림, 사용량 · 비용 집계, 목록 갱신 전부 아니면 안 함 · 기준일 탐색, 계약 테스트 · live 표시)
- [x] 4.4 logical-components.md (RLC-01 ~ 12): U3 논리 컴포넌트 (PromptBuilder, 응답 스키마, GeminiRecommender · ClaudeRecommender, 어댑터 선택, 재시도 실행기, 가격표 · 비용 계산, 요청 수 집계, 공공데이터포털 클라이언트, U3 저장소 · 스키마, 가짜 구현) 와 U1 컴포넌트 (LC-01 · 02 · 04 · 07 · 08) 연결
- [x] 4.5 NFR Requirements 문서의 "NFR Design 확인" 항목 갱신 (생각 깊이 설정 이름, 재시도 설정, 응답 시간, Claude 예상 비용)
- [x] 4.6 점검: RNFR 46개마다 패턴 · 컴포넌트가 1개 이상 대응 (nfr-design-patterns.md 7절). FD 의 P2 서명을 `open_session` · `attempt` 로 고침

## 5. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1 (성능 · 사용 한도 — LLM 에 넘길 종목 범위)
매수 가능 종목 (레버리지 · 인버스를 뺀 ETF 약 1,000개 + 국채) 을 LLM 에 얼마나 넘길까요? 시도 1번마다 표 전체를 다시 보냅니다.

A) **전부 넘김 (권장)**: 시험에서 1,040줄 = 입력 약 4만 토큰, 14초, 규칙 위반 없음. 작은 ETF 도 추천 후보가 됨. Gemini 는 무료 (3번 시도면 1분에 약 12만 토큰 — 무료 한도 숫자를 몰라 429 가 날 수 있고, 그때는 20초 뒤 1번 재시도). Claude Opus 는 1회 약 $0.3 ~ 0.6

B) 순자산이 큰 ETF 300개 + 국채만 넘김: 토큰 · Claude 비용이 약 1/3. 작은 ETF 는 LLM 추천에 안 나옴 (편집 화면에서 직접 추가는 가능). 순자산 필드는 공공데이터포털 승인 뒤 확인 필요

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (성능 · 보안 — LLM 에 넘길 시세 필드)
종목마다 코드 · 이름 · 종류 외에 어떤 공개 시세 정보를 넘길까요? (필드 이름은 공식 명세 기준이며 승인 뒤 실제 응답으로 확인)

A) **ETF: 종가 · 등락률 · 순자산총액 · 기초지수 이름 / 국채: 종가 · 수익률 · 만기 (권장)**: 기초지수 이름으로 무엇을 따르는 ETF 인지, 순자산으로 규모를 알 수 있음. 줄마다 토큰이 조금 늘어남 (표 전체 약 5만 토큰)

B) 종가 · 기준일만: 토큰이 가장 적음. LLM 이 종목 이름만 보고 성격을 짐작

C) A + 거래량 · 거래대금 · 시가총액: 유동성 판단에 도움, 토큰이 더 늘어남 (약 6만 토큰)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (복원력 · 논리 컴포넌트 — 재요청 보내는 방식)
규칙 위반으로 다시 요청할 때 (최대 2번) 어떻게 보낼까요?

A) **Gemini 는 매번 새 요청 (지시 + 종목 표 + 직전 초안 요약 + 위반 메시지), Claude 는 같은 대화를 이어 보냄 (권장)**: Claude 는 첫 시도의 웹 검색 결과가 대화에 남아 있어야 재요청에서 출처를 다시 쓸 수 있음. Gemini 는 검색이 없어 새 요청이 가장 단순. 어댑터가 추천 1회 동안의 대화를 기억하는 객체를 둠 (서비스는 차이를 모름)

B) 두 제공자 모두 매번 새 요청: 구조가 가장 단순. Claude 재요청은 검색 결과를 잃어 출처를 새로 댈 수 없음 → 재요청에서는 첫 시도에서 인정된 출처 목록을 글로 다시 넘겨야 함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (논리 컴포넌트 — "오늘 요청 n회" 집계)
결과 화면의 "오늘 요청 n회" 는 무엇을 어디서 셀까요?

A) **날짜별 요청 수 표를 따로 둠 (권장)**: LLM 으로 요청을 보낼 때마다 (재요청 · 재시도 · 실패한 요청 포함) 제공자별로 1씩 올림. 무료 한도와 가장 가까운 숫자. 30일 지난 줄은 지움

B) 추천 기록의 시도 수를 합산: 표가 필요 없음. 일시 오류 재시도 · 실패한 요청이 빠지고, 기록을 20건만 보관해 숫자가 실제보다 작을 수 있음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (논리 컴포넌트 — 연결 확인 방식)
설정 화면의 "연결 확인" 버튼은 무엇을 호출할까요?

A) **모델 정보 조회 (권장)**: 고른 모델의 정보를 조회하는 요청 1번. 키가 맞는지, 모델 이름이 맞는지 확인되고 토큰 · 요금을 쓰지 않음. 추천 요청 한도 (429) 에 걸려 있는지는 알 수 없음

B) 아주 짧은 생성 요청 ("확인" 한 마디): 실제 추천과 같은 길로 확인. 누를 때마다 무료 한도 1회 (Claude 는 소액 요금) 를 씀. "오늘 요청 n회" 에 포함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6 (복원력 — 공공데이터포털 인증키 미승인)
인증키가 아직 "등록되지 않은 서비스키" 로 거절돼 응답 필드 · 건수를 확인하지 못했습니다. 어떻게 진행할까요? (포털 마이페이지 → 활용신청 현황에서 "금융위원회_증권상품시세정보" · "금융위원회_채권시세정보" 가 "승인" 인지, `.env` 의 `PM_DATA_GO_KR_KEY` 가 그 화면의 인증키와 같은지 확인 부탁드립니다. 승인 직후에는 반영까지 1 ~ 2시간 걸릴 수 있습니다)

A) **공식 명세의 필드 이름으로 설계를 끝내고, Code Generation 에서 실제 호출 (live 시험) 로 확인 (권장)**: 일정이 멈추지 않음. 필드가 명세와 다르면 그때 어댑터 (C16) 와 Question 2 의 필드만 고침

B) 승인될 때까지 이 stage 를 멈추고, 호출이 되면 결과를 보고 설계를 끝냄

X) Other (please describe after [Answer]: tag below)

[Answer]: A
