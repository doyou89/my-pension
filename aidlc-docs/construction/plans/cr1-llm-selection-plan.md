# 변경 요청 CR-1 계획 — LLM 제공자 · 모델을 설정 화면에서 선택

- 접수: 2026-11-27 (audit.md "변경 요청 접수 (CR-1)"), 처리 시작: 2026-11-27 (collection unit 완료 뒤, Build and Test 앞)
- 요청: "웹 검색이 가능한 모델을 선택해서 설정하는 기능을 추가"
- 접수 때 정한 것: 제공자는 Gemini · Claude 그대로 (추가 없음), **설정 화면에서 선택**, 웹 검색 지원 여부 표시, DB 저장, 재시작 없이 다음 추천부터 적용, API 키는 계속 `.env`
- 처리 방식: 이미 끝난 stage 를 **다시 시작하지 않고 수정** (영향이 U3 recommendation 의 설정 부분에 한정됨, workflow-changes.md "완료된 stage · 영향 낮음 → 수정하고 의존 stage 갱신")

## 1. 지금 동작

- 제공자 · 모델은 `.env` 의 `PM_LLM_PROVIDER` · `PM_LLM_MODEL` 로 정하고, 앱을 시작할 때 어댑터 1개를 만들어 끝까지 씀 (바꾸려면 `.env` 를 고치고 다시 시작)
- 웹 검색은 Claude 어댑터만 씀 (`supports_web_search`). Gemini 어댑터는 Google 검색 연동을 쓰지 않음
- 설정 화면은 상태 (제공자 · 모델 · 키 설정 여부) 표시와 "연결 확인" 만 있음

## 2. 영향 범위

| 구분 | 대상 | 바뀌는 것 |
| --- | --- | --- |
| 요구사항 | `inception/requirements/requirements.md` FR-4.3 · NFR-12 · 변경 이력 | 제공자 · 모델을 설정 화면에서 고름, API 키는 계속 `.env` |
| 스토리 | `inception/user-stories/` US-09 (설정 · 연결 확인) | AC 추가: 제공자 · 모델 선택, 웹 검색 지원 표시, 재시작 없이 적용 |
| Functional Design (recommendation) | `business-rules.md` (BR-REQ · BR-MSG · 설정 규칙), `domain-entities.md` (LLM 선택 설정, 모델 목록), `business-logic-model.md` (설정 저장 흐름), `frontend-components.md` (설정 화면 선택 칸) | 개정 |
| NFR Requirements (recommendation) | RNFR-MNT-01 (기본 모델), RNFR-SEC-07 (외부 연결은 고른 제공자뿐) | 문구 개정 |
| NFR Design (recommendation) | RNP-15 · RLC-03 (어댑터 선택: 시작 때 1개 → **추천 · 연결 확인마다 저장된 선택을 읽음**), RLC-10 (U3 스키마: 설정 표 추가) | 개정 |
| 코드 | `recommendation/adapters/llm/factory.py`, `recommendation/services/recommendation.py` (어댑터를 요청 때 고름), `recommendation/adapters/repositories.py` + SQL (설정 표, 스키마 버전 2), `recommendation/web/routes.py` · `settings.html` (선택 칸 · 저장), `recommendation/domain/` (모델 목록 · 문구), `core/adapters/settings.py` (`.env` 값의 역할), `app.py` 조립 | 수정 |
| 테스트 | U3 서비스 · 저장소 · 화면 테스트, 구조 검사 | 수정 · 추가 |
| 문서 | `README.md`, `.env.example`, U3 code 요약 4개 | 수정 |
| 영향 없음 | U1 core (설정 값 2개의 뜻만 바뀜), U2 collection, U4 rebalance | — |

- 진행 중인 추천 작업은 시작할 때의 제공자 · 모델로 끝까지 가고, 바꾼 선택은 **다음 추천부터** 적용
- 추천 기록 (제공자 · 모델) · "오늘 요청 n회" 는 이미 제공자별로 저장돼 있어 구조 변경 없음

## 3. 질문 없이 정하는 것

- **저장 위치**: U3 스키마에 설정 표 1개 (이름 · 값 · 고친 시각) 를 추가하고 스키마 버전을 2 로 올림 (U1 SchemaMigrator 가 순서대로 적용, 기존 데이터 유지)
- **적용 시점**: 저장 즉시. 추천 시작 · 연결 확인 때마다 저장된 선택을 읽어 그 제공자의 어댑터를 씀. SDK 클라이언트는 고른 제공자 것만 만듦 (RNFR-SEC-07 유지)
- **연결 확인**: 저장된 선택 (제공자 · 모델) 으로 확인. 선택을 바꾸면 이전 확인 결과 표시는 지움
- **저장 요청**: POST (U1 OriginGuard 대상), 값은 서버에서 검사 (제공자는 gemini · claude 만, 모델 이름은 영문 · 숫자 · `-` · `.` · `_` 1 ~ 80자)
- **표시**: 제공자마다 API 키 설정 여부, 모델마다 웹 검색 지원 여부, Gemini 무료 등급 안내 · Claude 요금 안내 (지금 문구 재사용)
- **API 키**: 화면에서 입력 · 저장하지 않음 (NFR-12 그대로 `.env`)

## 4. 실행 체크리스트

- [x] 4.1 질문 답변 반영 · 모호한 답 확인 (Q1 ~ Q5 모두 A, 모호한 답 없음)
- [x] 4.2 요구사항 · 스토리 개정 (FR-4.3 · NFR-12 · 변경 이력, US-09 AC)
- [x] 4.3 Functional Design (recommendation) 개정
- [x] 4.4 NFR Requirements · NFR Design (recommendation) 개정
- [x] 4.5 문서 개정 승인 (완료 메시지)
- [x] 4.6 Code Generation 계획 (CR-1 부분) 작성 · 승인
- [x] 4.7 코드 · 테스트 · 문서 수정, 전체 점검
- [x] 4.8 aidlc-state.md 의 "대기 중인 변경 요청" 에서 CR-1 을 완료로 옮기고 Build and Test 로 진행

## 5. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요. 권장안은 **굵게** 표시했습니다.

## Question 1 (Gemini 웹 검색)
요청의 핵심은 "웹 검색이 가능한 모델을 고르는 것" 입니다. 지금 웹 검색을 쓰는 것은 Claude 뿐이고, 접수 때 조사 (2026-11-27) 로는 Gemini 의 Google 검색 연동은 **무료 등급 키로는 쓸 수 없고 유료 등급 (Tier 1) 키에서만** 됩니다. Gemini 쪽 웹 검색을 어떻게 할까요?

A) **이번에는 넣지 않음 (권장)**: Gemini 모델은 "웹 검색 미지원", Claude 모델은 "웹 검색 지원" 으로 표시. 웹 검색을 쓰려면 Claude 를 고름. 지금 쓰는 무료 Gemini 키로는 어차피 Google 검색 연동이 안 됨

B) Gemini 에도 "Google 검색 사용" 선택을 추가: 유료 등급 키가 있으면 Gemini 도 웹 검색 + 출처 표시. 무료 키로 켜면 추천이 오류로 끝나므로 안내 문구를 붙임. Gemini 어댑터 · 출처 검사 · 비용 표시 (검색 요금) 까지 고쳐야 해서 범위가 가장 큼

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (모델 목록)
설정 화면에서 고를 모델 목록을 어떻게 둘까요?

A) **프로그램에 정해 둔 목록 + 직접 입력 칸 (권장)**: 제공자마다 2 ~ 3개 (예: Gemini 기본 모델 1 ~ 2개, Claude Opus · Sonnet · Haiku) 를 웹 검색 지원 여부 · 요금 안내와 함께 보여 주고, 목록에 없는 모델은 이름을 직접 적을 수 있음. 새 모델이 나와도 프로그램을 고치지 않고 쓸 수 있음

B) 정해 둔 목록만: 화면이 가장 단순. 새 모델을 쓰려면 프로그램의 목록을 고쳐야 함

C) 제공자 API 에서 모델 목록을 받아 옴: 항상 최신. 설정 화면을 열 때마다 외부 호출이 생기고 (키 필요), 추천에 맞지 않는 모델 (임베딩 · 이미지용 등) 을 걸러야 함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (API 키가 없는 제공자)
`.env` 에 API 키가 없는 제공자를 화면에서 고를 수 있게 할까요?

A) **고를 수 있음 — "API 키 없음" 표시 (권장)**: 지금처럼 추천 버튼이 비활성이 되고 키 넣는 방법을 안내. 키를 넣고 앱을 다시 시작하면 바로 쓸 수 있음

B) 키가 있는 제공자만 고를 수 있음: 잘못 고를 일이 없음. 키가 없는 제공자는 회색으로 보이고 안내만 표시

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (`.env` 의 PM_LLM_PROVIDER · PM_LLM_MODEL)
화면에서 고르게 되면 `.env` 의 두 값은 어떻게 할까요?

A) **처음 값으로 남김 (권장)**: 화면에서 한 번도 저장하지 않았을 때만 `.env` 값 (없으면 gemini · 기본 모델) 을 씀. 화면에서 저장하면 그 뒤로는 화면 선택이 우선. 지금 쓰는 `.env` 가 그대로 동작

B) 없앰: 화면 선택만 씀 (처음에는 gemini · 기본 모델). `.env` 에 값이 있어도 무시하고 README 에서 뺌

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (진행 방식 — 승인 횟수)
CR-1 은 요구사항 · Functional Design · NFR Design · Code Generation 을 모두 건드립니다. 승인을 어떻게 나눌까요?

A) **문서 개정을 한 번에 하고 승인 1회 → Code Generation 계획 승인 → 생성 뒤 승인 (권장)**: 승인 3회. 문서 개정은 서로 맞물려 있어 한 번에 보는 편이 검토하기 쉬움

B) stage 마다 따로: Functional Design 승인 → NFR Design 승인 → Code Generation 계획 승인 → 생성 뒤 승인 (승인 4회, 원래 흐름과 같음)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
