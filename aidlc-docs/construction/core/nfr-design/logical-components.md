# 논리 컴포넌트 (Logical Components) — U1 core

- 근거: [nfr-design-patterns.md](nfr-design-patterns.md), [components.md](../../../inception/application-design/components.md) (C1 ~ C19), [tech-stack-decisions.md](../nfr-requirements/tech-stack-decisions.md)
- 외부 인프라 컴포넌트 (메시지 큐, 캐시 서버, 서킷 브레이커, 로드 밸런서) 없음 — 로컬 단일 프로세스 앱 (CNFR-SCAL-01). 아래는 모두 **앱 안의 모듈**
- `LC-nn` = 논리 컴포넌트, 괄호 안 = Application Design 컴포넌트

## 1. 목록

| ID | 논리 컴포넌트 | 책임 | 패턴 | 위치 (unit-of-work.md 코드 구성) |
| --- | --- | --- | --- | --- |
| LC-01 | Settings (C18) | 환경 변수 · `.env` 읽기 (data 경로, 포트, 작업별 시간 제한, API 키 `SecretStr`), 기본값 | NP-13, NP-16 | `core/adapters/settings` |
| LC-02 | Db (C17 공통) | 연결 열기 (WAL · busy_timeout 5초 · 외래 키), 트랜잭션 컨텍스트 (`with db.transaction()`), 연결 닫기 | NP-01, NP-02 | `core/adapters/db` |
| LC-03 | Repositories (C17 U1) | 스냅샷 · 보유 종목 · 분류 · 자산군 · 작업 저장 · 조회 (매개변수 SQL, 색인) | NP-02, NP-07, NP-08, NP-15 | `core/adapters/repositories` |
| LC-04 | SchemaMigrator | `schema_version` 관리, unit 별 SQL 스크립트 순서 적용, 기본 자산군 8개 넣기 (core 버전 1) | NP-23, NP-14 | `core/adapters/schema` + `core/adapters/sql/` |
| LC-05 | BackupManager | 하루 1회 온라인 백업 → 무결성 검사 → 확정, 7개 보관 | NP-04 | `core/adapters/backup` |
| LC-06 | IntegrityChecker | 시작 때 DB 무결성 검사, 손상 시 안내 정보 (최근 백업 날짜) 반환 | NP-03 | `core/adapters/db` |
| LC-07 | JobRunner (C5) | asyncio 작업 실행 · 시간 제한 · 취소, 종류별 · 브라우저 작업 잠금, 상태를 JobRepo 에 기록, 시작 때 RUNNING 정리 | NP-05 | `core/services/jobs` |
| LC-08 | Logging | 콘솔 + 날짜별 파일 (14개), 가림 필터 (비밀 값 · 계좌번호) | NP-13, NP-21 | `core/adapters/logging` |
| LC-09 | OriginGuard | POST 요청의 Origin · Referer 가 실행 주소와 같은지 검사, 아니면 403 | NP-12 | `core/web/middleware` |
| LC-10 | WebShell (C13 골격) | FastAPI 앱 · 템플릿 (자동 이스케이프) · 정적 파일 · 공통 레이아웃 · 접근성 부품 · 전역 오류 처리 · DB 손상 안내 화면 | NP-06, NP-15, NP-19, NP-20 | `core/web/` |
| LC-11 | Launcher (C19) | 시작 순서 (NP-03) 실행, 127.0.0.1 바인딩, 빈 포트 선택, 브라우저 열기 | NP-03, NP-10, NP-11, NP-18 | `app.py` |
| LC-12 | TestSupport | 포트 가짜 구현 (메모리 저장소, 고정 설정, 고정 시계), 임시 DB 픽스처, TestClient 픽스처, 계층 import 검사 · 스키마 금지 단어 검사 | NP-14, NP-17, NP-22 | `tests/fakes/`, `tests/core/` |

- 도메인 (C1 ~ C3) · 서비스 (C7 · C8) 는 Functional Design 의 컴포넌트 그대로이며 이 표의 컴포넌트를 포트 (P4 저장소, P5 설정) 로만 사용

## 2. 연결 관계

```mermaid
flowchart TD
    L["LC-11 Launcher (app.py)"]
    S["LC-01 Settings"]
    G["LC-08 Logging"]
    I["LC-06 IntegrityChecker"]
    M["LC-04 SchemaMigrator"]
    B["LC-05 BackupManager"]
    J["LC-07 JobRunner"]
    W["LC-10 WebShell"]
    O["LC-09 OriginGuard"]
    D["LC-02 Db"]
    R["LC-03 Repositories"]
    SV["서비스 C7 · C8 (+ U2 · U3 · U4 서비스)"]
    DM["도메인 C1 · C2 · C3"]

    L -->|"① 읽기"| S
    L -->|"② 설정"| G
    L -->|"③ 검사"| I
    L -->|"④ 적용"| M
    L -->|"⑤ 백업"| B
    L -->|"⑥ 정리"| J
    L -->|"⑦ 시작"| W
    W --> O
    W --> SV
    SV --> DM
    SV -->|"P4"| R
    SV --> J
    J -->|"작업 상태"| R
    R --> D
    I --> D
    M --> D
    B --> D
```

## 3. 시작 순서와 실패 처리 (NP-03)

| 단계 | 컴포넌트 | 실패 시 |
| --- | --- | --- |
| ① 설정 읽기 | LC-01 | 콘솔에 잘못된 설정 이름 출력 후 종료 (값은 출력하지 않음) |
| ② 로그 설정 | LC-08 | `data/logs/` 생성 실패 → 콘솔 로그만으로 계속 |
| ③ 무결성 검사 | LC-06 | 손상 → ④ ~ ⑥ 건너뛰고 ⑦ 에서 "DB 손상 안내" 화면만 제공 |
| ④ 스키마 적용 | LC-04 | 오류 → 트랜잭션 되돌림, 안내 화면 + 로그 ERROR |
| ⑤ 오늘 백업 | LC-05 | 실패 → 로그 ERROR, 시작은 계속 |
| ⑥ RUNNING 작업 정리 | LC-07 | — |
| ⑦ 서버 시작 · 브라우저 열기 | LC-11, LC-10 | 포트 실패 → 빈 포트로 재시도 (NP-18) |

## 4. 다른 unit 이 쓰는 것

| 컴포넌트 | 사용 unit | 사용 방식 |
| --- | --- | --- |
| LC-02 Db · LC-04 SchemaMigrator | U3 (테이블 소유) | 자기 SQL 스크립트 · Repository 를 추가하고 같은 Db 사용 |
| LC-07 JobRunner | U3 (RECOMMEND · CATALOG), U2 (COLLECT) | 작업 함수 등록 · 시간 제한 설정 (LC-01) |
| LC-01 Settings | U3 (API 키, LLM 시간 제한), U2 (로그인 대기 시간) | 설정 항목 추가 |
| LC-08 Logging | 전 unit | 같은 로거 · 가림 필터 |
| LC-09 · LC-10 | 전 unit 화면 | 라우터 등록, 공통 레이아웃 · 부품 사용 |
