# NFR Requirements 명확화 질문 — U3 recommendation

- 대상: [recommendation-nfr-requirements-plan.md](recommendation-nfr-requirements-plan.md) 의 답변 (2026-11-27)
- 받은 답: Q2 A · Q3 A · Q4 A · Q5 B · Q6 A · Q7 A · Q8 A · Q9 A · Q10 A · Q11 A · Q12 A · Q13 A · Q14 A · Q15 B
- 명확화가 필요한 답: **Q15 B (Claude · Gemini 어댑터를 둘 다 만들고 `PM_LLM_PROVIDER` 로 선택)**. 나머지 질문은 Gemini 만 쓴다는 전제로 썼기 때문에, Claude 를 골랐을 때의 동작 3가지가 정해지지 않았습니다
- 그대로 확정한 것 (질문 없음)
  - 기본 제공자 = Gemini (`PM_LLM_PROVIDER` 기본값 `gemini`), 키는 제공자별로 `GEMINI_API_KEY` · `ANTHROPIC_API_KEY` 를 따로 읽음 (기존 `ANTHROPIC_API_KEY` 설정 코드는 유지)
  - Q5 B (생각 깊이 높음) 는 두 제공자에 같은 뜻으로 적용 (Claude 는 `effort: high`). 180초 안에 재요청 2번이 안 들어가면 Q8 A 대로 "시간 부족으로 재요청 못 함" 으로 끝남 — NFR Design 시험 호출에서 실제 시간을 재 보고, 모자라면 그때 다시 여쭙니다

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 후 "답변 완료" 라고 알려 주세요.

## Question C1 (기능 범위 — Claude 를 골랐을 때의 웹 검색)
Q3 A 로 웹 검색을 빼고 프로그램이 시세 정보를 넘기기로 했습니다. Claude 는 웹 검색을 쓸 수 있는데 (검색 1,000회당 $10), Claude 를 골랐을 때는 어떻게 할까요?

A) **두 제공자 모두 웹 검색 없이 같은 방식 (권장)**: 요구사항 · 검증 규칙 · 화면 · 테스트가 하나로 유지됨. FR-4.4 는 "프로그램이 넘긴 시세 정보를 근거로 추천" 으로 바뀌고, 웹 출처 규칙 (BR-REC-09, US-10-AC5) 은 삭제

B) Claude 를 골랐을 때만 웹 검색을 켬 (첫 시도 최대 5회): FR-4.4 가 "제공자가 지원하면 웹 검색" 으로 조건부가 되고, 출처 규칙 · 진행 문구 · 결과 화면이 제공자에 따라 갈려 구현 · 테스트가 늘어남

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question C2 (기술 스택 — Claude 를 골랐을 때의 기본 모델)
`PM_LLM_PROVIDER=claude` 일 때 `PM_LLM_MODEL` 을 비워 두면 어떤 모델을 쓸까요? (웹 검색 없이 1회 추천 예상 비용, 100만 토큰당 입력 / 출력 가격)

A) **Claude Haiku 5.5 (`claude-haiku-5-5`) (권장)**: $0.10 / $0.50, 1회 약 $0.01. 무료에 가깝게 쓰려는 방향과 맞음. 규칙 위반 재요청이 가장 많을 수 있음

B) Claude Sonnet 5.5 (`claude-sonnet-5-5`): $2 / $10, 1회 약 $0.06 ~ 0.12

C) Claude Opus 5.5 (`claude-opus-5-5`): $4 / $20, 1회 약 $0.12 ~ 0.25. 규칙 준수 · 종목 비교가 가장 정확

X) Other (please describe after [Answer]: tag below)

[Answer]: C + 선택 가능하게

## Question C3 (사용성 — Claude 를 골랐을 때의 비용 표시)
Q7 A 로 "토큰 사용량 + 오늘 요청 n회" 를 표시하기로 했습니다. Claude 는 요금이 붙는데, 예상 비용도 보여줄까요?

A) **Claude 일 때만 예상 비용 (달러) 을 함께 표시 (권장)**: 모델별 가격표를 코드에 두고 토큰 사용량으로 계산. 요청 버튼 아래 안내에도 "1회 약 $0.01" 같은 범위를 표시. Gemini 무료 등급일 때는 표시하지 않음

B) 두 제공자 모두 토큰 사용량과 요청 횟수만 (비용은 Anthropic 콘솔에서 확인)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
