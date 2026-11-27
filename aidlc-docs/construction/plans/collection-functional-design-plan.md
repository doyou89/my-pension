# Functional Design 계획 — U2 collection

- 입력: [unit-of-work.md](../../inception/application-design/unit-of-work.md) (U2), [unit-of-work-story-map.md](../../inception/application-design/unit-of-work-story-map.md) (US-01 ~ US-03), [stories.md](../../inception/user-stories/stories.md), [requirements.md](../../inception/requirements/requirements.md) FR-1.1 ~ 1.6 · NFR-3 · 4 · 6 · 7 · OD-3, [component-methods.md](../../inception/application-design/component-methods.md) C6 · C14 · P1, U1 FD "자동 수집 값 넣는 규칙" (R3 B · R8 · R10 B), [core-functional-design-review-questions.md](core-functional-design-review-questions.md) 화면 탐색 결과 (2026-11-26, `.lab/screen-explorer/out/`)
- 산출물: `aidlc-docs/construction/collection/functional-design/` — business-logic-model.md, business-rules.md, domain-entities.md, frontend-components.md
- 범위: 기술 중립적 수집 흐름 · 규칙 · 화면 (Playwright 사용법 · 선택자 값 · 브라우저 설정 세부는 NFR · Code Generation)

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 책임 | C6 CollectionService (로그인 대기 → 잔고 읽기 → 검증 → 저장, 실패 시 저장 안 함), C14 삼성증권 수집기 (보이는 브라우저 창, 조회 화면만, 선택자 한 곳, 실패 로그), 수집 화면 · 진행 상태 · 실패 안내 |
| 스토리 | US-01 자동 수집 (AC 6), US-02 실패 알림 · 대체 안내 (AC 4), US-03 화면 변경 대응 (AC 3) — AC 13개 |
| U1 에서 받는 것 | 스냅샷 저장 (출처 AUTO), 입력 검증 (BR-IN), 작업 실행기 (COLLECT, 로그인 대기 `PM_LOGIN_TIMEOUT_S` 300초 · 수집 `PM_COLLECT_TIMEOUT_S` 420초), 로그 가림 (계좌번호), 현황 화면 · 직접 입력 · CSV 화면, 포트 P1 자리 |
| U3 와의 연결 | 매수 가능 목록 전달 (`CatalogService.refresh_tradable`, BROKER) — Question 8 |
| 화면 탐색으로 확인된 것 | 수집 화면 = **인터넷뱅킹 > 잔고/거래내역 > 계좌잔고, 퇴직연금 탭** (`accountBalance.do`): 계좌 선택 (계좌유형 "퇴직연금(DC)" 표시) → "조회" → 상품 표 (상품명 (상품코드) · 수량 · 매입원금 · 평가금액 · 단순수익률 · 평가손익, 상품마다 2줄) + 요약 표 (현금성자산 · 총 평가금액 · 매수가능금액). 조회전용 로그인으로 조회됨, 계좌 비밀번호 입력 없음. 퇴직연금 > 상품매매 메뉴는 인증서 로그인 전용 |

## 2. 질문 없이 정하는 것 (요구사항 · 이전 결정으로 정해짐)

- **로그인은 사용자가 직접** (FR-1.2): 어떤 입력 칸에도 값을 넣지 않음, 로그인 정보 · 쿠키 값을 앱이 읽거나 저장하지 않음
- **값 넣는 규칙** (U1 R3 B · R8 · R10 B): ETF = 현재가 (평가금액 ÷ 수량) · 평균 매입가 (매입원금 ÷ 수량), 국채 · 예금 = 평가금액 · 매입원금 직접 입력, 현금성자산 = 예수금. 화면의 평가손익 · 단순수익률 · 평가금액은 `reported_*` 에 보관
- **종목 종류는 상품코드 모양으로** (화면 탐색 R8): `A` + 6자리 = ETF, `KR` + 10자리 = 채권, 6자리 숫자 = 예금, `A00001` · 이름 "현금성자산" = 예수금 (현금성)
- **전부 아니면 안 함** (FR-1.5, NFR-6): 한 항목이라도 못 읽으면 저장하지 않고, 읽지 못한 항목 이름을 알림 + 직접 입력 · CSV 버튼
- **조회 전용** (FR-1.6): 정해 둔 조회 화면 주소 · "조회" 버튼만 쓰고, 이름에 주문 · 매수 · 매도 · 이체 · 신청 · 변경 · 해지가 들어간 요소는 누르지 않음 (탐색 도구의 guard 와 같은 원칙)
- **선택자 한 곳** (NFR-7, US-03): 화면 주소 · 선택자 · 표 머리 글자를 설정 1개에 모음. 실패 로그에 항목 이름 · 선택자 · 시각 (계좌번호 · 로그인 정보 없음)
- **입력 검증**: 읽은 값으로 만든 스냅샷도 U1 BR-IN 검증을 거침 (직접 입력과 같은 규칙)

## 3. 실행 체크리스트

- [x] 3.1 질문 답변 반영 · 모호한 답 확인 (Q1 B · Q2 B · Q7 B, 나머지 A. 모호한 답 없음 — Q1 B + Q7 B 조합은 "열려 있는 앱 브라우저를 다음 수집에 다시 씀" 으로 정리)
- [x] 3.2 domain-entities.md: RawBalance (읽은 상품 줄 · 요약), ReadFailure, CollectionResult, CollectedHolding 변환 규칙, SelectorConfig 항목 목록
- [x] 3.3 business-rules.md: 로그인 (BR-LOGIN-*), 화면 이동 · 조회 전용 (BR-NAV-*), 읽기 · 변환 (BR-READ-*), 검증 · 저장 (BR-SAVE-*), 실패 · 안내 (BR-CFAIL-*), 로그 (BR-CLOG-*), AC ↔ 규칙 표
- [x] 3.4 business-logic-model.md: 수집 흐름 (시작 → 브라우저 → 로그인 대기 → 계좌 선택 · 조회 → 표 읽기 → 변환 → 검증 → 저장 → 닫기), 실패 · 취소 흐름, 화면 탐색 값 (2026-11-26) 으로 검산 예시
- [x] 3.5 frontend-components.md: 잔고 수집 버튼 (현황 · 직접 입력 화면), 진행 상태 · 로그인 안내, 실패 안내 (못 읽은 항목 + 직접 입력 · CSV 버튼), 성공 뒤 현황 이동
- [x] 3.6 점검: US-01 ~ US-03 AC 13개 ↔ 규칙 · 흐름, 앞 unit 문서 (U1 BR-JOB-02, U3 BR-CAT-04 BROKER) 와 맞는지

## 4. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요. 권장안은 **굵게** 표시했습니다.

## Question 1 (연동 지점 — 브라우저 프로필)
수집할 때 여는 브라우저 (설치된 Edge) 의 프로필을 어떻게 할까요? 화면 탐색 도구는 전용 프로필을 남겨 두었습니다.

A) **매번 새 임시 프로필로 열고 수집이 끝나면 지움 (권장)**: 쿠키 · 로그인 흔적이 남지 않음 (FR-1.2 취지). 삼성증권 보안 프로그램이 매번 확인 창을 띄울 수 있음

B) 앱 전용 프로필을 `data/` 아래에 남겨 둠: 보안 프로그램 · 사이트 설정이 유지되어 편하지만, 쿠키가 남아 로그인 상태가 이어질 수 있음 (화면 탐색 도구와 같은 방식)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 2 (비즈니스 로직 — 로그인 완료 판단)
사용자가 로그인을 마쳤는지 어떻게 알까요?

A) **2초마다 화면을 보고, 로그아웃 버튼 (또는 "MY자산" 메뉴의 내 이름 영역) 이 나타나면 완료로 봄. 로그인 대기 300초 (`PM_LOGIN_TIMEOUT_S`) 를 넘거나 브라우저 창을 닫으면 취소 (US-02-AC4) (권장)**

B) 사용자가 로그인한 뒤 앱 화면의 "로그인 완료" 버튼을 누르면 진행 (자동 판단 없음)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 3 (데이터 흐름 — 읽을 화면)
U1 에서 "계좌잔고 퇴직연금 탭 = 기준, 종합잔고 = 보조 (계좌유형 확인 · ETF 당일 가격 참고)" 로 정했습니다. 수집에서 종합잔고도 읽을까요?

A) **계좌잔고 퇴직연금 탭만 읽음 (권장)**: 이 화면의 계좌 선택 칸에 "퇴직연금(DC)" 가 표시되어 계좌 확인이 되고, 값 (전일 종가 기준) 이 퇴직연금 총 평가금액과 맞음. 화면 1개라 빠르고 깨질 곳이 적음

B) 종합잔고도 읽어 ETF 당일 가격 · 계좌유형을 한 번 더 확인 (화면 2개, 두 화면을 종목명으로 맞춰야 함)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (비즈니스 규칙 — DC 계좌 고르기)
계좌잔고 화면의 계좌 선택 칸에서 DC 계좌를 어떻게 고를까요?

A) **계좌 선택 칸에서 "퇴직연금(DC)" 가 붙은 계좌를 고름. 그런 계좌가 없거나 2개 이상이면 수집을 멈추고 안내 (권장)**: 계좌번호를 설정에 둘 필요 없음

B) `.env` 에 DC 계좌번호 끝 2자리 (예: 28) 를 적고 그 계좌를 고름 (DC 계좌가 여러 개일 때 대비)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (비즈니스 규칙 — 알 수 없는 상품)
상품코드 모양으로 종류를 정합니다 (ETF · 채권 · 예금 · 현금성). 이 모양에 맞지 않는 상품 (예: 펀드 · ELB · 리츠 등) 이 있으면 어떻게 할까요?

A) **수집을 멈추고 "알 수 없는 상품 종류: {상품명} ({상품코드})" 를 알린 뒤 직접 입력 · CSV 를 안내 (권장)**: 잘못된 종류로 저장되는 일이 없음 (전부 아니면 안 함)

B) 종류 "주식" (위험, 자산군 기타) 으로 저장하고 현황 화면에 "종류 확인 필요" 표시

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6 (오류 처리 — 읽은 값 맞춰 보기)
저장하기 전에 읽은 값을 화면의 합계와 맞춰 볼까요?

A) **상품 평가금액 합 = 화면의 "총 평가금액" 인지 확인하고, 다르면 "총 평가금액이 상품 합계와 맞지 않습니다" 로 수집 실패 (저장 안 함) (권장)**: 표의 줄을 빠뜨리거나 잘못 읽은 경우를 잡음 (2026-11-26 화면에서 합이 정확히 맞았음)

B) 맞춰 보지 않음 (항목별로 읽히면 저장)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7 (연동 지점 — 수집 뒤 브라우저)
수집이 끝나면 (성공 · 실패 모두) 브라우저 창을 어떻게 할까요?

A) **앱이 연 브라우저 창을 닫음 (권장)**: 로그인 상태가 남지 않음

B) 열어 둠 (사용자가 이어서 삼성증권에서 주문할 수 있게)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 8 (연동 지점 — 삼성증권 매수 가능 목록)
U3 는 매수 가능 목록을 "규칙 추정" 으로 두고 U2 에서 삼성증권 화면으로 바꾸기로 했습니다 (BR-CAT-04). 그런데 매수 가능 상품이 나오는 "퇴직연금 > 상품매매" 메뉴는 **인증서 로그인 전용**이라 조회전용 로그인으로는 들어갈 수 없었습니다 (화면 탐색 2026-11-26). 어떻게 할까요?

A) **이번 U2 에서는 매수 가능 목록을 읽지 않음 — 규칙 추정을 그대로 쓰고, 잔고 수집만 함 (권장)**: 요구사항 FR-1 (잔고 수집) 은 모두 충족. 매수 가능 목록 읽기는 나중에 화면을 확인한 뒤 별도로

B) 사용자가 인증서로 로그인했을 때만 상품매매 화면의 매수 가능 목록도 읽음 (화면을 아직 못 봐서 선택자를 정할 수 없음 → 다음 화면 탐색이 필요)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9 (비즈니스 규칙 — 수집과 종목 목록 갱신의 동시 실행)
U1 은 "수집 (COLLECT) 과 종목 목록 갱신 (CATALOG) 은 둘 다 브라우저를 써서 동시에 실행하지 않음 (BR-JOB-02)" 으로 정했습니다. 그런데 U3 의 종목 목록 갱신은 브라우저가 아니라 공공데이터포털 API 를 씁니다. 어떻게 할까요?

A) **동시 실행 허용: CATALOG 를 브라우저 작업에서 빼고 BR-JOB-02 를 "브라우저 작업 (COLLECT) 은 한 번에 하나" 로 고침 (권장)**

B) 지금대로 둘을 동시에 실행하지 않음 (단순하지만 목록 갱신 중에는 수집을 못 함)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10 (프런트엔드 — 수집 성공 뒤)
수집이 성공하면 화면을 어떻게 할까요? (US-01-AC4: "현황 화면이 새 스냅샷으로 바뀐다")

A) **현황 화면으로 자동 이동하고 위에 "삼성증권에서 잔고를 수집했습니다 (종목 n개, 예수금 m원)" 표시 (권장)**

B) 진행 상태에 "완료" 와 "현황 보기" 링크만 표시

X) Other (please describe after [Answer]: tag below)

[Answer]: A
