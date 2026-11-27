# Functional Design 계획 — U3 recommendation

- 입력: [unit-of-work.md](../../inception/application-design/unit-of-work.md) (U3), [unit-of-work-story-map.md](../../inception/application-design/unit-of-work-story-map.md) (US-09 ~ US-14), [stories.md](../../inception/user-stories/stories.md), [requirements.md](../../inception/requirements/requirements.md) (FR-4.1 ~ 4.13, NFR-3 · 5a · 8 · 9 · 12, OD-1), [components.md](../../inception/application-design/components.md) · [component-methods.md](../../inception/application-design/component-methods.md) (C9, C10, C11, C15, C16, P2, P3), [services.md](../../inception/application-design/services.md) (S4, S5, S6, S8), U1 FD · 코드 (`aidlc-docs/construction/core/`, `src/pension_manager/core/`)
- 산출물: `aidlc-docs/construction/recommendation/functional-design/` — business-logic-model.md, business-rules.md, domain-entities.md, frontend-components.md
- 범위: 기술 중립적 비즈니스 로직 (Claude SDK 사용법 · 모델 · 테이블 세부는 NFR Requirements · NFR Design · Code Generation)

## 1. unit 맥락

| 항목 | 내용 |
| --- | --- |
| 책임 | C9 추천 (조건 검증 · 추천 작업 · 재요청 최대 2회 · 180초 · 대체 안내), C10 목표 포트폴리오 (편집 · 확정 · 이력 · 직접 입력), C11 종목 목록 (상장 · 매수 가능 목록 저장 · 검색 · 갱신), C15 Claude 어댑터, C16 KRX 목록 어댑터, 추천 · 편집 · 확정 · 설정 화면 |
| 스토리 | US-09 API 키, US-10 조건 · 요청, US-11 추천안 보기, US-12 검증 · 재요청, US-13 수정 · 확정, US-14 LLM 불가 (AC 27개) |
| U1 에서 받는 것 | 모델 (`RecommendationRequest` · `WeightLine` · `TargetPortfolio` · `DcRules` 자리), 검증 (`validate_request` BR-W-04 · `validate_weights` BR-W-01 ~ 03 · `validate_tradable` BR-W-05), `compare_to_target`, 작업 (RECOMMEND · CATALOG, 시간 제한), 설정 (`ANTHROPIC_API_KEY` SecretStr), 화면 골격 · 메뉴 자리 |
| 경계 | 삼성증권 화면에서 매수 가능 목록을 읽는 부분은 U2 (그 전까지 쓸 대체 출처를 여기서 정함). 매매 수량 계산은 U4 (단, U4 가 쓸 가격 출처 OD-1 은 여기서 정함) |
| 미결 결정 | OD-1 (보유하지 않은 목표 종목의 가격 출처) — Question 17 |

## 2. 실행 체크리스트

- [x] 2.1 domain-entities.md: Instrument · CatalogSnapshot (상장 · 매수 가능, 갱신 시각 · 출처), RecommendationRequest (확정 필드), DcRules (내용), RecommendationDraft (종목 줄 · 현금 · 전략 요약 · 출처), RecommendationOutcome (시도 이력 · 남은 위반 · 실패 원인), PortfolioDraft · DraftCheck, TargetPortfolio (확정 필드 · 이력), LlmStatus. U1 자리 타입과 `ports/external.py` 시그니처 확정 범위
- [x] 2.2 business-rules.md: 추천 조건 (BR-REQ-*), LLM 전송 범위 · 민감 정보 (BR-PRIV-*), 응답 검증 · 재요청 (BR-REC-*), 종목코드 정규화 · 종목 목록 (BR-CAT-*), 위험 · 안전 구분 (BR-RISK-U3-*), 편집 · 확정 (BR-TP-*), LLM 불가 · 대체 (BR-FB-*), 표시 문구 (참고용 · 외부 전송 안내)
- [x] 2.3 business-logic-model.md: 흐름 — 추천 요청 → 시도 루프 (검증 · 재요청 · 시간 초과), 추천안 화면 (현재 보유와 비교), 초안 편집 · 다시 계산, 확정 (이력), 직접 입력, LLM 불가 대체, 종목 목록 갱신. US-11-AC2 · US-12 · US-13 AC 예시 숫자로 검산
- [x] 2.4 frontend-components.md: 추천 조건 화면, 진행 상태, 추천 결과 (표 · 비교 · 위반 · 출처 · 참고용 문구), 편집 표 (비중 수정 · 삭제 · 종목 검색 추가 · 합계 · 위험자산 즉시 계산), 확정, 직접 입력, 설정 (LLM 상태 · 목록 갱신 시각 · 갱신 버튼), 엔드포인트 · data-testid
- [x] 2.5 추적 점검: US-09 ~ US-14 의 AC 27개 ↔ 규칙 · 흐름 표, OD-1 결정 반영 (requirements.md 미결 결정 표 갱신 포함)

## 3. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요. 권장안은 **굵게** 표시했습니다.

## Question 1 (연동 지점 — KRX 상장 목록 출처)
US-12 검증의 ① "KRX 상장 ETF · 국채 목록" 을 어디서 받을까요? (실제로 받을 수 있는지는 NFR Requirements 에서 시험 호출로 확인하고, 막혀 있으면 이 답의 대체 경로를 씀)

A) **공공데이터포털 (data.go.kr) 금융위원회 OpenAPI (권장)**: "증권상품시세정보" (ETF) · "채권시세정보" (국채). 공식 API 라 안정적이고 종가도 함께 옴 (Question 17 에 사용). 무료 인증키를 한 번 발급받아 `.env` 에 넣어야 함 (API 키와 같은 방식으로 보호). 전 영업일 기준 자료

B) KRX 정보데이터시스템 화면의 다운로드 기능을 프로그램이 호출: 키가 필요 없지만 공식 API 가 아니어서 사이트가 바뀌면 깨질 수 있고, 로그인 없이 받을 수 있는지 확인이 필요함

C) 자동으로 받지 않음: 사용자가 KRX 사이트에서 내려받은 CSV 를 앱에 올림 (항상 가능하지만 갱신할 때마다 손이 감)

D) A 를 기본으로 하고, 실패하면 C (CSV 올리기) 로 대체

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (비즈니스 규칙 — U2 전 "매수 가능 목록")
US-12 검증의 ② "삼성증권 퇴직연금 매수 가능 목록" 은 U2 (자동 수집) 가 생겨야 화면에서 읽을 수 있습니다. 그 전에는 무엇을 매수 가능 목록으로 쓸까요?

A) **규칙으로 만든 추정 목록 (권장)**: 상장 ETF 중 레버리지 · 인버스 (종목명 · 유형 기준) 를 뺀 것 + 국고채. 화면에 "삼성증권 목록 미확인 (규칙 추정)" 을 표시. U2 가 실제 목록을 읽으면 그 목록으로 바꿈. 단점: 추정 목록에는 있지만 실제로는 DC 에서 못 사는 ETF (예: 파생 비중이 높은 상품) 가 섞일 수 있음 → 주문 때 발견

B) 사용자가 삼성증권 화면에서 복사한 종목코드 목록을 붙여넣기 · CSV 로 올림 (정확하지만 손이 감)

C) A 를 기본으로 하고, B (붙여넣기) 로 바꿔 넣을 수도 있게 함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (비즈니스 시나리오 — 목록 갱신 시점)
종목 목록이 비어 있거나 오래됐을 때 어떻게 할까요?

A) **비어 있으면 추천 · 확정 전에 "먼저 종목 목록을 갱신하세요" 와 갱신 버튼을 보여 주고 막음. 마지막 갱신이 7일보다 오래됐으면 경고만 표시 (진행 가능). 갱신은 사용자가 버튼을 누를 때만 (권장)**

B) 추천을 요청할 때 목록이 하루 넘게 지났으면 자동으로 먼저 갱신

C) 앱을 시작할 때마다 자동 갱신

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (도메인 모델 — 종목코드 맞추기)
같은 종목이 출처마다 다르게 적힙니다 (예: 삼성증권 · CSV `A069500`, KRX `069500`, 국채는 ISIN `KR1035010A12`). 현재 보유와의 비교 (US-11-AC2) · 검증 · 확정에서 종목을 어떻게 맞출까요?

A) **표준 코드로 바꿔서 비교 (권장)**: ETF · 주식은 앞의 `A` 를 뗀 6자리, 국채는 12자리 ISIN 을 표준으로 함. 저장된 잔고 코드는 그대로 두고, 비교할 때와 LLM 응답 · 목록을 저장할 때 표준 코드로 바꿈

B) U1 입력 단계부터 표준 코드로 바꿔 저장 (U1 코드 수정 · 이미 저장된 스냅샷 변환 필요)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (비즈니스 규칙 — 위험 · 안전 구분 기준)
DC 규칙에서는 채권 ETF · 채권혼합형 ETF (주식 40% 이하) 는 안전자산입니다. 추천 종목의 위험 · 안전 구분 (합계 70% 검사에 쓰임) 은 누가 정할까요?

A) **프로그램 판정 우선 (권장)**: ① 이미 분류를 저장한 종목은 그 분류 ② 없으면 종목명 · 기초지수 키워드 규칙 (채권 · 국고채 · 단기채 · 금리 → 채권 ETF 안전, 금 · 원유 → 원자재 ETF 위험, 미국 · S&P · 나스닥 등 → 해외주식 ETF 위험, 그 밖의 ETF → 국내주식 ETF 위험, 국채 → 안전). LLM 이 낸 구분은 참고로 보여 주고, 다르면 "구분 다름" 표시. 사용자가 편집 화면에서 고칠 수 있고, 확정하면 그 구분을 종목 분류 (U1 현황 · U4 계획) 에도 저장해 한 곳에서 일관되게 씀

B) LLM 이 낸 구분을 그대로 쓰고, 사용자가 고침 (현황 분류와 따로 관리)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6 (도메인 모델 — 정기예금과 목표 포트폴리오 범위)
정기예금은 매매 불가 · 유지입니다 (FR-5.10). 목표 포트폴리오의 100% 는 무엇을 기준으로 할까요?

A) **예금을 뺀 운용 부분이 100% (권장)**: LLM 에는 예금 금액 · 비중을 보내지 않고 (FR-4.5), 목표는 "ETF · 국채 · 현금" 으로 합계 100%. 운용 부분이 위험자산 70% 이하면 예금 (안전) 을 더한 계좌 전체도 70% 이하가 됨. 현재 보유와의 비교 (US-11-AC2) 도 예금을 뺀 운용 부분 기준으로 계산하고 화면에 그 기준을 표시. 실제 수량 계산은 U4

B) 계좌 전체가 100%: 예금을 현재 비중 그대로 고정 줄로 넣고, 나머지를 LLM 추천 비율로 나눠 배분 (화면은 계좌 전체 기준)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7 (연동 지점 — LLM 에 매수 가능 목록 보내기)
LLM 이 목록에 없는 종목을 내지 않게, 매수 가능 목록 (종목코드 · 종목명, 공개 정보이고 내 보유 정보가 아님) 을 요청에 넣을까요?

A) **넣는다 (권장)**: 목록 밖 종목 · 잘못된 코드로 재요청하는 일이 크게 줄어듦. ETF 약 800 ~ 1,000개라 요청 1회의 입력이 늘어남 (대략 2만 ~ 3만 토큰, 비용은 NFR Requirements 에서 추정)

B) 넣지 않는다: 요청이 짧고 싸지만, 위반 → 재요청이 자주 생길 수 있음

C) 국채 목록만 넣고 ETF 는 LLM 이 웹 검색으로 찾게 함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8 (비즈니스 규칙 — 목표보다 낮은 위험자산 비중)
목표 위험자산 비중이 60% 인데 추천안이 50% 처럼 목표보다 낮게 오면 어떻게 할까요? (높은 쪽은 US-12-AC4 대로 위반)

A) **목표에서 5%p 넘게 낮으면 위반으로 보고 재요청 (권장)**: 60% 목표면 55% ~ 60% 는 통과. 확정 단계 (사용자 편집) 에는 이 하한을 적용하지 않음 (사용자가 일부러 낮출 수 있음)

B) 낮은 것은 위반이 아님 (≤ 목표 · ≤ 70% 만 검사)

C) 정확히 목표와 같아야 함

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9 (비즈니스 규칙 — 비중 합계의 작은 오차)
LLM 이 33.33% × 3 = 99.99% 처럼 반올림 때문에 합계가 아주 조금 어긋나게 낼 수 있습니다. 어떻게 할까요?

A) **차이가 ±0.10%p 이하이면 현금 비중으로 맞추고 (현금이 0% 미만이 되면 맞추지 않음) "합계 맞춤: 현금 +0.01%p" 를 표시. 그보다 크면 위반 → 재요청 (권장)**

B) 맞추지 않음: 100.00% 가 아니면 모두 위반 → 재요청

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10 (오류 처리 — 응답 형식 오류 · 출처 없음)
LLM 응답이 정해진 형식에 맞지 않거나 (필드 누락 · 숫자 아님 · 같은 종목 중복), 웹 출처가 하나도 없으면 어떻게 할까요?

A) **형식 오류 · 중복 · 출처 없음 모두 "위반" 으로 보고 재요청 (재요청 2회 안에서). 3차까지 형식이 깨지면 작업 실패 "응답 형식 오류" → LLM 불가 대체 안내 (US-14). 3차까지 출처만 없으면 추천안은 보여 주되 "출처 없음" 경고 (확정은 가능) (권장)**

B) 형식 오류는 바로 작업 실패 (재요청 안 함), 출처 없음은 경고만

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 11 (비즈니스 규칙 — 종목 수)
추천안의 종목 수를 제한할까요? (현금 제외)

A) **추천 조건 화면에 "종목 수" (기본 3 ~ 8개, 사용자가 1 ~ 15 안에서 바꿈) 를 두고, 범위를 벗어나면 위반 → 재요청. 확정 단계 (사용자 편집) 에는 제한 없음 (권장)**

B) 제한 없음 (LLM 에 맡김)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 12 (프런트엔드 — 투자 성향 · 선호 · 제외 입력 형식)
추천 조건의 입력 형식을 어떻게 할까요?

A) **투자 성향은 선택 상자 5단계 (안정형 · 안정추구형 · 위험중립형 · 적극투자형 · 공격투자형, 기본 위험중립형). 선호 조건 · 제외 조건은 각각 자유 입력 칸 (200자 이하), 요청문은 1,000자 이하. 마지막에 쓴 조건을 다음에 미리 채움 (권장)**

B) 투자 성향도 자유 입력. 길이 제한 없음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 13 (비즈니스 규칙 — 입력문 속 민감 정보)
사용자가 요청문 · 선호 · 제외 칸에 직접 쓴 내용은 그대로 보냅니다 (FR-4.5). 계좌번호처럼 보이는 내용이 있으면 어떻게 할까요?

A) **요청 전에 검사해 경고하고 막음: 숫자 8자리 이상 연속 (하이픈 포함) 이 있으면 "계좌번호로 보이는 내용이 있습니다. 지우고 다시 요청하세요". 금액 · 종목명은 막지 않음 (권장)**

B) 경고만 하고 "그래도 보내기" 를 누르면 보냄

C) 검사하지 않음 (안내 문구만)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 14 (연동 지점 — "LLM 사용 가능" 판정)
US-09-AC1 의 "LLM 사용 가능" 은 언제 표시할까요?

A) **API 키가 설정되어 있으면 "사용 가능 (키 설정됨)" 으로 표시하고 시작 때 네트워크 호출은 하지 않음. 설정 화면에 "연결 확인" 버튼을 두어 사용자가 누를 때만 짧은 확인 요청을 보냄 (권장)**

B) 앱을 시작할 때마다 확인 요청을 보내 실제 연결 여부를 표시 (매번 비용 · 시간 발생)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 15 (데이터 흐름 — 추천 결과 보관)
추천 결과 (조건 · 각 시도의 추천안 · 위반 · 출처) 를 저장할까요?

A) **저장한다 (최근 20건 보관)**: 앱을 다시 켜도 마지막 추천 결과를 열어 편집 · 확정할 수 있고, 추천 이력 목록에서 이전 결과를 볼 수 있음. 실패한 요청은 원인만 저장 (권장)

B) 저장하지 않는다: 작업이 끝난 뒤 앱을 끄면 추천 결과는 사라지고, 확정한 포트폴리오만 남음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 16 (프런트엔드 — 편집 중인 초안)
추천안을 편집하다가 화면을 떠나면 어떻게 할까요?

A) **초안은 화면 (폼) 에만 두고, 바꿀 때마다 서버에 보내 합계 · 위험자산 · 위반만 다시 계산 (저장 안 함). 떠나면 편집 내용은 사라지고 추천 결과 (Question 15) 에서 다시 시작. 확정하지 않고 떠나려 하면 브라우저 확인 창 (권장)**

B) 초안도 서버에 저장해 다음에 이어서 편집

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 17 (미결 결정 OD-1 — 보유하지 않은 목표 종목의 가격)
U4 매매 계획은 새로 살 종목 (예: US-15-AC1 의 ETF C) 의 가격이 필요한데, 잔고 스냅샷에는 보유 종목 가격만 있습니다 (FR-5.2). 어디서 가져올까요?

A) **종목 목록을 갱신할 때 함께 받은 종가와 기준일을 저장해 쓰고 (Question 1 의 A · B · C 모두 종가 포함), U4 계획 화면에서 기준일을 표시하고 사용자가 가격을 고칠 수 있게 함. 보유 종목은 지금처럼 스냅샷 현재가 우선. FR-5.2 를 "스냅샷 현재가, 없으면 종목 목록 종가" 로 수정 (권장)**

B) U4 계획 화면에서 새로 살 종목의 가격을 사용자가 직접 입력 (FR-5.2 는 그대로, 입력 칸 추가)

C) 별도 실시간 시세 조회를 추가

X) Other (please describe after [Answer]: tag below)

[Answer]: A
