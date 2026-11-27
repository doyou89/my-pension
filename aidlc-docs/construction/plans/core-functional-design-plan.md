# Functional Design 계획 — U1 core

- 입력: [unit-of-work.md](../../inception/application-design/unit-of-work.md) (U1), [unit-of-work-story-map.md](../../inception/application-design/unit-of-work-story-map.md) (US-04 ~ US-08), [stories.md](../../inception/user-stories/stories.md), [components.md](../../inception/application-design/components.md) · [component-methods.md](../../inception/application-design/component-methods.md) (C1, C2, C3, C5, C7, C8, C13)
- 산출물: `aidlc-docs/construction/core/functional-design/` — business-logic-model.md, business-rules.md, domain-entities.md, frontend-components.md
- 범위: 기술 중립적 비즈니스 로직 (테이블 · 프레임워크 세부는 NFR Design · Code Generation)

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 책임 | 공통 도메인 모델 (C1), 현황 계산 (C2), 규칙 검증 (C3 — 입력 · 비중 · 매수 가능 · 추천 조건, U3 · U4 재사용), 작업 관리 (C5), 잔고 직접 입력 · CSV (C7), 현황 조회 · 분류 (C8), 화면 골격 · 현황 · 입력 화면 (C13) |
| 스토리 | US-04 직접 입력, US-05 CSV, US-06 종목별 현황, US-07 분류 지정, US-08 자산군 비중 · 위험자산 한도 |
| 경계 | 외부 연동 없음. 자동 수집 (U2), 추천 · 종목 목록 (U3), 매매 계획 (U4) 은 제외하되, U1 의 모델 · 검증이 그 unit 들의 요구 (US-10-AC2, US-12, US-13) 를 담을 수 있게 설계 |

## 2. 실행 체크리스트

- [x] 2.1 domain-entities.md: Snapshot · Holding · Classification · AssetClass · Job · Violation 등 엔티티 · 속성 · 관계, U3 · U4 가 쓰는 공통 타입 (RecommendationRequest, TargetPortfolio 개요) 의 U1 소유 범위
- [x] 2.2 business-rules.md: 입력 검증 규칙 (BR-IN-*), 분류 기본값 · 변경 규칙 (BR-CL-*), 현황 계산 규칙 (BR-CALC-*), 위험자산 한도 규칙 (BR-RISK-*), 비중 · 매수 가능 · 추천 조건 공통 검증 (BR-W-*), 작업 규칙 (BR-JOB-*), 표시 형식 (BR-FMT-*)
- [x] 2.3 business-logic-model.md: 흐름 — 직접 입력 저장, CSV 미리보기 · 저장, 현황 계산, 분류 수정, 작업 수명 주기. US-04 ~ US-08 AC 예시 숫자로 계산 검산
- [x] 2.4 frontend-components.md: 화면 골격 (레이아웃 · 메뉴), 현황 화면, 직접 입력 화면, CSV 화면, 공통 부품 (금액 · % 표시, 도움말 툴팁, 작업 상태 표시), 폼 검증 · 엔드포인트 연결
- [x] 2.5 추적 점검: US-04 ~ US-08 의 AC 18개가 모두 규칙 · 흐름에 반영됨 (AC ↔ 규칙 표)

## 3. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1 (도메인 모델 — 종목 종류)
직접 입력 · CSV 로 넣은 종목이 ETF 인지 국채인지 어떻게 알까요? (분류 기본값 "ETF = 위험, 국채 = 안전" 에 필요. 종목 목록 (KRX) 은 U3 에서 생김)

A) **입력 칸에 "종류 (ETF · 국채 · 기타)" 를 둔다 (권장)**: 직접 입력은 선택 칸, CSV 는 열 1개 추가. U3 이후에는 종목 목록에서 자동으로 채움

B) 종목코드 모양으로 추정 (예: 숫자 6자리 = ETF, 그 외 = 국채). 틀릴 수 있어 사용자가 분류에서 고침

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (비즈니스 규칙 — 국채 평가금액)
국채는 가격이 "액면 10,000원당 가격" 처럼 표시되어 `수량 × 현재가` 가 실제 평가금액과 다를 수 있습니다. 평가금액을 어떻게 정할까요?

A) **평가금액을 직접 넣을 수 있게 한다 (권장)**: 기본은 `수량 × 현재가`, 국채 (또는 모든 종목) 는 평가금액 칸에 값을 넣으면 그 값을 우선 사용. 매매 계획의 수량 계산용 "1단위 가격" 은 `평가금액 ÷ 수량` 으로 환산

B) 항상 `수량 × 현재가` 로 계산. 국채는 사용자가 현재가를 "1단위당 원화 가격" 으로 환산해 입력

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (비즈니스 규칙 — 필수 항목)
직접 입력 · CSV 의 필수 항목은 무엇입니까?

A) **종목코드 · 종목명 · 종류 · 수량 · 현재가 필수, 평균 매입가는 선택 (권장)**: 평균 매입가가 없으면 평가손익 · 수익률은 "-" 로 표시 (비중 · 위험자산 계산에는 영향 없음)

B) 모든 항목 필수 (평균 매입가 포함)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (비즈니스 규칙 — 중복 · 0 수량)
같은 종목코드가 두 번 입력되거나, 수량이 0 인 행은 어떻게 할까요?

A) **같은 종목코드 중복 = 오류 (어느 행인지 표시), 수량 0 행 = 저장 때 제외 (권장)**

B) 같은 종목코드는 수량을 합치고 평균 매입가는 가중 평균, 수량 0 행은 그대로 저장

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (도메인 모델 — 자산군 목록)
자산군 (US-07, US-08) 은 어떻게 관리할까요?

A) **기본 목록 + 사용자 추가 (권장)**: 기본 = 국내주식 ETF, 해외주식 ETF, 채권 ETF, 국채, 기타, 현금 (현금은 고정). 사용자가 이름을 추가할 수 있음

B) 기본 목록만 고정 (추가 불가)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6 (비즈니스 규칙 — 분류 기본값)
새 종목의 자산군 기본값은 무엇으로 할까요? (위험 · 안전 기본값은 FR-3.3 으로 확정: ETF = 위험, 국채 · 현금 = 안전, 기타 = 위험)

A) **종류에 따라: ETF → "국내주식 ETF", 국채 → "국채", 기타 → "기타". 사용자가 바꾸면 종목코드 기준으로 저장해 다음 스냅샷에도 유지 (권장)**

B) 모든 새 종목을 "미분류" 로 두고 사용자가 지정할 때까지 현황에 "분류 필요" 표시 (위험 · 안전은 기본값으로 계산)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7 (데이터 흐름 — CSV 형식)
CSV 형식을 어떻게 할까요?

A) **엑셀 저장 형식 둘 다 허용 (권장)**: UTF-8 (BOM 포함 · 미포함) 과 CP949 (엑셀 기본 한글) 자동 판별. 열: 종목코드, 종목명, 종류, 수량, 평균매입가, 현재가, 평가금액 (선택). 예수금은 종목코드 칸에 `CASH` 를 쓴 행 1개 (평가금액 칸에 금액)

B) UTF-8 만 허용, 예수금은 업로드 화면에서 따로 입력

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8 (데이터 흐름 — 스냅샷 이력)
지난 스냅샷은 어떻게 다룰까요? (추이 화면은 범위 밖)

A) **모두 보관, 화면은 최근 스냅샷만 사용 (권장)**: 삭제 기능 없음. 현황 화면에서 "이전 스냅샷 목록 (시각 · 출처)" 만 볼 수 있음

B) 모두 보관 + 잘못 넣은 스냅샷을 삭제하는 기능 제공 (최근 것을 지우면 그 전 것이 현황에 표시)

C) 최근 스냅샷 1개만 보관 (새로 저장하면 이전 것 덮어씀)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9 (비즈니스 규칙 — 반올림)
비중 · 수익률 계산과 표시에서 반올림은 어떻게 할까요?

A) **계산은 원 단위 정수 · 소수 정밀 값 그대로, 표시만 소수점 둘째 자리 반올림 (권장)**: 한도 판정 (70% 초과 여부) 도 반올림 전 값으로. 그래서 표시값 합계가 100.00% 가 아닐 수 있음 (예: 99.99%)

B) 각 비중을 소수점 둘째 자리로 반올림한 값으로 판정 · 표시

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10 (프런트엔드 — 분류 수정 위치)
종목 분류 (자산군 · 위험/안전) 는 어디서 고칩니까?

A) **현황 표의 각 행에서 바로 선택 (드롭다운), 바꾸면 비중 · 위험자산이 즉시 다시 계산 (권장)**

B) 별도 "종목 분류" 화면에서 한꺼번에 수정

X) Other (please describe after [Answer]: tag below)

[Answer]: B
