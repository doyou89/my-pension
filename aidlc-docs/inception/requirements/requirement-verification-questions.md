# 요구사항 확인 질문 (Requirements Clarification Questions)

아직 무엇을 만들지에 대한 설명이 없어 `pension_manager` 라는 프로젝트 이름만 보고 질문을 만들었습니다.
각 질문의 `[Answer]:` 뒤에 선택지 문자를 적어 주세요. 보충 설명은 문자 뒤에 자유롭게 덧붙여도 됩니다 (예: `A, 국민연금 + 퇴직연금 위주`).
모두 적었으면 채팅에 "답변 완료" 라고 알려 주세요.

---

## Question 0 (가장 중요)
만들고 싶은 것을 자유롭게 설명해 주세요. 누가, 어떤 문제를 해결하려고 쓰는지, 꼭 있어야 하는 기능 몇 가지를 적어 주시면 됩니다.

[Answer]: 삼성증권 DC 계좌에서 퇴직연금을 관리하고 싶다. 현재 종목 현황을 조회하고, 포트폴리오를 계획해서 매도/매수 계획을 수립한다.

## Question 1
`pension_manager` 의 주 사용자는 누구입니까?

A) 개인 — 본인 (또는 가족) 의 연금을 직접 관리하는 사람

B) 재무 상담사 · FP — 여러 고객의 연금을 관리 · 상담

C) 기업 인사 · 총무 담당 — 임직원 퇴직연금 (DB · DC) 운영 관리

D) 연금 운용 기관 담당자 — 가입자 · 상품 · 적립금을 관리하는 사업자 측 시스템

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2
관리 대상 연금의 종류는 무엇입니까? (여러 개 선택 가능, 예: `A, B, C`)

A) 국민연금 (공적연금)

B) 퇴직연금 (DB · DC · IRP)

C) 개인연금 (연금저축펀드 · 연금저축보험 등)

D) 공무원 · 사학 · 군인연금 등 특수직역연금

E) 해외 연금 (401(k) 등)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 3
가장 중요한 핵심 기능은 무엇입니까? (우선순위 순으로 여러 개, 예: `B, A, D`)

A) 연금 계좌 · 상품 현황 통합 조회 (적립금, 납입 내역)

B) 예상 수령액 · 은퇴 시뮬레이션 (수령 시기, 인플레이션, 수익률 가정)

C) 포트폴리오 · 자산 배분 관리 및 리밸런싱 알림

D) 세액공제 · 연말정산 · 연금소득세 계산

E) 납입 일정 · 만기 · 수령 개시 알림

F) 고객 · 가입자 관리 및 상담 기록 (B2B 용)

X) Other (please describe after [Answer]: tag below)

[Answer]: A, C

## Question 4
데이터는 어떻게 들어옵니까?

A) 사용자가 직접 입력 (수동 입력 · 엑셀 업로드)

B) 외부 연동으로 자동 수집 (마이데이터, 금융사 API, 통합연금포털 등)

C) 처음에는 수동 입력, 나중에 외부 연동 추가

X) Other (please describe after [Answer]: tag below)

[Answer]: 웹에서 자동 수집. 로그인은 수동.

## Question 5
어떤 형태의 애플리케이션입니까?

A) 웹 애플리케이션

B) 모바일 앱

C) 데스크톱 앱

D) CLI · 스크립트 도구 (개인용)

E) 백엔드 API 만 (화면은 별도)

X) Other (please describe after [Answer]: tag below)

[Answer]: 요구사양을 보고 다시 제안해줘

## Question 6
선호하는 기술 스택이 있습니까?

A) Python (FastAPI · Django 등)

B) TypeScript / JavaScript (Node.js, React · Next.js 등)

C) Java / Kotlin (Spring)

D) 특별한 선호 없음 — 요구사항에 맞게 제안해 주세요

X) Other (please describe after [Answer]: tag below)

[Answer]: D

## Question 7
사용 규모는 어느 정도입니까?

A) 1명 (개인용) 또는 가족 몇 명

B) 수십 ~ 수백 명 (소규모 팀 · 고객)

C) 수천 명 이상 (서비스 출시 수준)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8
어디에서 실행하거나 배포합니까?

A) 내 PC 에서만 로컬 실행

B) 클라우드 (AWS · GCP · Azure 등)

C) 사내 서버 (온프레미스)

D) 아직 정하지 않음 — 제안해 주세요

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9
로그인 · 인증이 필요합니까?

A) 필요 없음 (로컬 개인용)

B) 아이디 · 비밀번호

C) 소셜 로그인 (Google · 카카오 · 네이버 등)

D) 사내 SSO

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10
개인정보 · 금융정보 보호 요구 수준은 어느 정도입니까?

A) 개인 로컬 데이터 — 기본 수준 (파일 암호화 정도)

B) 실명 · 계좌 · 주민번호 등 민감정보 저장 — 암호화 · 접근 통제 · 감사 로그 필요

C) 금융 규제 준수 필요 (개인정보보호법, 전자금융감독규정 등)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 11
예상 수령액 · 세금 계산의 정확도 기준은 어느 정도입니까?

A) 참고용 추정치면 충분 (단순화한 공식 사용 가능)

B) 공식 산식 (국민연금 산정식, 현행 세법 등) 을 최대한 따라야 함

C) 공식 기관 · 금융사 조회 결과와 일치해야 함 (외부 데이터 기준)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 12
이번 프로젝트의 목표 수준은 무엇입니까?

A) 학습 · 실습용 프로토타입 (AI-DLC 과정 실습)

B) 개인이 실제로 계속 쓸 도구 (MVP)

C) 실제 사용자에게 출시할 서비스

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 13
화면 언어와 통화 · 기준 국가는 무엇입니까?

A) 한국어, 원화 (KRW), 한국 연금 제도 기준

B) 한국어 + 영어, 한국 제도 기준

C) 다국어 · 다국가 제도 지원

X) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question: 보안 확장 (Security Extensions)
이 프로젝트에 보안 확장 규칙을 강제할까요?

A) 예 — 모든 SECURITY 규칙을 차단성 제약으로 강제 (운영 수준 애플리케이션에 권장)

B) 아니요 — 모든 SECURITY 규칙 건너뜀 (PoC, 프로토타입, 실험 프로젝트에 적합)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question: 복원력 확장 (Resiliency Extensions)
이 프로젝트에 복원력 기준 (resiliency baseline) 을 적용할까요?

**이 확장이 하는 일.** 활성화하면 복원력 있는 시스템을 만들기 위한 **방향 제시용 · 설계 단계 모범 사례** 묶음을 적용합니다. 이 모범 사례는 **AWS Well-Architected Framework (Reliability Pillar)** 와 복원력 검토 지침에서 가져온 것입니다. 요구사항 · 설계 · 코드를 장애 허용 (fault tolerance), 고가용성, 관측 가능성 (observability), 복구 가능성 쪽으로 이끌며, 비즈니스 목표, 변경 관리, 관측 가능성, 고가용성, 재해 복구, 지속적 개선에 걸친 15개 실천 영역을 다룹니다.

**이 확장이 하지 않는 일.** 활성화해도 워크로드가 운영 환경에 바로 투입 가능한 상태 (production-ready) 가 되지는 **않으며**, 어떤 가용성 · RTO · RPO 목표도 인증하거나 보장하지 않습니다. 좋은 복원력 결정을 초기에 잡아 주는 **출발점**일 뿐이며, 완성된 시스템에 대한 정식 **AWS Well-Architected Review** 를 대신하지 않습니다.

결과물은 이후 보완 · 검증해 나갈, 근거 있는 **복원력 태세 초안**으로 다루십시오. 완성된 결과나 운영 인증을 받은 결과가 아닙니다.

A) 예 — 복원력 기준을 방향 제시용 모범 사례 및 설계 단계 지침으로 적용 (비즈니스 핵심 워크로드에 권장. 운영 개시 전에 검증 · 강화할 수 있는, 근거 있는 출발점)

B) 아니오 — 복원력 기준 생략 (신뢰성보다 빠른 반복이 중요한 PoC, 프로토타입, 실험 프로젝트에 적합)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question: 속성 기반 테스트 확장 (Property-Based Testing Extension)
이 프로젝트에 속성 기반 테스트 (PBT) 규칙을 강제할까요?

A) 예 — 모든 PBT 규칙을 차단성 제약으로 강제 (비즈니스 로직, 데이터 변환, 직렬화, 상태를 가진 구성요소가 있는 프로젝트에 권장)

B) 부분 — 순수 함수와 직렬화 왕복 (round-trip) 에만 PBT 규칙 강제 (알고리즘 복잡도가 낮은 프로젝트에 적합)

C) 아니요 — 모든 PBT 규칙 건너뜀 (단순 CRUD 애플리케이션, UI 전용 프로젝트, 중요한 비즈니스 로직이 없는 얇은 통합 계층에 적합)

X) Other (please describe after [Answer]: tag below)

[Answer]: C
