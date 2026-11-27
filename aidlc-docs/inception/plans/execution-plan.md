# 실행 계획 (Execution Plan)

- 입력: [requirements.md](../requirements/requirements.md), 질문 파일 3개 (verification · followup · change), [stories.md](../user-stories/stories.md), [personas.md](../user-stories/personas.md)
- 프로젝트 유형: Greenfield (Reverse Engineering 산출물 없음)

## 상세 분석 요약

### 변경 영향 평가
- **사용자에게 보이는 변경**: Yes — 로컬 웹 화면 전체가 신규 (잔고 수집 · 입력, 현황 조회, LLM 추천 · 확정, 매매 계획). 스토리 17개 모두 사용자 상호작용
- **구조 변경**: Yes — 신규 시스템. 컴포넌트: 웹 화면 · 로컬 서버, 삼성증권 수집기 (브라우저 자동화), 잔고 · 포트폴리오 저장소, LLM 추천 클라이언트 (웹 검색), 종목 검증 (KRX · 매수 가능 목록), 매매 계획 계산기
- **데이터 모델 변경**: Yes — 신규: 잔고 스냅샷 · 보유 종목, 종목 분류 (자산군 · 위험/안전), 목표 포트폴리오 (이유 · 요약 · 출처), 매수 가능 종목 목록
- **API 변경**: Yes — 신규 로컬 HTTP 엔드포인트 (화면 ↔ 서버), 외부 연동 3곳: 삼성증권 웹 (화면 읽기), Claude API (웹 검색 도구 · 구조화 출력), 종목 목록 출처
- **NFR 영향**: Yes — 성능 (수집 60초, 계산 1초, LLM 180초), 데이터 보호 (로그인 정보 미저장, LLM 에 보유 정보 미전송, API 키 비노출), 유지보수성 (화면 선택자 한 곳), 테스트 용이성 (계산 로직 분리)

### 위험 평가
- **위험 수준**: Medium — 여러 컴포넌트와 외부 연동 3곳. 미지수: 삼성증권 화면 구조, 매수 가능 종목 목록 출처, LLM 응답 품질 · 형식 준수. 사용자 1명 · 로컬 실행 · 주문 없음 (조회 · 계획만) 이라 실패 영향은 제한적
- **롤백 복잡도**: Easy — 로컬 앱, 배포 없음. 데이터는 로컬 파일
- **테스트 복잡도**: Moderate — 계산 · 검증 로직은 단위 테스트로 결정적 검증 가능. 수집 (실제 로그인 필요) · LLM (비결정적 응답) 은 가짜 응답 · 저장한 화면 견본으로 테스트하고 실제 연동은 수동 확인

## 워크플로우 시각화

```mermaid
flowchart TD
    Start(["사용자 요청"])

    subgraph INCEPTION["🔵 INCEPTION PHASE"]
        WD["Workspace Detection<br/><b>COMPLETED</b>"]
        RE["Reverse Engineering<br/><b>SKIP</b>"]
        RA["Requirements Analysis<br/><b>COMPLETED</b>"]
        US["User Stories<br/><b>COMPLETED</b>"]
        WP["Workflow Planning<br/><b>COMPLETED</b>"]
        AD["Application Design<br/><b>EXECUTE</b>"]
        UG["Units Generation<br/>(Planning + Generation)<br/><b>EXECUTE</b>"]
    end

    subgraph CONSTRUCTION["🟢 CONSTRUCTION PHASE"]
        FD["Functional Design<br/><b>EXECUTE</b>"]
        NFRA["NFR Requirements<br/><b>EXECUTE</b>"]
        NFRD["NFR Design<br/><b>EXECUTE</b>"]
        ID["Infrastructure Design<br/><b>SKIP</b>"]
        CG["Code Generation<br/>(Planning + Generation)<br/><b>EXECUTE</b>"]
        BT["Build and Test<br/><b>EXECUTE</b>"]
    end

    subgraph OPERATIONS["🟡 OPERATIONS PHASE"]
        DPL["Deployment Pipeline<br/><b>SKIP</b>"]
        ENV["Environment Provisioning<br/><b>SKIP</b>"]
        DEX["Deployment Execution<br/><b>SKIP</b>"]
        OBS["Observability Setup<br/><b>SKIP</b>"]
        INC["Incident Response<br/><b>SKIP</b>"]
        PERF["Performance Validation<br/><b>SKIP</b>"]
        FBO["Feedback & Optimization<br/><b>SKIP</b>"]
    end

    Start --> WD
    WD -.-> RE
    WD --> RA
    RA --> US
    US --> WP
    WP --> AD
    AD --> UG
    UG --> FD
    FD --> NFRA
    NFRA --> NFRD
    NFRD -.-> ID
    NFRD --> CG
    CG --> BT
    BT -.-> DPL
    BT --> End(["완료"])

    style WD fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style RA fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style US fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style WP fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style CG fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style BT fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style AD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style UG fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style FD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRA fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style RE fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style ID fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style DPL fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style ENV fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style DEX fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style OBS fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style INC fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style PERF fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style FBO fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style INCEPTION fill:#BBDEFB
    style CONSTRUCTION fill:#C8E6C9
    style OPERATIONS fill:#FFF59D
    style Start fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style End fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000

    linkStyle default stroke:#333,stroke-width:2px
```

- 점선 화살표 (`-.->`) = SKIP stage 로 가는 경로 (실행하지 않음)
- Functional Design ~ Code Generation 은 Units Generation 에서 정한 unit 마다 반복, Build and Test 는 모든 unit 이후 1회

## 실행할 Phase

### 🔵 INCEPTION PHASE
- [x] Workspace Detection (COMPLETED)
- [x] Reverse Engineering (SKIPPED) — Greenfield
- [x] Requirements Analysis (COMPLETED)
- [x] User Stories (COMPLETED)
- [x] Execution Plan (IN PROGRESS)
- [ ] Application Design - EXECUTE
  - **근거 (Rationale)**: 신규 시스템이라 컴포넌트 (화면 · 서버, 수집기, 저장소, LLM 추천, 종목 검증, 계획 계산기) 의 책임 · 메서드 · 의존성을 정해야 함. 특히 LLM 호출 · 수집기를 계산 로직과 분리 (NFR-9) 하는 경계 설계 필요
- [ ] Units Generation - EXECUTE
  - **근거 (Rationale)**: 외부 연동 3곳과 계산 로직이 성격이 달라 unit 으로 나누면 unit 별 설계 · 코드 · 테스트를 독립적으로 진행할 수 있음 (예: 핵심 도메인 · 계산 → 수집 · 입력 → LLM 추천 → 화면). 스토리 17개를 unit 에 배정해 추적성 확보

### 🟢 CONSTRUCTION PHASE
- [ ] Functional Design - EXECUTE
  - **근거 (Rationale)**: 복잡한 비즈니스 규칙과 데이터 모델 — 매매 계획 계산 (정수 수량, 현금 범위, 70% 한도, T+2 순서), 추천 검증 · 재요청, 확정 검사, 스냅샷 · 포트폴리오 스키마. 스토리에서 넘긴 확인 사항 3개 (계획 후 70% 초과 처리, 매수 가능 목록 출처, 로그인 대기 시간) 를 여기서 확정
- [ ] NFR Requirements - EXECUTE
  - **근거 (Rationale)**: 기술 스택 확정 필요 (NFR-11 은 제안 상태, Claude 모델 선택 포함). 성능 (60초 · 1초 · 180초), 데이터 보호 (NFR-3 · NFR-12) 기준을 unit 별로 정리
- [ ] NFR Design - EXECUTE
  - **근거 (Rationale)**: NFR 을 반영할 패턴 필요 — LLM 시간 제한 · 재요청 · 대체 (NFR-5a, FR-4.13), API 키 · 로그 마스킹 (NFR-12), 화면 선택자 한 곳 모음 (NFR-7), 외부 연동 가짜 응답으로 테스트 (NFR-9). 깊이는 minimal
- [ ] Infrastructure Design - SKIP
  - **근거 (Rationale)**: 사용자 PC 로컬 실행만 (Q8 A, NFR-1). 클라우드 · 서버 · 네트워크 리소스 없음. 실행 환경 준비 (Python · 브라우저 설치, API 키 설정) 는 Code Generation 의 실행 안내와 Build and Test 에서 다룸
- [ ] Code Generation - EXECUTE (ALWAYS)
  - **근거 (Rationale)**: 구현 계획과 코드 생성 필요
- [ ] Build and Test - EXECUTE (ALWAYS)
  - **근거 (Rationale)**: 빌드, 테스트, 검증 필요 (스토리 AC 75개의 예시 숫자를 테스트 기대값으로 사용, 성능 기준 60초 · 1초 확인 포함)

### 🟡 OPERATIONS PHASE
- [ ] Deployment Pipeline - SKIP
  - **근거 (Rationale)**: 배포 대상 미확인 — 본인 PC 로컬 실행만 (Q8 A), 배포 파이프라인 불필요
- [ ] Environment Provisioning - SKIP
  - **근거 (Rationale)**: 배포 대상 미확인 — 새로 만들 서버 · 클라우드 환경 없음. 로컬 설치 절차는 Build and Test 산출물에 포함
- [ ] Deployment Execution - SKIP
  - **근거 (Rationale)**: 배포 대상 미확인 — 로컬 실행만
- [ ] Observability Setup - SKIP
  - **근거 (Rationale)**: 운영 서비스가 아님 (사용자 1명, 로컬). 수집 실패 로그 (US-03-AC3) 는 애플리케이션 기능으로 Construction 에서 구현
- [ ] Incident Response - SKIP
  - **근거 (Rationale)**: 운영 서비스 없음. 수집 실패 대응은 US-02 · US-03, LLM 불가 대응은 US-14 로 앱 안에서 처리
- [ ] Performance Validation - SKIP
  - **근거 (Rationale)**: 성능 NFR (수집 60초, 계산 1초) 은 Build and Test 의 성능 테스트로 충분 (동일 PC 환경)
- [ ] Feedback & Optimization - SKIP
  - **근거 (Rationale)**: 운영 데이터 · 장애 기록이 아직 없음

## 예상 일정
- **전체 Stage 수**: 20 (실행 11 = 완료 4 + 남은 실행 7, SKIP 9)
- **예상 소요 기간**: INCEPTION 남은 2 stage 1 세션, CONSTRUCTION unit 수 (Units Generation 에서 결정, 3 ~ 4개 예상) × 4 stage + Build and Test — 대화형 진행 기준 수 세션

## 성공 기준
- **주 목표**: 삼성증권 DC 계좌 잔고를 수집 · 조회하고, LLM 추천으로 목표 포트폴리오를 확정한 뒤, 규칙 (70% 한도 · 현금 범위 · 정수 수량 · T+2) 을 지킨 매도 · 매수 계획을 받는 개인용 로컬 웹 앱 MVP
- **핵심 결과물**: 로컬 웹 앱 소스 (작업 공간 루트), 단위 · 통합 테스트, 실행 · 설정 안내 (API 키, 브라우저 설치), AI-DLC 설계 문서 (aidlc-docs/)
- **품질 게이트**:
  - Must 스토리 15개의 AC 를 테스트 또는 수동 확인 절차로 검증
  - 계산 · 검증 로직 단위 테스트가 브라우저 · 인터넷 없이 통과 (NFR-9)
  - Claude API 요청에 보유 정보 없음, API 키 비노출 확인 (NFR-3 · NFR-12)
  - 추적 점검: INCEPTION 끝 `/traceability-check inception`, Build and Test 후 `/traceability-check construction` (선택, 사용자가 직접 실행)
