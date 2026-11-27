# Application Design 계획 (Application Design Plan)

- 입력: [requirements.md](../requirements/requirements.md), [stories.md](../user-stories/stories.md), [execution-plan.md](execution-plan.md)
- 산출물: `aidlc-docs/inception/application-design/` 아래 components.md, component-methods.md, services.md, component-dependency.md, application-design.md
- 범위: 컴포넌트 · 책임 · 인터페이스 · 서비스 오케스트레이션 · 의존성. 상세 비즈니스 규칙 (계산식, 검증 세부, 스키마 필드) 은 Functional Design 에서

## 1. 맥락 분석 결과

| 기능 영역 | 스토리 | 성격 |
| --- | --- | --- |
| 잔고 수집 (삼성증권 웹) | US-01 ~ US-03 | 외부 연동 (브라우저 자동화), 장시간 작업 (≤ 60초 + 로그인 대기), 화면 선택자 격리 (NFR-7) |
| 수동 입력 · CSV | US-04, US-05 | 입력 검증, 스냅샷 생성 |
| 현황 조회 · 분류 | US-06 ~ US-08 | 계산 (평가금액 · 비중 · 위험자산), 종목 분류 저장 |
| LLM 추천 · 검증 · 확정 | US-09 ~ US-14 | 외부 연동 (Claude API + 웹 검색), 장시간 작업 (≤ 180초), 검증 · 재요청 루프, 보유 정보 미전송 (NFR-3), 대체 흐름 |
| 매매 계획 | US-15 ~ US-17 | 결정적 계산 (NFR-8 · NFR-9), 단위 테스트 핵심 |
| 공통 | 전체 | 로컬 웹 서버 (`127.0.0.1`), 로컬 저장소, 설정 (API 키) |

- 설계 복잡도: Medium — 순수 계산 로직과 외부 연동 3곳 (삼성증권, Claude, 종목 목록) 을 분리하는 경계가 핵심

## 2. 실행 체크리스트

- [x] 2.1 질문 답변 반영해 아키텍처 스타일 · 계층 확정
- [x] 2.2 컴포넌트 식별: 화면 · API, 서비스, 도메인 (계산 · 검증), 외부 연동 어댑터, 저장소, 설정
- [x] 2.3 components.md 작성 (컴포넌트 이름 · 목적 · 책임 · 인터페이스 · 관련 스토리)
- [x] 2.4 component-methods.md 작성 (메서드 시그니처 · 목적 · 입출력 타입, 비즈니스 규칙은 Functional Design 으로)
- [x] 2.5 services.md 작성 (서비스 정의 · 책임 · 오케스트레이션: 수집, 입력, 조회, 추천, 확정, 계획)
- [x] 2.6 component-dependency.md 작성 (의존성 매트릭스, 통신 패턴, 데이터 흐름 다이어그램)
- [x] 2.7 application-design.md 통합본 작성
- [x] 2.8 검증: 모든 스토리가 컴포넌트에 배정 (스토리 없는 컴포넌트는 근거), 순환 의존 없음, 메서드가 책임과 맞음

## 3. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1
전체 구조 (아키텍처 스타일) 를 어떻게 할까요?

A) **포트 · 어댑터 (Hexagonal) 방식 (권장)**: 가운데 도메인 (계산 · 검증, 외부 의존 없음) → 서비스 (흐름 조율) → 바깥 어댑터 (삼성증권 수집기, Claude 클라이언트, 종목 목록, 저장소, 웹 화면). 외부 연동은 인터페이스 (포트) 뒤에 두어 테스트 때 가짜로 바꿈 (NFR-9)

B) 단순 계층형: 화면 → 서비스 → 저장소. 외부 연동은 서비스 안에서 직접 호출 (파일 수는 적지만 테스트 때 가짜로 바꾸기 어려움)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2
화면 (UI) 은 어떤 방식으로 만들까요?

A) **서버 렌더링 HTML + 가벼운 동적 처리 (권장)**: 서버가 HTML 을 만들고, 진행 상태 갱신 · 표 다시 계산 같은 부분만 htmx 등으로 처리. 프런트엔드 빌드 도구 없음, Python 하나로 유지

B) 별도 프런트엔드 (React 등 SPA) + 서버는 JSON API 만. 화면 상호작용이 풍부하지만 Node.js 빌드 · 언어 2개 필요

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3
잔고 수집 (로그인 대기 + 최대 60초) 과 LLM 추천 (최대 180초) 처럼 오래 걸리는 작업은 화면에서 어떻게 처리할까요?

A) **백그라운드 작업 + 진행 상태 조회 (권장)**: 버튼을 누르면 작업을 시작하고 작업 ID 를 돌려줌. 화면은 1 ~ 2초마다 상태 ("로그인 대기", "읽는 중", "웹 검색 중", "검증 · 재요청 1회") 를 조회해 표시. 한 번에 같은 종류 작업은 1개만

B) 실시간 푸시 (Server-Sent Events): 서버가 진행 상태를 화면으로 바로 보냄. A 보다 반응이 빠르지만 구현이 조금 더 복잡

C) 요청 하나로 끝까지 기다림 (작업이 끝날 때 응답). 가장 단순하지만 진행 상태를 보여 줄 수 없고 브라우저 시간 제한에 걸릴 수 있음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4
"삼성증권 퇴직연금 매수 가능 종목" 목록 (FR-4.7) 을 다루는 컴포넌트를 어떻게 둘까요? (목록을 얻는 정확한 출처는 Functional Design 에서 확정)

A) **별도 "종목 목록 (Instrument Catalog)" 컴포넌트 (권장)**: KRX 상장 목록과 매수 가능 목록을 로컬에 저장해 두고, 추천 검증 (US-12) · 종목 검색 (US-13-AC5) 은 이 저장본만 사용. 목록 갱신은 별도 동작 ("목록 갱신" 버튼 또는 잔고 수집 때 함께) 으로 분리

B) 추천을 검증할 때마다 외부 (KRX · 삼성증권) 를 바로 조회. 항상 최신이지만 검증이 느려지고 로그인 · 인터넷이 필요

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5
Question 4 에서 A 를 고른 경우, 매수 가능 목록은 언제 갱신할까요?

A) 사용자가 "종목 목록 갱신" 버튼을 누를 때만 (마지막 갱신 시각 표시)

B) 잔고 수집 (US-01) 때 로그인한 브라우저로 함께 갱신 + A 의 버튼도 제공

C) 앱 시작 때 마지막 갱신이 정해진 기간 (예: 7일) 보다 오래됐으면 갱신 안내 + A 의 버튼

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 6
로컬 데이터 저장 방식은 어떻게 할까요?

A) **SQLite 파일 1개 + 데이터 종류별 저장소 (Repository) 인터페이스 (권장)**: 스냅샷 · 종목 분류 · 목표 포트폴리오 · 종목 목록 · 작업 상태를 테이블로. 이력 (이전 포트폴리오, 이전 스냅샷) 보관과 조회가 쉬움

B) JSON 파일 여러 개 (종류별 파일). 사람이 직접 열어 보기 쉽지만 이력 · 동시 쓰기 처리가 불편

X) Other (please describe after [Answer]: tag below)

[Answer]: A
