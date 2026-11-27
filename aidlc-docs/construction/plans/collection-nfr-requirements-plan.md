# NFR Requirements 계획 — U2 collection

- 입력: [collection functional-design](../collection/functional-design/) (Q1 B · Q2 B · Q7 B, 나머지 A), [requirements.md](../../inception/requirements/requirements.md) NFR-3 · 4 · 6 · 7, [core nfr-requirements](../core/nfr-requirements/) (CNFR, core tech-stack 은 "U2 = Playwright (Python, Chromium)" 로 적어 둠), 화면 탐색 도구 `.lab/screen-explorer` (2026-11-26 실제 삼성증권 화면에서 동작 확인: 설치된 Edge 를 원격 디버깅 포트로 띄우고 Playwright 가 그 창에 붙는 방식)
- 산출물: `aidlc-docs/construction/collection/nfr-requirements/` — nfr-requirements.md, tech-stack-decisions.md

## 1. 범주별 평가

| 범주 | 해당 여부 | 근거 | 질문 |
| --- | --- | --- | --- |
| 성능 | **질문 없음** | NFR-4 (로그인 뒤 60초, 50개) 그대로. 단계별 대기 시간은 아래 2절 | — |
| 확장성 | **질문 없음** | 사용자 1명, 수집 하루 몇 번, 동시 1개 | — |
| 가용성 | **질문 없음** | 삼성증권 화면이 바뀌면 실패 → 직접 입력 · CSV (FR-1.5) 로 대체. 별도 가용성 설계 없음 | — |
| 보안 | 해당 | 브라우저를 띄우는 방식에 따라 다른 프로그램이 그 브라우저에 붙을 수 있는지가 달라짐 | Q1 |
| 기술 스택 | 해당 | 브라우저 띄우는 방식, 선택자 설정 형식 | Q1, Q2 |
| 신뢰성 · 유지보수성 | 해당 | 화면 견본 (테스트용 HTML) 을 어떻게 만들지 — 실제 화면에는 금액 · 이름이 있음 | Q3 |
| 사용성 | **질문 없음** | FD 에서 정함 (로그인 완료 버튼 · 진행 · 실패 안내) | — |

## 2. 질문 없이 정하는 것

- **라이브러리**: Playwright (Python, async API). 설치된 Edge 를 쓰므로 Playwright 의 브라우저 내려받기 (`playwright install`) 는 하지 않음 (core tech-stack 의 "Chromium 설치" 를 고침)
- **대기 시간**: 화면 이동 15초, "조회" 뒤 표가 나타날 때까지 15초, 요소 찾기 10초. 넘으면 그 항목 `READ_FAILED`. 로그인 뒤 전체 60초 목표 (NFR-4), 작업 전체 420초 (로그인 대기 300초 포함)
- **프로필 위치**: `data/browser-profile/` (데이터 폴더 안 → 버전 관리 제외, U1 백업 대상 아님)
- **테스트**: 기본 `pytest` 는 브라우저 · 인터넷 없이 (가짜 P1 세션 + 저장한 화면 견본 HTML 을 읽는 파서 테스트). 실제 수집은 사용자가 1회 수동 확인 (unit 완료 기준)

## 3. 실행 체크리스트

- [x] 3.1 질문 답변 반영 (Q1 A · Q2 A · Q3 A)
- [x] 3.2 nfr-requirements.md: U2 NFR (KNFR-*) — 성능 · 신뢰성 · 보안 · 유지보수성 · 사용성, 원 NFR 대응
- [x] 3.3 tech-stack-decisions.md: Playwright · 브라우저 실행 방식 · 선택자 설정 형식 · 화면 견본 · 의존성
- [x] 3.4 점검: NFR-3 · 4 · 6 · 7 이 들어갔는지 (nfr-requirements.md 6절)

## 4. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요. 권장안은 **굵게** 표시했습니다.

## Question 1 (기술 스택 · 보안 — 브라우저 띄우는 방식)
설치된 Edge 를 앱 전용 프로필로 띄우는 방법이 두 가지입니다.

A) **화면 탐색 도구와 같은 방식 (권장)**: 앱이 Edge 를 보통 프로그램처럼 실행하되 원격 디버깅 포트 (127.0.0.1 의 정해진 포트, 예: 9333) 를 열고, Playwright 가 그 창에 붙음. 2026-11-26 실제 삼성증권 화면 (보안 프로그램 포함) 에서 동작이 확인됨. 창이 열려 있는 동안 내 PC 의 다른 프로그램도 그 포트로 브라우저를 조작할 수 있음 (외부 컴퓨터는 불가) — 수집이 끝나 창을 열어 둘 때도 포트가 열려 있음 (FD Q7 B)

B) Playwright 가 Edge 를 직접 띄움 (`launch_persistent_context`, 포트를 열지 않음): 다른 프로그램이 붙을 수 없지만, 자동화 표시가 붙은 브라우저라 삼성증권 보안 프로그램 · 로그인이 막힐 수 있음 (아직 확인 안 됨). 앱을 끄면 창도 닫힘

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (유지보수성 — 선택자 설정 형식)
화면 주소 · 선택자 · 표 머리 글자를 한 곳에 모읍니다 (NFR-7, US-03). 어떤 형식으로 둘까요?

A) **파이썬 모듈 1개 (`collection/adapters/selectors.py`) (권장)**: 항목마다 이름 · 선택자 · 설명. 값이 잘못되면 테스트가 바로 잡음. 고친 뒤 앱을 다시 시작하면 적용

B) 설정 파일 1개 (`selectors.toml`, 소스 폴더): 프로그래밍을 몰라도 고치기 쉬움. 형식 검사 코드를 따로 둠

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (신뢰성 — 테스트용 화면 견본)
수집기의 화면 읽기를 테스트하려면 계좌잔고 화면의 HTML 견본이 필요합니다. 화면 탐색 도구가 저장한 실제 HTML (`.lab/screen-explorer/out/`) 에는 내 금액 · 상품명 · 이름 (가려지지 않은 부분) 이 들어 있습니다. 어떻게 만들까요?

A) **실제 화면의 구조 (표 · 열 · 버튼) 만 본떠 만든 견본, 값은 지어낸 숫자 · 상품명 (권장)**: 저장소에 개인 정보가 남지 않음. 실제 화면과 다를 위험은 수동 실제 수집 1회로 확인

B) 실제 HTML 에서 계좌번호 · 이름만 가린 견본: 실제 화면과 가장 같지만 금액 · 보유 상품이 테스트 파일에 남음 (버전 관리에 올라감)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
