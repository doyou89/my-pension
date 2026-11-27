# 스토리 생성 계획 (Story Generation Plan)

- 입력: [requirements.md](../requirements/requirements.md) (FR-1 ~ FR-5, NFR-1 ~ NFR-12), [user-stories-assessment.md](user-stories-assessment.md)
- 산출물: `aidlc-docs/inception/user-stories/personas.md`, `aidlc-docs/inception/user-stories/stories.md`

## 1. 방법론

- 형식: "**[persona] 로서, [목표] 를 하고 싶다. 그래서 [이유] 를 얻는다**" + 인수 조건 (AC)
- 모든 스토리에 근거 FR ID 를 적고, 모든 FR 이 하나 이상의 스토리에 연결되게 함 (추적성)
- 스토리 ID: `US-<번호>`, AC ID: `US-<번호>-AC<번호>`
- NFR 은 별도 스토리로 만들지 않고 관련 스토리의 AC 또는 "관련 NFR" 칸에 연결 (Question 4 답에 따라 조정)

## 2. 스토리 분할 방식 선택지 (Question 1 에서 선택)

| 방식 | 구성 | 장점 | 단점 |
| --- | --- | --- | --- |
| A) 사용자 여정 기반 | 수집 → 조회 → 추천 · 확정 → 계획 순서로 스토리 배치 | 실제 사용 흐름 그대로, 데모 · 인수 테스트 시나리오 만들기 쉬움 | 같은 기능의 예외 흐름이 흩어질 수 있음 |
| B) 기능 기반 | FR-1 ~ FR-5 기능 묶음별 스토리 | 요구사항 · 컴포넌트와 1:1 대응, 추적 쉬움 | 사용 흐름이 잘 안 보임 |
| C) Epic 기반 | 기능 묶음 = Epic, 그 아래 작은 스토리 | 큰 그림 + 작은 단위 둘 다 | 스토리 수 · 문서 분량 증가 |
| D) Persona 기반 · 도메인 기반 | persona 별 · 업무 도메인별 묶음 | 여러 사용자 · 도메인일 때 유리 | 이 프로젝트는 persona 1개 · 도메인 1개라 이점 적음 (권장하지 않음) |

## 2-1. 확정한 결정 (질문 답변 반영)

| 항목 | 결정 | 근거 |
| --- | --- | --- |
| 분할 방식 | Epic 기반: Epic = 기능 묶음 (E1 수집, E2 수동 입력 · CSV, E3 현황 조회, E4 LLM 추천 · 확정, E5 매매 계획), Epic 안의 스토리는 사용자 여정 순서 | Q1 C |
| Persona | 2개: P1 "DC 계좌를 직접 운용하는 직장인 (본인)", P2 "앱 설정 · 유지보수 담당 (본인, API 키 설정 · 수집 화면 변경 대응)" | Q2 B |
| Persona 특성 | ETF · 자산 배분 기본 개념은 앎, DC 규칙 (위험자산 70%, 안전자산 인정 기준) · 계산 결과 (목표 금액, 수량, T+2) 는 화면 도움말로 확인하고 싶음, 분기 · 반기 점검, 코드 · 설정 수정 가능 | Q3 A·B·C·E, S1 A |
| 스토리 크기 | 중간: 정상 흐름 + 주요 예외 흐름 (수집 실패, LLM 불가, 규칙 위반) 별도 스토리, 전체 15 ~ 20개 | Q4 B |
| AC 형식 | Given / When / Then | Q5 A |
| AC 예시 숫자 | 비중 · 수량 · 한도 계산 스토리에는 예시 숫자를 넣어 테스트 기대값으로 사용 | Q6 A |
| 우선순위 | 스토리마다 Must (MVP 필수) / Should / Could | Q7 A |
| LLM 추천 성공 기준 | 형식 (종목 · 비중 · 이유 · 요약 · 출처) + 규칙 (합계 100%, 위험자산 ≤ 목표 · 70%, 모든 종목 매수 가능) 충족. 투자 품질은 AC 대상 아님 | Q8 A |
| 화면 도움말 | DC 규칙 · 계산 결과를 보여 주는 스토리에 "도움말 (툴팁) 표시" AC 추가 | S1 A |

## 3. 실행 체크리스트 (PART 2 에서 진행)

- [x] 3.1 Persona 작성: 질문 답변 기준으로 personas.md 작성 (특성, 목표, 불편 사항, 사용 환경)
- [x] 3.2 스토리 골격: 선택한 분할 방식으로 스토리 목록 · 순서 확정
- [x] 3.3 정상 흐름 스토리 작성: FR-1 수집, FR-2 수동 입력 · CSV, FR-3 조회, FR-4 LLM 추천 · 확정, FR-5 매매 계획
- [x] 3.4 예외 흐름 반영: 수집 실패 (FR-1.5), 입력 오류 (FR-2.3), 70% 초과 (FR-3.4 · FR-5.5), 매수 불가 종목 · 규칙 위반 재요청 (FR-4.7 · FR-4.8), LLM 불가 (FR-4.13), 확정 검사 실패 (FR-4.11)
- [x] 3.5 인수 조건 작성: 질문 답변의 AC 형식 · 상세 수준으로 각 스토리에 AC 작성
- [x] 3.6 NFR 연결: 관련 NFR 을 스토리 AC 또는 "관련 NFR" 칸에 연결
- [x] 3.7 INVEST 점검: 스토리마다 Independent · Negotiable · Valuable · Estimable · Small · Testable 확인, 너무 큰 스토리는 분할
- [x] 3.8 Persona ↔ 스토리 매핑표 작성
- [x] 3.9 FR ↔ 스토리 추적표 작성 (연결 없는 FR · 근거 없는 스토리 0개 확인)
- [x] 3.10 personas.md · stories.md 저장

## 4. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1
스토리를 어떤 방식으로 나눌까요? (위 2절 표 참고)

A) 사용자 여정 기반 (수집 → 조회 → 추천 · 확정 → 계획)

B) 기능 기반 (FR-1 ~ FR-5 묶음별)

C) Epic 기반 — 기능 묶음 (FR-1 ~ FR-5) 을 Epic 으로, 그 아래 사용자 여정 순서로 작은 스토리 (권장: 추적성과 사용 흐름 둘 다 확보)

X) Other (please describe after [Answer]: tag below)

[Answer]: C

## Question 2
persona 를 어떻게 정의할까요?

A) 1개 — "DC 계좌를 직접 운용하는 직장인 (본인)" 하나만

B) 2개 — 위 사용자 + "앱 설정 · 유지보수 담당 (본인, API 키 설정 · 수집 화면 변경 대응)" 을 나눠서

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 3
persona 에 반영할 본인의 특성을 알려 주세요. (여러 개 선택 가능)

A) 투자 지식: ETF · 자산 배분 기본 개념은 알고 있음

B) 투자 지식: 초보 — 용어 · 비중 계산 설명이 화면에 있으면 좋음

C) 운용 빈도: 가끔 (분기 · 반기에 한 번 정도) 점검 · 리밸런싱

D) 운용 빈도: 자주 (매월 이상) 확인

E) 개발 지식: 코드 · 설정 파일을 직접 고칠 수 있음

X) Other (please describe after [Answer]: tag below)

[Answer]: A, B, C, E

## Question 4
스토리 크기 (세분화 수준) 는 어느 정도로 할까요?

A) 굵게 — FR 묶음 1개당 스토리 1 ~ 2개 (전체 8 ~ 10개 정도), 예외 흐름은 AC 로

B) 중간 — 정상 흐름과 주요 예외 흐름 (수집 실패, LLM 불가, 규칙 위반) 을 별도 스토리로 (전체 15 ~ 20개 정도) (권장)

C) 잘게 — 화면 동작 하나당 스토리 1개 (전체 25개 이상)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 5
인수 조건 (AC) 은 어떤 형식으로 쓸까요?

A) Given / When / Then (주어진 상황 / 동작 / 기대 결과) — 테스트 케이스로 옮기기 쉬움 (권장)

B) 체크리스트 — "~ 하면 ~ 된다" 문장 목록

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6
AC 에 구체적인 예시 숫자를 넣을까요? (예: "총 적립금 1,000만 원, 위험자산 750만 원이면 75% 로 경고 표시")

A) 넣는다 — 비중 · 수량 · 한도 계산 스토리에는 예시 숫자를 넣어 테스트 기대값으로 쓴다 (권장)

B) 넣지 않는다 — 조건만 문장으로

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7
스토리마다 우선순위를 표시할까요? (MVP 범위 판단용)

A) 표시한다 — Must (MVP 필수) / Should / Could

B) 표시하지 않는다 — 요구사항의 모든 기능이 MVP 범위

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8
"LLM 추천" 스토리에서 성공을 어떻게 판단할까요? (LLM 결과는 매번 다르므로 AC 기준이 필요)

A) 형식 · 규칙 기준 — 추천안이 형식 (종목 · 비중 · 이유 · 요약 · 출처) 을 갖추고, 비중 합계 100% · 위험자산 ≤ 목표 비중 · 70% · 모든 종목 매수 가능이면 성공 (추천 내용의 투자 품질은 AC 로 판단하지 않음) (권장)

B) A + 내용 기준 — 사용자가 입력한 선호 · 제외 조건 (예: 특정 테마 제외) 이 추천안에 지켜졌는지도 AC 로 확인

X) Other (please describe after [Answer]: tag below)

[Answer]: A
