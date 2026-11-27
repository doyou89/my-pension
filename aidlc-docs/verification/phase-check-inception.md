# Traceability Check 결과 — ① Inception (Inception → Construction)

- **점검 시각**: 2026-11-26T14:45:22Z
- **회차**: 3 (1회차 2026-11-26T12:45:06Z 통과 → 2회차 통과 · 일관성 경고 5건 → 사용자 보완 요청으로 문서 보완 후 재점검)
- **대상 결정**: 인자 `inception`
- **점검 시점 참고**: CONSTRUCTION core 의 Functional Design · NFR Requirements 승인, NFR Design 승인 대기 중. 1회차 이후 FD (core) 검토 답변 R1 ~ R9 반영으로 requirements.md (FR-2.1 · 3.2 · 3.3 수정, FR-5.10 신설) · stories.md (US-04-AC1 · US-05-AC1 · US-07-AC1 수정, US-15-AC10 신설) · story map · execution-plan 이 바뀜
- **입력 파일**:
  - aidlc-docs/inception/requirements/requirements.md
  - aidlc-docs/inception/user-stories/stories.md
  - aidlc-docs/inception/application-design/components.md, component-methods.md
  - aidlc-docs/inception/application-design/unit-of-work-story-map.md, unit-of-work.md
  - aidlc-docs/inception/plans/execution-plan.md
  - 보류 · 해소 근거: aidlc-docs/audit.md, inception/requirements/*questions*.md, construction/plans/core-functional-design-review-questions.md, construction/core/nfr-requirements/tech-stack-decisions.md (NFR-11 해소 근거 — 찾은 경로)

## 1. 요약

| 항목 | 값 |
| --- | --- |
| 판정 | 통과 |
| 정방향 대상 수 | 126 (FR 38 · NFR 13 · AC 75) |
| OK | 126 |
| GAP | 0 |
| Deferred | 0 (1회차 NFR-11 Deferred → 해소) |
| N/A | 0 |
| ORPHAN (역방향) | 0 |
| 커버리지 | ① 요구 → 스토리 38/38, AC → Unit 75/75, NFR → 컴포넌트 13/13 |

- 대조 방법: FR → 스토리 (stories.md "FR ↔ 스토리 추적표"), 스토리 → 컴포넌트 (components.md), 스토리 → Unit (unit-of-work-story-map.md) 를 스크립트로 읽어 표 생성. AC 번호가 스토리마다 1 부터 빠짐없이 이어지는지도 확인 (이상 없음). NFR 은 문서 직접 대조
- 1회차 대비 변화: FR 37 → 38 (FR-5.10), AC 74 → 75 (US-15-AC10), NFR-11 Deferred → OK
- 2회차 대비 변화 (보완): requirements.md NFR-11 확정 표기 · "미결 결정 (OD-1 ~ OD-3)" 절 추가, component-methods.md · components.md · application-design.md 에 C8 메서드 4개 반영. 정방향 · 역방향 결과는 변화 없음

## 2. 정방향 추적 (요구 → 하위 산출물)

### ① Inception (4고리)

#### FR (38)

| ID | 내용 요약 | User Story | 컴포넌트 | Unit | 상태 | 대상 · 사유 |
| --- | --- | --- | --- | --- | --- | --- |
| FR-1.1 | 사용자가 수집을 시작하면 프로그램이 브라우저를 열어 삼성증권 PC 웹 로… | US-01 | C5, C6, C11, C13, C14, C17 | `U2 collection` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-1.2 | 로그인 (공동인증서 · 간편인증 등) 은 사용자가 직접 한다. 프로그램은… | US-01 | C5, C6, C11, C13, C14, C17 | `U2 collection` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-1.3 | 로그인이 끝나면 프로그램이 퇴직연금 (DC) 잔고 · 보유 종목 화면으로… | US-01 | C5, C6, C11, C13, C14, C17 | `U2 collection` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-1.4 | 읽은 값을 잔고 스냅샷으로 수집 시각과 함께 저장한다 | US-01 | C5, C6, C11, C13, C14, C17 | `U2 collection` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-1.5 | 화면 구조가 바뀌어 값을 읽지 못하면 수집을 중단하고, 어느 항목을 읽지… | US-02, US-03 | C5, C6, C13, C14 | `U2 collection` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-1.6 | 수집은 조회 전용이다. 주문 · 이체 등 계좌를 바꾸는 화면에는 들어가지… | US-01 | C5, C6, C11, C13, C14, C17 | `U2 collection` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-2.1 | 화면에서 보유 종목 (종목명, 종목코드, 종류 (ETF · 주식 · 채권… | US-04 | C3, C7, C13, C17 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-2.2 | 정해진 형식의 CSV 파일을 업로드해 잔고 스냅샷을 만들 수 있다. 형식… | US-05 | C3, C7, C13, C17 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-2.3 | 입력 · 업로드 값에 빈칸, 음수 수량, 숫자가 아닌 값이 있으면 해당 … | US-04, US-05 | C3, C7, C13, C17 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-3.1 | 가장 최근 잔고 스냅샷의 종목별 보유 수량 · 평균 매입가 · 현재가 ·… | US-06 | C2, C8, C13, C17, C19 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-3.2 | 자산군별 (기본: 국내주식 ETF, 해외주식 ETF, 채권 ETF, 원자… | US-07, US-08 | C2, C8, C13, C17 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-3.3 | 종목마다 위험 · 안전 구분을 가진다. 기본값은 자산군의 기본값을 따른다… | US-07 | C8, C13, C17 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-3.4 | 총 적립금 (평가금액 합계 + 현금) 대비 위험자산 비중을 보여 주고, … | US-08 | C2, C8, C13 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-3.5 | 표시 기준 시각 (스냅샷 수집 · 입력 시각) 을 함께 보여 준다 | US-06 | C2, C8, C13, C17, C19 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-3.6 | 금액은 원 (KRW), 비중 · 수익률은 % (소수점 둘째 자리) 로, … | US-06 | C2, C8, C13, C17, C19 | `U1 core` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.1 | 포트폴리오 수립은 사용자가 요청할 때만 1회 실행한다 (자동 · 주기 실… | US-10 | C3, C5, C9, C13, C15 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.2 | 사용자는 추천 조건을 입력한다: **목표 위험자산 비중 (0 ~ 70%)… | US-10 | C3, C5, C9, C13, C15 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.3 | 프로그램은 추천 조건과 DC 규칙 (위험자산 70% 이하, 레버리지 · … | US-10 | C3, C5, C9, C13, C15 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.4 | LLM 은 추천 시점에 **웹 검색**으로 최근 시장 상황 · ETF 정… | US-10 | C3, C5, C9, C13, C15 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.5 | LLM 에는 **보유 종목 · 수량 · 금액 · 계좌번호 · 이름을 보내… | US-10 | C3, C5, C9, C13, C15 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.6 | 추천 결과는 구조화된 형식으로 받는다: 종목별 [종목명, 종목코드, 목표… | US-11 | C2, C9, C13 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.7 | 추천 종목마다 매수 가능 여부를 검증한다: ① KRX 상장 ETF · 국… | US-12 | C3, C9, C11, C15, C16 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.8 | 추천 결과를 검사한다: 비중 합계 = 100% (현금 포함), 위험자산 … | US-12 | C3, C9, C11, C15, C16 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.9 | 추천안을 화면에 보여 준다: 종목별 목표 비중 · 이유, 전략 요약, 출… | US-11 | C2, C9, C13 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.10 | 사용자는 추천안의 종목별 비중을 고치거나, 종목을 빼거나, 매수 가능 종… | US-13 | C3, C10, C11, C13, C17 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.11 | 확정 전에 검사한다: 비중 합계 = 100% (현금 비중 포함), 위험자… | US-13 | C3, C10, C11, C13, C17 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.12 | 확정한 목표 포트폴리오를 (추천 이유 · 전략 요약 · 출처 · 확정 시… | US-13 | C3, C10, C11, C13, C17 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-4.13 | LLM 을 쓸 수 없으면 (인터넷 끊김, API 오류, API 키 없음)… | US-09, US-14 | C5, C9, C10, C13, C18, C19 | `U3 recommendation` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.1 | 가장 최근 잔고 스냅샷과 확정한 목표 포트폴리오로, 종목별 목표 금액 (… | US-15 | C4, C12, C13, C17 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.2 | 가격은 잔고 스냅샷의 현재가 (기준가) 를 쓴다. 별도 시세 조회는 하지… | US-15 | C4, C12, C13, C17 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.3 | ETF · 국채 수량은 거래 단위 기준 정수로 계산한다 (매수는 내림, … | US-15 | C4, C12, C13, C17 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.4 | 매수 총액은 현재 현금 + 계획한 매도 대금을 넘지 않는다 | US-16 | C4, C12 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.5 | 계획 실행 후 예상 위험자산 비중이 70% 를 넘으면 그 계획을 내보이지… | US-16 | C4, C12 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.6 | 실행 순서를 안내한다: ① 매도 → ② 매도 대금 결제 (T+2 영업일)… | US-17 | C4, C12, C13 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.7 | 매매 수수료 · 세금 · 보수는 계산에 넣지 않으며, 계획 화면에 "수수… | US-17 | C4, C12, C13 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.8 | 계획 결과: 종목별 [구분 (매도 · 매수 · 유지), 수량, 예상 금액… | US-15 | C4, C12, C13, C17 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.9 | 프로그램은 주문을 넣지 않는다. 사용자가 계획을 보고 삼성증권에서 직접 … | US-15 | C4, C12, C13, C17 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |
| FR-5.10 | 정기예금 (종류 = 예금) 은 매매 계획에서 "매매 불가 · 유지" 로 … | US-15 | C4, C12, C13, C17 | `U4 rebalance` | OK | stories.md FR↔스토리 추적표, components.md 스토리↔컴포넌트, story map |

#### AC (75, 스토리별 묶음 — AC 는 소속 스토리의 Unit 으로 추적)

| 스토리 | 제목 | AC | 컴포넌트 | Unit | 상태 | 대상 · 사유 |
| --- | --- | --- | --- | --- | --- | --- |
| US-01 | 로그인 후 잔고 자동 수집 | US-01-AC1 ~ AC6 (6개) | C13, C5, C6, C14, C11, C17 | `U2 collection` | OK | story map 주 Unit |
| US-02 | 수집 실패 알림 · 대체 안내 | US-02-AC1 ~ AC4 (4개) | C13, C5, C6, C14 | `U2 collection` | OK | story map 주 Unit |
| US-03 | 수집 화면 변경 대응 | US-03-AC1 ~ AC3 (3개) | C14, C6 | `U2 collection` | OK | story map 주 Unit |
| US-04 | 잔고 직접 입력 · 수정 | US-04-AC1 ~ AC3 (3개) | C13, C7, C3, C17 | `U1 core` | OK | story map 주 Unit |
| US-05 | CSV 업로드 | US-05-AC1 ~ AC3 (3개) | C13, C7, C3, C17 | `U1 core` | OK | story map 주 Unit |
| US-06 | 종목별 현황 보기 | US-06-AC1 ~ AC5 (5개) | C13, C8, C2, C17, C19 | `U1 core` | OK | story map 주 Unit |
| US-07 | 자산군 · 위험/안전 구분 지정 | US-07-AC1 ~ AC3 (3개) | C13, C8, C17 | `U1 core` | OK | story map 주 Unit |
| US-08 | 자산군 비중 · 위험자산 한도 보기 | US-08-AC1 ~ AC4 (4개) | C13, C8, C2 | `U1 core` | OK | story map 주 Unit |
| US-09 | Claude API 키 설정 | US-09-AC1 ~ AC3 (3개) | C18, C19, C9, C13 | `U3 recommendation` | OK | story map 주 Unit |
| US-10 | 추천 조건 입력 · 추천 요청 | US-10-AC1 ~ AC6 (6개) | C13, C5, C9, C3, C15 | `U3 recommendation` | OK | story map 주 Unit |
| US-11 | 추천안 보기 | US-11-AC1 ~ AC3 (3개) | C13, C9, C2 | `U3 recommendation` | OK | story map 주 Unit |
| US-12 | 매수 가능 종목 검증 · 규칙 위반 재요청 | US-12-AC1 ~ AC6 (6개) | C9, C3, C11, C15, C16 | `U3 recommendation` | OK | story map 주 Unit |
| US-13 | 추천안 수정 · 확정 | US-13-AC1 ~ AC6 (6개) | C13, C10, C3, C11, C17 | `U3 recommendation` | OK | story map 주 Unit |
| US-14 | LLM 을 쓸 수 없을 때 | US-14-AC1 ~ AC3 (3개) | C13, C9, C10, C5 | `U3 recommendation` | OK | story map 주 Unit |
| US-15 | 매도 · 매수 수량 계산 | US-15-AC1 ~ AC10 (10개) | C13, C12, C4, C17 | `U4 rebalance` | OK | story map 주 Unit |
| US-16 | 현금 범위 · 위험자산 한도 제약 | US-16-AC1 ~ AC3 (3개) | C12, C4 | `U4 rebalance` | OK | story map 주 Unit |
| US-17 | 실행 순서 · 참고용 안내 | US-17-AC1 ~ AC4 (4개) | C13, C12, C4 | `U4 rebalance` | OK | story map 주 Unit |

#### NFR (13)

| ID | 내용 요약 | User Story · AC | 책임 컴포넌트 | Unit | 상태 | 대상 · 사유 |
| --- | --- | --- | --- | --- | --- | --- |
| NFR-1 | 로컬 웹 앱, 외부 연결 3곳만 | US-06-AC1 | C19 AppBootstrap, C13 WebUI | `U1 core` | OK | stories.md NFR 연결표, unit-of-work.md U1 책임 |
| NFR-2 | 사용자 1명, `127.0.0.1` 바인딩 | US-06-AC1 | C19, C13 | `U1 core` | OK | 같음 |
| NFR-3 | 로그인 정보 미저장, LLM 에 보유 정보 미전송 | US-01-AC2, US-10-AC3 | C14 Samsung 수집기, C15 Claude | `U2 collection`, `U3 recommendation` | OK | story map "Unit 별 FR · NFR" |
| NFR-4 | 수집 60초 이내 | US-01-AC5 | C6, C14 | `U2 collection` | OK | 같음 |
| NFR-5 | 계획 계산 · 확정 검사 1초 | US-15-AC7 | C4, C12 (확정 검사 C3 · C10) | `U4 rebalance` (+ `U3`) | OK | 같음 |
| NFR-5a | LLM 추천 180초 제한 | US-10-AC1, US-14-AC2 | C9, C5 | `U3 recommendation` | OK | 같음 |
| NFR-6 | 수집 실패 시 부분 저장 금지 | US-02-AC2 | C6 | `U2 collection` | OK | 같음 |
| NFR-7 | 화면 선택자 한 곳 | US-03-AC1 ~ AC2 | C14 (SelectorConfig) | `U2 collection` | OK | 같음 |
| NFR-8 | 결정적 계산, 참고용 표시 | US-11-AC3, US-15-AC6 | C4, C2, C9 | `U4`, `U1`, `U3` | OK | 같음 |
| NFR-9 | 계산 로직 분리 · 브라우저 · 인터넷 없이 테스트 | US-15-AC6 | 포트 P1 ~ P5 + 도메인 C2 ~ C4 | `U1 core` (포트 정의), 전 unit | OK | application-design.md 아키텍처 결정 (Q1 A) |
| NFR-10 | 한국어 · KRW · % 형식 | US-06-AC5 | C13 | `U1 core` | OK | 같음 |
| NFR-11 | 기술 스택 (확정) | - | C13 · C14 · C15 · C17 (스택 전제), C19 | 공통 (U1 core 에서 확정) | OK | requirements.md NFR-11 "확정" 표기 → tech-stack-decisions.md (Python 3.13 + uv, FastAPI · Jinja2 · htmx, sqlite3 …) |
| NFR-12 | API 키 비노출 | US-09-AC1 ~ AC3 | C18 EnvSettings, C15 | `U1 core`, `U3 recommendation` | OK | 같음 |

## 3. 역방향 추적 (근거 없는 항목)

| 항목 | 위치 | 상태 | 사유 |
| --- | --- | --- | --- |
| C1 ~ C19 (컴포넌트 19개) | components.md | OK | 모두 "스토리 ↔ 컴포넌트" 표에서 1개 이상 스토리에 쓰임 (C1 은 전체 공통 모델) |
| P1 ~ P5 (포트 5개) | components.md, component-methods.md | OK | NFR-9 + 각 어댑터 스토리 (P1 US-01 · FR-4.7, P2 US-10, P3 US-12, P4 US-04 등, P5 US-09) |
| C8 `list_classifications` · `reset_classification` · `add_asset_class` · `delete_asset_class` | component-methods.md (보완으로 추가) | OK | US-07 (분류 화면 Q10 B), FR-3.2 (자산군 추가) |
| C5 `cancel`, 작업 동시성 규칙 | component-methods.md, services.md | OK | US-02-AC4, US-01 · US-10 |
| C11 `start_refresh` · `refresh_listed` | component-methods.md | OK | FR-4.7, US-12-AC6, Application Design Q5 B |
| "앱 재시작 시 RUNNING 작업 정리" 규칙 | services.md | N/A | 기술적 보조 규칙 (작업 상태 일관성) |
| story map 17행 | unit-of-work-story-map.md | OK | 모두 stories.md 스토리 |

- ORPHAN 0건

## 4. 일관성 경고

- **해소 (2건)**
  - 2회차 경고 1 (NFR-11 문구) → requirements.md NFR-11 을 "기술 스택 (확정)" 으로 바꾸고 tech-stack-decisions.md 연결
  - 2회차 경고 5 (C8 메서드 미반영) → component-methods.md · components.md · application-design.md 반영
- **보류 기록 (OD-1 ~ OD-4, 그중 OD-3 은 결정됨)** — 모순은 남아 있으나 requirements.md "미결 결정" 절에 결정 stage 와 함께 기록됨
  - OD-1 FR-5.2 ↔ US-15-AC1 (보유하지 않은 목표 종목 가격 출처) → Functional Design (recommendation · rebalance)
  - OD-2 US-16-AC2 ↔ FR-5.5 (계획 후 70% 초과 처리) → Functional Design (rebalance)
  - OD-3 자동 수집 국채 평가금액 기준 (R10) → **2026-11-26 결정됨** (R10 B: 계좌잔고 퇴직연금 탭 = 시장가격 기준). FD (core) 는 다른 세션에서 반영 완료 (audit 2026-11-26T14:40:47Z), requirements.md OD-3 · 확인 행 갱신. 세부 화면 매핑만 U2
  - OD-4 (신규 기록) US-15-AC1 의 "국채 B 40 × 100,000" 표기가 채권 가격 기준과 불일치 → Functional Design (rebalance)

## 5. 보완 제안

| 대상 | 문제 | 보완할 산출물 | 담당 stage |
| --- | --- | --- | --- |
| OD-1 | 미보유 목표 종목 가격 출처 | requirements.md FR-5.2, U3 · U4 functional-design | Functional Design (recommendation, rebalance) |
| OD-2 | 계획 후 70% 초과 처리 | U4 functional-design (필요 시 FR-5.5 · US-16 수정) | Functional Design (rebalance) |
| OD-3 | (결정됨, R10 B) 화면 · 열 매핑 세부만 남음 | U2 functional-design | Functional Design (collection) |
| OD-4 | US-15-AC1 국채 예시 표기 | stories.md US-15-AC1 · AC2 · US-17-AC1, U4 functional-design | Functional Design (rebalance) |

- GAP · ORPHAN 0건. 남은 3건은 지금 결정할 근거가 없고 담당 stage 가 기록되어 있어 Construction 진행에 지장 없음

## 6. 한계

- AI 가 문서를 대조한 결과이며 기계 검증 (2.x `traceability.json` + 검사 엔진) 이 아님
- AC 는 소속 스토리 단위로 Unit 을 추적 (모든 스토리가 주 Unit 1개)
- NFR-11 의 해소 근거는 ① 입력 범위 밖 (Construction 문서) 에서 찾음 — 입력 파일 목록에 기재

## 7. 사람 확인

- [ ] 점검 결과 검토 완료 (승인자: [ ], 시각: [ ])
