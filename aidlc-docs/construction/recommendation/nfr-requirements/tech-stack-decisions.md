# 기술 스택 결정 (Tech Stack Decisions) — U3 recommendation

- 근거: [recommendation-nfr-requirements-plan.md](../../plans/recommendation-nfr-requirements-plan.md) 답변 (Q1 ~ Q15), [recommendation-nfr-requirements-clarification.md](../../plans/recommendation-nfr-requirements-clarification.md) 답변 (C1 B · C2 C + 선택 가능 · C3 A), [nfr-requirements.md](nfr-requirements.md)
- 앱 공통 스택 (Python 3.13 · uv · FastAPI · Jinja2 · htmx · sqlite3 · pydantic-settings · pytest · ruff) 은 [core tech-stack-decisions.md](../../core/nfr-requirements/tech-stack-decisions.md) 에서 확정. 이 문서는 U3 가 더하는 것만 다룸
- 라이브러리의 정확한 버전은 Code Generation (recommendation) 에서 설치 시점의 안정 버전으로 정하고 `uv.lock` 으로 고정
- Gemini 쪽 세부 (SDK 호출 방식 · 설정 이름) 는 2026-11-27 Google 공식 문서로 확인한 범위만 적었고, "NFR Design 확인" 으로 표시한 항목은 시험 호출로 확정

## 결정 표

| 영역 | 결정 | 근거 | 검토한 대안 · 제외 이유 |
| --- | --- | --- | --- |
| LLM 제공자 | **Gemini API 무료 등급 (기본) + Claude API (선택)**. `PM_LLM_PROVIDER` = `gemini` · `claude` | Q1 (무료로 쓰기), Q15 B (두 어댑터를 지금 만들어 바로 바꿔 쓰기) | Claude 만 — 무료 등급 없음. Gemini 만 (Q15 A) — 사용자가 B 선택 |
| LLM 어댑터 구조 | 포트 P2 `LlmRecommenderPort` 구현 2개: `GeminiRecommender`, `ClaudeRecommender`. 앱을 조립하는 곳에서 설정값으로 하나만 만듦 | RNFR-MNT-02 · 03. 포트는 Application Design 에서 이미 제공자와 무관하게 설계됨 | 여러 제공자를 감싸는 통합 라이브러리 (LiteLLM 등) — 웹 검색 · 구조화 출력 · 생각 깊이 같은 제공자 고유 기능을 직접 다루기 어렵고 의존성이 큼 |
| Gemini SDK | **`google-genai`** (`from google import genai`, `genai.Client()`), 키 환경 변수 `GEMINI_API_KEY` | Google 공식 Python SDK | 예전 `google-generativeai` — 구버전; HTTP 직접 호출 — 오류 분류 · 사용량 처리를 직접 써야 함 |
| Claude SDK | **`anthropic`** (공식 Python SDK), 키 환경 변수 `ANTHROPIC_API_KEY` | Anthropic 공식 SDK. core 설정에 키 읽기가 이미 있음 | HTTP 직접 호출 — 위와 같음 |
| Gemini 모델 | 기본 **`gemini-4-hydrogen`**, `PM_LLM_MODEL` 로 교체 | Q2 A. 무료 등급에서 쓸 수 있는 유일한 Gemini 4 계열, 공식 시작 문서의 기본 예시 | `gemini-3.8-flash` 고정 — 가격표에 기간 표시 (2026-12-31 까지) 가 있음; `gemini-3.5-flash-lite` 고정 — 규칙 위반이 많을 것으로 예상 |
| Claude 모델 | 기본 **`claude-opus-5-5`**, `PM_LLM_MODEL` 로 교체 (`claude-sonnet-5-5` · `claude-haiku-5-5` 등) | C2 답 "C + 선택 가능하게". 규칙 준수 · 종목 비교가 가장 정확 | Haiku 5.5 기본 — 싸지만 사용자가 Opus 선택 |
| 모델 설정 방식 | `PM_LLM_MODEL` 하나를 두 제공자가 함께 씀. 비우면 고른 제공자의 기본 모델 | RNFR-MNT-01. 설정 이름을 제공자와 무관하게 둠 | 제공자별 설정 2개 (`PM_GEMINI_MODEL` · `PM_CLAUDE_MODEL`) — 설정이 늘고 한 번에 한 제공자만 쓰므로 불필요 |
| 제공자 · 모델 고르기 (CR-1, 2026-11-27) | **설정 화면에서 고르고 DB 에 저장**, 재시작 없이 다음 추천부터 적용. 모델 목록은 프로그램에 정해 둔 것 + 직접 입력. `PM_LLM_PROVIDER` · `PM_LLM_MODEL` 은 화면에서 저장하기 전의 처음 값. Gemini 웹 검색 (Google 검색 연동) 은 넣지 않음 | CR-1 Q1 A · Q2 A · Q4 A | 제공자 API 에서 모델 목록 조회 — 설정 화면을 열 때마다 외부 호출. `.env` 값 없애기 — 지금 쓰는 설정이 깨짐 |
| 응답 형식 | **구조화 출력 (JSON 스키마)** + 프로그램 재검증. Gemini = 응답 스키마 지정, Claude = `output_config.format` (JSON 스키마) → **Code Generation 에서 변경: Claude 는 JSON 을 글로 받아 읽음** (웹 검색 결과에 인용이 항상 붙고, 구조화 출력은 인용과 함께 쓰면 400 — 2026-11-27 문서 확인) | Q9 A, RNFR-REL-06. 형식 오류 재요청이 줄어듦 | 일반 텍스트 JSON 파싱 — 형식 오류 재요청에 의존; Claude 도구 호출 강제 — 생각 (thinking) 과 함께 쓸 수 없음 |
| 웹 검색 | **Gemini: 쓰지 않음. Claude: 웹 검색 도구 (`web_search_20260209`), 첫 시도에만 최대 5회 (`max_uses: 5`)**, 재요청은 같은 대화를 이어 검색 없이 | Q3 A (무료 등급은 검색 연동 불가), C1 B, RNFR-USE-04 | 두 제공자 모두 검색 없음 (C1 A) — 사용자가 B 선택; Gemini 유료 등급 검색 — 요금 발생 |
| 추천 근거 자료 | 프로그램이 매수 가능 종목 목록에 **공공데이터포털 시세 정보** (종가 · 기준일 등) 를 붙여 두 제공자에 똑같이 넘김 | Q3 A. Gemini 에 웹 검색이 없어도 근거 숫자를 줌. 요청 내용이 같아야 두 어댑터를 같은 테스트로 검사할 수 있음 | LLM 이 학습한 지식만 사용 — 오래된 정보로 추천할 수 있음 |
| 생각 깊이 | **높음** (두 제공자). Claude = `thinking: {type: "adaptive"}` + `output_config.effort: "high"`. Gemini = 높음에 해당하는 설정 (이름은 NFR Design 확인) | Q5 B. 규칙 준수가 나아질 수 있음 | 기본값 (Q5 A 권장) — 사용자가 B 선택. 느려질 위험은 RNFR-PERF-04 로 측정 |
| 호출 방식 | 비동기 호출 (U1 JobRunner 의 작업 안에서 실행). Claude 는 응답이 길 수 있어 스트리밍으로 받아 끝난 응답만 사용 | U1 작업 구조 (취소 · 시간 제한) 와 맞음. 긴 요청의 연결 시간 초과 방지 | 동기 호출 + 스레드 — 취소 · 시간 제한 처리가 복잡 |
| 시간 제한 | 전체 180초 (`PM_RECOMMEND_TIMEOUT_S`) 를 앱이 관리. 각 요청의 SDK 시간 제한 = 남은 시간 | Q8 A, RNFR-PERF-01 · 02 | 시도마다 60초 — 첫 시도가 잘릴 수 있음 |
| 재시도 | **SDK 자동 재시도는 끔**. 앱이 관리: 429 = 20초 뒤 1번, 5xx · 연결 끊김 = 2번 (대기 시간 늘림), 인증 오류 = 0번 | Q6 A, RNFR-REL-01 ~ 05. 재시도가 두 군데서 겹치면 180초 예산을 예측할 수 없음 | SDK 기본 재시도 사용 — 횟수 · 대기 시간이 제공자마다 다름 |
| 오류 분류 | 어댑터가 SDK 예외를 공통 원인 코드로 바꿈: `NETWORK` · `NO_KEY` · `AUTH` · `API` · `QUOTA` · `TIMEOUT` + 형식 오류 | BR-FB-01, RNFR-MNT-03 | 서비스가 SDK 예외를 직접 처리 — 제공자 분기가 서비스로 샘 |
| 사용량 · 비용 | 응답의 사용량 (입력 · 출력 토큰, Claude 는 웹 검색 횟수) 을 추천 기록에 저장. Claude 예상 비용 = 코드의 모델별 가격표로 계산 | Q7 A, C3 A, RNFR-USE-01 · 02 | 비용 조회 API 사용 — 관리자 키가 필요하고 개인 도구에 과함 |
| HTTP 클라이언트 (공공데이터포털) | **`httpx`** (비동기). 지금은 테스트용 의존성 → 실행 의존성으로 옮김 | Q11 A. 이미 설치돼 있고 비동기 · 시간 제한 · 가짜 응답 테스트 (`MockTransport`) 지원 | 표준 라이브러리 `urllib` — 비동기 아님, 코드가 길어짐 |
| 공공데이터포털 조회 방식 | ETF = `GetSecuritiesProductInfoService/getETFPriceInfo`, 국채 = `GetBondSecuritiesInfoService/getBondPriceInfo`. JSON 응답, 1,000건씩 페이지 조회, 기준일은 최근 10일 안에서 자동 탐색, 요청당 30초 · 2번 재시도, 전부 아니면 안 함 | Q11 A, RNFR-REL-08 · 09, BR-CAT-02 | 한국거래소 정보데이터시스템 화면 조회 — 공식 API 가 아님 |
| 국채 범위 | 채권 시세 중 종목명이 "국고" 로 시작하는 것만 | Q12 A, BR-CAT-03 | 국민주택채권 포함 · 상장 채권 전부 — 사용자가 A 선택 |
| 테스트 | 가짜 포트 (P2 · P3) + 가짜 SDK · HTTP 응답. 실제 호출은 pytest 표시 `live` (기본 실행에서 제외, `pyproject.toml` 에 등록) | Q14 A, RNFR-MNT-04 · 05 | 응답 녹화 재생 도구 (VCR 류) — 녹화 파일에 키 · 요청문이 남을 수 있음 |
| 로그 | U1 로그 구조 그대로, LLM 호출은 요약 1줄 (제공자 · 모델 · 시도 · 토큰 · 소요 시간 · 결과) | Q10 A, RNFR-SEC-05 | 요청 · 응답 전체를 DEBUG 로 — 사용자가 A 선택 |

## 추가하는 의존성

| 패키지 | 구분 | 용도 |
| --- | --- | --- |
| `google-genai` | 실행 | Gemini API 호출 (GeminiRecommender) |
| `anthropic` | 실행 | Claude API 호출 (ClaudeRecommender) |
| `httpx` | 실행 (테스트용에서 옮김) | 공공데이터포털 조회 (C16), 테스트 클라이언트 |

- 두 SDK 는 모두 설치하지만, 실행 중에는 고른 제공자의 어댑터만 만들어 그쪽으로만 요청을 보냄 (RNFR-SEC-07)

## 설정 (`.env`) — U3 가 쓰는 것

| 이름 | 기본값 | 설명 | 상태 |
| --- | --- | --- | --- |
| `PM_LLM_PROVIDER` | `gemini` | `gemini` · `claude` | core 설정에 추가함 (2026-11-27) |
| `PM_LLM_MODEL` | (빈 값 = 제공자 기본) | `gemini-4-hydrogen` · `claude-opus-5-5` | core 설정에 추가함 |
| `GEMINI_API_KEY` | (없음) | Gemini API 키 (`SecretStr`) | core 설정에 추가함 |
| `ANTHROPIC_API_KEY` | (없음) | Claude API 키 (`SecretStr`), `claude` 일 때만 필요 | 기존 |
| `PM_DATA_GO_KR_KEY` | (없음) | 공공데이터포털 인증키 (`SecretStr`) | `.env.example` 에만 있음 → Code Generation (recommendation) 에서 설정 클래스에 추가 |
| `PM_RECOMMEND_TIMEOUT_S` | 180 | 추천 전체 시간 제한 | 기존 |
| `PM_CATALOG_TIMEOUT_S` | 600 | 목록 갱신 시간 제한 | 기존 |

## 제공자별 기능 대응

| 기능 | GeminiRecommender | ClaudeRecommender |
| --- | --- | --- |
| 구조화 출력 | 응답 스키마 (길이 제한은 강제되지 않음 → 프로그램 검증) | `output_config.format` (JSON 스키마) |
| 웹 검색 | 없음 (`supports_web_search` = 거짓) | 웹 검색 도구, 첫 시도 최대 5회 (`supports_web_search` = 참) |
| 출처 | 빈 목록 | 검색 결과에 실제로 있던 주소만 (RNFR-REL-07) |
| 생각 깊이 | 높음 (설정 이름 NFR Design 확인) | adaptive + `effort: high` |
| 한도 초과 | 429 `RESOURCE_EXHAUSTED` → `QUOTA` | 429 → `QUOTA` |
| 사용량 | 응답의 `usage` (입력 · 출력 토큰) | 응답의 `usage` (입력 · 출력 토큰 · 웹 검색 횟수) |
| 비용 표시 | 없음 | 모델별 가격표로 계산 |

## NFR Design 으로 넘기는 것

- 프롬프트 구성 (조건 · DC 규칙 · 종목 정보 표 · 재요청 내용) 과 JSON 스키마, 종목 정보의 토큰 크기 (매수 가능 종목 약 1,000개 × 시세 필드)
- Gemini: 생각 깊이 설정 이름, SDK 시간 제한 · 재시도 끄는 설정, 무료 한도 숫자, 응답 시간 측정 (키 준비됨)
- Claude: 스트리밍 응답에서 웹 검색 단계 알림 · 검색 결과 주소 추출 방법, 재요청 때 대화 이어 보내기
- "오늘 요청 n회" 집계 방법 (추천 기록 합계 + 연결 확인 요청 포함 여부)
- 공공데이터포털: 인증키 승인 뒤 응답 필드 · 건수 확인, LLM 에 넘길 필드 확정
