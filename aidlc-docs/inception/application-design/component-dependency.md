# 컴포넌트 의존성 (Component Dependency)

## 의존 규칙

- 의존 방향: Web → 서비스 → 도메인 · 포트 ← 어댑터. 조립 (C19) 만 모든 것을 앎
- 도메인 (C1 ~ C4) 은 다른 컴포넌트에 의존하지 않음 (C2 ~ C4 는 C1 만)
- 서비스는 어댑터 (C14 ~ C18) 를 직접 import 하지 않음 → 테스트 때 포트에 가짜 구현 주입 (NFR-9)

## 의존성 매트릭스

행 = 의존하는 쪽, 열 = 의존받는 쪽. `●` = 직접 의존 (호출 · import)

| ↓ 의존 \ → 대상 | C1 | C2 | C3 | C4 | C5 | C8 | C9 | C10 | C11 | P1 | P2 | P3 | P4 | P5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C2 PortfolioAnalyzer | ● | | | | | | | | | | | | | |
| C3 RuleValidator | ● | | | | | | | | | | | | | |
| C4 RebalancePlanner | ● | | | | | | | | | | | | | |
| C5 JobRunner | ● | | | | | | | | | | | | ● | |
| C6 CollectionService | ● | | ● | | ● | | | | ● | ● | | | ● | ● |
| C7 SnapshotInputService | ● | | ● | | | | | | | | | | ● | |
| C8 HoldingsQueryService | ● | ● | | | | | | | | | | | ● | |
| C9 RecommendationService | ● | ● | ● | | ● | | | | ● | | ● | | ● | ● |
| C10 TargetPortfolioService | ● | | ● | | | | | | ● | | | | ● | |
| C11 InstrumentCatalogService | ● | | | | ● | | | | | ● | | ● | ● | |
| C12 RebalancePlanService | ● | | | ● | | | | ● | | | | | ● | |
| C13 WebUI | ● | | | | ● | ● | ● | ● | ● | | | | | |
| C14 SamsungBrokerageCollector | ● | | | | | | | | | ○ | | | | ● |
| C15 LLM 추천 어댑터 | ● | | | | | | | | | | ○ | | | ● |
| C16 KrxInstrumentSource | ● | | | | | | | | | | | ○ | | |
| C17 SqliteRepositories | ● | | | | | | | | | | | | ○ | ● |
| C18 EnvSettings | | | | | | | | | | | | | | ○ |

- `○` = 포트 구현 (implements)
- C13 은 C6 · C7 · C12 도 호출 (표 폭 때문에 열 생략): C13 → C6, C7, C12 ●
- C12 → C10: 현재 기준 포트폴리오 조회 (`current()`), C10 → C12 의존 없음
- C19 AppBootstrap → 전체 (조립)

## 순환 의존 점검

| 확인 쌍 | 결과 |
| --- | --- |
| C6 ↔ C11 | C6 → C11 (`refresh_tradable`) 만. C11 은 C6 을 모름 → 순환 없음 |
| C9 ↔ C10 | 서로 직접 의존 없음. 추천안 → 초안 변환은 C10 이 C9 의 결과 (작업 결과, P4 JobRepo 에 저장된 것) 를 읽음 → 순환 없음 |
| C12 ↔ C10 | C12 → C10 만 → 순환 없음 |
| 서비스 ↔ C5 | 서비스 → C5 만 (C5 는 실행 함수만 받음) → 순환 없음 |
| 어댑터 ↔ 서비스 | 어댑터는 포트 · C1 만 의존 → 순환 없음 |

- 결론: 순환 의존 없음

## 통신 패턴

| 구간 | 방식 |
| --- | --- |
| 브라우저 ↔ C13 | HTTP (`127.0.0.1`), 서버 렌더링 HTML. 부분 갱신 · 진행 상태는 htmx 요청 (1 ~ 2초 간격 조회) |
| C13 → 서비스 | 같은 프로세스 안의 함수 호출 (async) |
| 서비스 → C5 | 작업 등록 후 즉시 반환 (비동기 백그라운드 태스크). 상태는 P4 JobRepo 에 기록 |
| 서비스 → 도메인 | 동기 함수 호출 (순수 함수, 부작용 없음) |
| C14 → 삼성증권 웹 | Playwright (보이는 브라우저 창), 조회 화면만 |
| C15 → Gemini API (기본) 또는 Claude API | HTTPS (Google GenAI SDK / Anthropic SDK), 구조화 출력, 전체 시간 제한. 웹 검색 도구는 Claude 만 |
| C16 → KRX 목록 출처 | HTTPS (출처 세부는 Functional Design) |
| C17 → SQLite | 로컬 파일 (데이터 폴더, 버전 관리 제외) |

## 데이터 흐름 다이어그램

```mermaid
flowchart LR
    User(["사용자 (브라우저)"])

    subgraph Web["C13 WebUI"]
        UI["화면 · HTTP"]
    end

    subgraph Svc["서비스"]
        JOB["C5 JobRunner"]
        COL["C6 Collection"]
        INP["C7 SnapshotInput"]
        QRY["C8 HoldingsQuery"]
        REC["C9 Recommendation"]
        TGT["C10 TargetPortfolio"]
        CAT["C11 InstrumentCatalog"]
        PLN["C12 RebalancePlan"]
    end

    subgraph Dom["도메인 (순수)"]
        ANA["C2 Analyzer"]
        VAL["C3 RuleValidator"]
        PLA["C4 Planner"]
    end

    subgraph Ext["어댑터 · 외부"]
        SAM["C14 Samsung 수집기"]
        CLA["C15 LLM (Gemini · Claude)"]
        KRX["C16 KRX 목록"]
        DB[("C17 SQLite")]
    end

    User --> UI
    UI --> COL
    UI --> INP
    UI --> QRY
    UI --> REC
    UI --> TGT
    UI --> PLN
    UI --> CAT
    UI -->|"상태 조회"| JOB

    COL --> JOB
    REC --> JOB
    CAT --> JOB

    COL -->|"잔고 · 매수 가능 목록"| SAM
    COL --> VAL
    COL -->|"매수 가능 목록"| CAT
    INP --> VAL
    QRY --> ANA
    REC -->|"조건 + 규칙만"| CLA
    REC --> VAL
    REC --> ANA
    REC -->|"목록 조회"| CAT
    TGT --> VAL
    TGT --> CAT
    PLN --> PLA
    PLN -->|"현재 포트폴리오"| TGT
    CAT --> KRX
    CAT --> SAM

    COL --> DB
    INP --> DB
    QRY --> DB
    TGT --> DB
    CAT --> DB
    PLN --> DB
    JOB --> DB
```

- LLM (Gemini · Claude) 으로 가는 화살표는 "조건 + 규칙 + 공개 시세 정보만" (보유 종목 · 수량 · 금액 · 계좌번호 없음, NFR-3)
- 삼성증권 수집기는 C6 (잔고 수집) 과 C11 (목록 갱신 버튼) 이 사용하며, 동시에 쓰지 않음 (services.md 동시성 규칙)
