# Code Generation 계획 — U3 recommendation

> **이 계획이 U3 recommendation 코드 생성의 유일한 기준 (single source of truth) 이다.** Part 2 는 아래 Step 을 순서대로만 실행하고, 끝난 Step 은 바로 `[x]` 로 표시한다.

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 프로젝트 유형 · 위치 | Greenfield, workspace 루트 `e:\pension_manager`. 다중 unit 모놀리스 → `src/pension_manager/recommendation/`, `tests/recommendation/`. U1 파일은 그 자리에서 고침 (사본을 만들지 않음) |
| 구현 스토리 | US-09 LLM API 키 설정, US-10 추천 조건 입력 · 요청, US-11 추천안 보기, US-12 매수 가능 종목 검증 · 재요청, US-13 수정 · 확정, US-14 LLM 을 쓸 수 없을 때 (AC 27개) |
| 설계 입력 | [functional-design](../recommendation/functional-design/) (BR-REQ · PRIV · CAT · RISK-U3 · REC · CMP · TP · FB · MSG, F1 ~ F10, 검산 예시 6개), [nfr-requirements](../recommendation/nfr-requirements/) (RNFR 46), [nfr-design](../recommendation/nfr-design/) (RNP-01 ~ 22, RLC-01 ~ 12) |
| 의존 unit | U1 core: 도메인 모델 · C2 · C3, 포트 P2 ~ P5, Db · SchemaMigrator, JobRunner, Settings, Logging, 웹 골격 |
| 제공 계약 (다른 unit 용) | U4: 확정 포트폴리오 조회 (`TargetPortfolioService.current`), 종목 종가 · 기준일 (BR-CAT-07). U2: 매수 가능 목록 저장 (`tradable_source = BROKER`) 자리 |
| 소유 DB 테이블 | `instrument`, `catalog_meta`, `recommendation_record`, `target_portfolio`, `target_line`, `llm_request_count` (이름은 Step 10 에서 확정) |
| 경계 밖 | 자동 수집 (U2), 매매 계획 (U4) |
| 알려진 미확인 | 공공데이터포털 인증키 미승인 (HTTP 403) → 응답 필드는 공식 명세 기준으로 구현하고 live 시험 (Step 21) 에서 확인. Claude 는 실제 호출 없이 SDK 문서 · 가짜 응답으로 구현 |

## 2. 코드 위치

```text
e:\pension_manager\
├── pyproject.toml (의존성 · pytest 표시)  · .env.example · README.md           ← 수정
├── src/pension_manager/
│   ├── app.py                                                                  ← 수정 (U3 조립)
│   ├── core/  domain/{models,validation,analyzer}.py · ports/external.py ·
│   │          adapters/{settings,logging_setup}.py · web/{shell.py,templates/base.html}   ← 수정
│   └── recommendation/                                                         ← 새로 만듦
│       ├── domain/    catalog.py · risk.py · draft.py · comparison.py · usage.py · messages.py
│       ├── services/  prompt.py · retry.py · recommendation.py · target_portfolio.py · catalog.py
│       ├── adapters/  repositories.py · sql/recommendation_v1.sql · data_go_kr.py
│       │              llm/{schema,gemini,claude,factory}.py
│       └── web/       routes.py · templates/*.html
└── tests/
    ├── fakes/         llm.py · instruments.py (추가)
    └── recommendation/ domain/ · services/ · adapters/ · web/ · live/
```

- unit-of-work.md 의 U3 구성 (services · adapters · web) 에 `domain/` 을 더함: U3 고유 규칙 (정규화 · 위험 판정 · 비교 · 비용) 을 LLM 없이 테스트하기 위함 (NFR-9). U1 의 C3 검증 함수는 그대로 불러 씀
- 코드 요약 (markdown) 은 `aidlc-docs/construction/recommendation/code/`

## 3. 실행 Step

### Step 1 — 프로젝트 설정
- [x] `pyproject.toml`: 실행 의존성 `google-genai` · `anthropic` · `httpx` (개발 의존성에서 옮김), pytest 표시 `live` 등록 + 기본 실행에서 제외, `uv sync` 로 `uv.lock` 갱신
- [x] `recommendation/` 패키지 디렉터리 · `__init__.py`
- 근거: tech-stack-decisions, RNP-20

### Step 2 — U1 도메인 · 포트 고치기 (FD domain-entities 8절)
- [x] `core/domain/models.py`: `RecommendationRequest` (exclusions · min_count · max_count · profile 5단계), `DcRules` 값, `TargetPortfolio` · `WeightLine` 필드, `Violation` 등급 (`BLOCK` 기본 · `CONDITION`)
- [x] `core/domain/validation.py`: 목표 · 한도 동시 초과 문구 (US-12-AC4), 매수 불가 사유 문구
- [x] `core/domain/analyzer.py`: 운용 기준 (정기예금 제외) 비교
- [x] `core/ports/external.py`: P2 `open_session` · `LlmSession.attempt` · `check` · `supports_web_search`, `RawRecommendation`, `LlmUnavailableError(reason, transient)` · `LlmFormatError`, P3 `fetch_listed` · `ListedInstrument` · `SourceUnavailableError`
- [x] U1 테스트 150개가 그대로 통과하는지 확인 (깨지면 같이 고침)
- 스토리: US-10-AC2, US-12-AC4, US-11-AC2

### Step 3 — U3 도메인: 종목 목록 · 위험 판정
- [x] `domain/catalog.py`: 표준 코드 (BR-CAT-01), 국채 판별 ("국고" 로 시작, BR-CAT-03), 레버리지 · 인버스 키워드 · 제외 사유 (BR-CAT-04), `CatalogSnapshot` (비어 있음 · 7일 경과, BR-CAT-05), 검색 · 정렬 (BR-CAT-08)
- [x] `domain/risk.py`: 프로그램 위험 · 안전 판정과 자산군 추정 (BR-RISK-U3-01 ~ 05)
- 스토리: US-12-AC2 · AC6, US-13-AC5

### Step 4 — U3 도메인: 추천 응답 정규화 · 검증 · 비교 · 사용량
- [x] `domain/draft.py`: 조건 검증 (BR-REQ-01 ~ 04 · 08), 전송 전 검사 (BR-PRIV-04), 정규화 (BR-REC-02), 검증 (BR-REC-03 ~ 09, 등급 `BLOCK` · `CONDITION`), 재요청 내용 만들기 (BR-REC-10), 결과 상태 · 표시 시도 고르기 (BR-REC-11), 편집 초안 검사 (BR-TP-03 · 04)
- [x] `domain/comparison.py`: `OperatingComparison` (BR-CMP-01 ~ 04)
- [x] `domain/usage.py`: 사용량 합산, 모델별 가격표, Claude 예상 비용 (RNP-17)
- [x] `domain/messages.py`: 원인 7개 × 제공자 문구, LLM 상태 · 전송 안내 · 근거 데이터 문구 (BR-FB-01 ~ 04, BR-MSG-01 ~ 05, RNP-22)
- 스토리: US-10-AC2 · AC4, US-11-AC2 · AC3, US-12-AC1 ~ AC6, US-13-AC2 ~ AC4, US-14-AC1

### Step 5 — 도메인 단위 테스트
- [x] `tests/recommendation/domain/`: 규칙 ID 마다 1개 이상 (BR-REQ · PRIV-04 · CAT · RISK-U3 · REC · CMP · TP), 검산 예시 1 ~ 6 의 숫자, 문구 표 (원인 7개 × 제공자 2), 가격표 (없는 모델 = 계산 불가), 성능 (2,000종목 · 15줄 검증 1초, 검색 300ms)
- 테스트 이름 · docstring 에 AC · BR ID
- 스토리: US-10-AC2, US-11-AC2, US-12-AC1 ~ AC6, US-13-AC2 ~ AC5

### Step 6 — 도메인 요약
- [x] `aidlc-docs/construction/recommendation/code/business-logic-summary.md`

### Step 7 — 프롬프트 · 재시도 (RLC-01, RLC-06)
- [x] `services/prompt.py`: 지시문, 종목 표 (`|` 줄 형식, ETF: 종가 · 등락률 · 순자산 · 기초지수 / 국채: 종가 · 수익률 · 만기, 기준일 1번), 재요청 글. 입력 타입은 조건 · 규칙 · 종목 줄 · 재요청 내용만 (RNP-11)
- [x] `services/retry.py`: 마감 시각 · 남은 시간, 원인별 재시도 (429 = 20초 1번, 일시 오류 = 2초 → 6초 2번), 대기 중 취소, 시계 주입 (RNP-01 · 02)
- 스토리: US-10-AC3 · AC5, US-14-AC2

### Step 8 — 서비스 (C9 · C10 · C11)
- [x] `services/recommendation.py` (C9): `llm_status`, `start_recommendation` (F2), `run_recommendation` (F3: 전송 전 검사 → 대화 열기 → 시도 · 검증 · 재요청 → 기록 저장, 진행 문구, 요약 로그 1줄), `outcome_view` (F4), `list_records`, `check_connection` (F10)
- [x] `services/target_portfolio.py` (C10): `draft_from_recommendation` · `draft_manual` · `recheck` (F5), `confirm` (F6, U1 분류 반영 BR-RISK-U3-04), `current` · `history` · `get` (F7)
- [x] `services/catalog.py` (C11): `snapshot`, `search_tradable`, `start_refresh` · `refresh_listed` (F9, 전부 아니면 안 함)
- [x] U3 저장소 포트 (프로토콜) 정의
- 스토리: US-09 ~ US-14 전체

### Step 9 — 서비스 단위 테스트 (가짜 포트)
- [x] `tests/fakes/llm.py` (응답 순서 지정: 통과 · 위반 · 형식 오류 · 원인별 실패, `supports_web_search` 전환), `tests/fakes/instruments.py`, 메모리 저장소 추가
- [x] `tests/recommendation/services/`: 재요청 흐름 (예시 3), 3차까지 위반, 시간 부족 (가짜 시계), 원인별 실패 → 대체 안내, 취소, 실패 뒤 이전 확정 유지, 전송 내용에 잔고 정보 없음, 계좌번호 차단 시 요청 0회, 요청 수 집계, Claude 일 때만 출처 규칙, 확정 검사 (예시 6), 목록 갱신 실패 시 이전 목록 유지
- 스토리: US-10-AC1 · AC3 · AC5 · AC6, US-12-AC1 · AC5, US-13-AC1 · AC6, US-14-AC1 ~ AC3

### Step 10 — 저장소 · 스키마 (RLC-09, RLC-11)
- [x] `adapters/sql/recommendation_v1.sql`: 2절의 표 6개, SchemaMigrator 에 등록
- [x] `adapters/repositories.py`: 종목 목록 (통째 교체 트랜잭션), 추천 기록 (최근 20건 유지), 확정 포트폴리오 (이력), 요청 수 (올리기 · 오늘 값 · 30일 정리)
- [x] `tests/recommendation/adapters/test_repositories.py` (임시 DB), 스키마 금지 단어 검사에 U3 스크립트 포함

### Step 11 — 공공데이터포털 어댑터 (RLC-10)
- [x] `adapters/data_go_kr.py`: 기준일 탐색 (최대 10일), 1,000건 페이지 조회, 요청당 30초 · 2번 재시도, 필드 대응표 (공식 명세 기준, 한 곳), 국채 거르기, 오류 분류 (NO_KEY · NETWORK · API · FORMAT)
- [x] `tests/recommendation/adapters/test_data_go_kr.py`: `httpx.MockTransport` 로 정상 · 빈 날짜 · 403 · 5xx 재시도 · 깨진 JSON, 예외 · 로그에 인증키 없음

### Step 12 — LLM 어댑터 (RLC-02 ~ 05)
- [x] `adapters/llm/schema.py`: 응답 JSON 스키마, JSON → `RawRecommendation`
- [x] `adapters/llm/gemini.py`: `thinking_level="HIGH"`, 구조화 출력, 시간 제한 = 남은 시간, 오류 분류 (400 키 오류 → `AUTH`), 사용량, `check` = 모델 정보 조회
- [x] `adapters/llm/claude.py`: `claude-api` 스킬 문서로 SDK 사용법을 다시 확인한 뒤 구현 — adaptive thinking + `effort: high`, `output_config.format`, 웹 검색 도구 (첫 시도 `max_uses: 5`), 스트리밍, 대화 이어 보내기, 프롬프트 캐시, 인정 주소 목록, `max_retries=0`
- [x] `adapters/llm/factory.py`: 제공자에 맞는 어댑터 1개만 만듦
- 스토리: US-10-AC5, US-14-AC1

### Step 13 — 어댑터 계약 테스트 (RNP-19)
- [x] `tests/recommendation/adapters/test_llm_contract.py`: 두 어댑터에 같은 테스트 (가짜 SDK 응답: 정상 · 형식 오류 · 429 · 5xx · 인증 · 시간 초과 · 연결 끊김), 보낸 내용 = PromptBuilder 결과, 보유 수량 · 금액 · 계좌번호 없음 (US-10-AC3)
- [x] Claude 전용: 첫 시도에만 웹 검색 도구, 재요청에는 없음, 목록 밖 · `http(s)` 아닌 출처 제외

### Step 14 — 저장소 · 어댑터 요약
- [x] `aidlc-docs/construction/recommendation/code/adapters-summary.md` (표 · 필드 대응 · 오류 분류)

### Step 15 — U1 설정 · 로그 · 조립 고치기
- [x] `core/adapters/settings.py`: `data_go_kr_key` (`PM_DATA_GO_KR_KEY`), `secret_values()` 포함
- [x] `core/adapters/logging_setup.py`: `httpx` · `httpcore` · `google_genai` · `anthropic` 로거 WARNING, 인증키의 주소 인코딩 모양 가림
- [x] `app.py`: U3 스키마 · 저장소 · 서비스 · 어댑터 조립, 작업 종류 `RECOMMEND` · `CATALOG` 등록, 라우터 등록
- [x] 테스트: 키가 든 주소 · 예외를 로그에 써도 파일에 키 없음, 시작 때 외부 호출 없음 (US-09-AC2)

### Step 16 — 화면 (C13 의 U3 부분)
- [x] `web/routes.py`: frontend-components 4절의 엔드포인트 14개
- [x] `web/templates/`: recommend · recommend_result · portfolio_edit · portfolio · settings 와 조각 (상태 배너, 진행 상태, 초안 줄, 검색 결과, 다시 계산 결과, 사용량, 출처 링크). `data-testid` 는 frontend-components 6절 그대로
- [x] `core/web/shell.py` · `base.html`: 메뉴 "포트폴리오 추천" · "목표 포트폴리오" · "설정" 활성화
- 스토리: US-09 ~ US-14 화면 AC

### Step 17 — 화면 테스트
- [x] `tests/recommendation/web/`: 키 없음 안내 (제공자별 문구 · 버튼 비활성), 조건 위반 표시, 전송 안내 문구 (Gemini 무료 등급 문구), 결과 화면 (참고용 문구 · 근거 데이터 · 사용량 · Claude 비용 · 출처 새 탭), 편집 · 다시 계산 · 확정 · 이력, 검색, 설정 (연결 확인 · 목록 갱신), 실패 원인별 문구, `<script>` 이스케이프, 화면 · 응답에 키 없음
- 스토리: US-09-AC1 ~ AC3, US-10-AC1 · AC4, US-11-AC1 · AC3, US-13-AC1 · AC5 · AC6, US-14-AC1 · AC3

### Step 18 — 화면 요약
- [x] `aidlc-docs/construction/recommendation/code/web-summary.md` (엔드포인트 · 템플릿 · testid)

### Step 19 — 구조 검사
- [x] `tests/core/test_architecture.py`: U3 계층 import 규칙 (도메인 · 서비스 · 화면에 `google.genai` · `anthropic` · `httpx` · `sqlite3` 없음, `core` 가 `recommendation` 을 import 하지 않음)

### Step 20 — 문서
- [x] `README.md`: 추천 사용 방법, 제공자 바꾸기, 키 3개 설정, 공공데이터포털 활용 신청, live 시험 실행 방법, Gemini 무료 등급 안내
- [x] `.env.example` 확인
- [x] `aidlc-docs/construction/recommendation/code/repository-summary.md` (파일 목록 · AC ↔ 테스트 대응)

### Step 21 — live 시험 작성 · 실행
- [x] `tests/recommendation/live/`: Gemini 추천 1회, 공공데이터포털 ETF · 채권 각 1페이지 (필드 이름 확인), Claude 추천 1회. 키가 없으면 건너뜀
- [x] 실행: Gemini · 공공데이터포털 (포털이 아직 403 이면 "미확인" 으로 기록하고 넘어감). Claude 는 **Question 1 답에 따름**
- [x] 포털 필드가 명세와 다르면 필드 대응표 (Step 11) 와 종목 표 (Step 7) 를 고침 — **해당 없음 (미확인)**: 2026-11-27 포털은 여전히 403 이라 live 시험 건너뜀. Gemini live 2개 통과 (추천 1회 104.9초), Claude 는 Q1 A 로 실행 안 함

### Step 22 — 전체 점검
- [x] `ruff check` · `ruff format --check`, `pytest` 전체 (U1 + U3), 앱을 띄워 추천 화면 · 설정 화면이 열리는지 확인
- [x] AC 27개 ↔ 테스트 대응 표 완성 (repository-summary.md), 계획의 스토리 체크

## 4. 스토리 추적

| 스토리 | AC | 구현 Step | 테스트 Step | 완료 |
| --- | --- | --- | --- | --- |
| US-09 LLM API 키 설정 | AC1 ~ AC3 | 4 (문구), 8, 15, 16 | 9, 15, 17 | [x] |
| US-10 추천 조건 입력 · 요청 | AC1 ~ AC6 | 2, 4, 7, 8, 12, 16 | 5, 9, 13, 17 | [x] |
| US-11 추천안 보기 | AC1 ~ AC3 | 2, 4, 8, 16 | 5, 9, 17 | [x] |
| US-12 매수 가능 종목 검증 · 재요청 | AC1 ~ AC6 | 2, 3, 4, 8 | 5, 9 | [x] |
| US-13 수정 · 확정 | AC1 ~ AC6 | 3, 4, 8, 10, 16 | 5, 9, 10, 17 | [x] |
| US-14 LLM 을 쓸 수 없을 때 | AC1 ~ AC3 | 4, 7, 8, 12, 16 | 9, 13, 17 | [x] |

- 27 / 27 AC 가 구현 · 테스트 Step 에 배정됨. 전체 22 Step

## 5. 질문

`[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 계획 승인과 함께 알려 주세요.

## Question 1
Claude 실제 호출 시험 (live) 을 코드 생성 중에 실행할까요? Opus 5.5 로 1회 약 $0.3 ~ 0.6 의 요금이 붙고, `.env` 에 `ANTHROPIC_API_KEY` 가 있어야 합니다.

A) **실행하지 않음 (권장)**: 시험 코드만 작성. Claude 어댑터는 가짜 응답 테스트로만 검증하고, 실제 동작은 Claude 를 쓰기로 할 때 `pytest -m live` 로 직접 확인

B) 1회 실행: `.env` 에 `ANTHROPIC_API_KEY` 를 넣어 주시면 Claude 추천 live 시험을 1번 돌려 웹 검색 · 스트리밍 · 비용 계산을 확인

X) Other (please describe after [Answer]: tag below)

[Answer]: A
