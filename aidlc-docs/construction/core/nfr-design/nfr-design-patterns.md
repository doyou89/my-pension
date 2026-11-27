# NFR 설계 패턴 (NFR Design Patterns) — U1 core

- 근거: [core-nfr-design-plan.md](../../plans/core-nfr-design-plan.md) 답변 (Q1 ~ Q5 모두 A), [nfr-requirements.md](../nfr-requirements/nfr-requirements.md), [tech-stack-decisions.md](../nfr-requirements/tech-stack-decisions.md)
- 패턴 ID `NP-nn`. 구현 위치는 [logical-components.md](logical-components.md) 의 논리 컴포넌트 (`LC-nn`)

## 1. 복원력 (Resilience)

### NP-01 연결 단위 작업 + WAL (Q1 A)
- 화면 요청 · 백그라운드 작업마다 SQLite 연결을 새로 열고, 끝나면 닫는다 (연결 공유 없음)
- DB 파일은 WAL 모드 (읽기 · 쓰기 동시 허용), 잠금 대기 5초 (`busy_timeout`), 외래 키 검사 켬
- 대응: CNFR-REL-05, CNFR-PERF-01 · LC-02

### NP-02 쓰기 트랜잭션 (Unit of Work)
- 저장 1건 (스냅샷 + 보유 종목, 분류 1건, 자산군 1건) = 트랜잭션 1개. 오류가 나면 전부 되돌림
- 서비스는 "검증 → 트랜잭션 열기 → 저장 → 확정" 순서. 검증 위반이면 트랜잭션을 열지 않음 (BR-IN-10)
- 대응: CNFR-REL-05, NFR-6 · LC-02, LC-03

### NP-03 시작 시 점검 순서 (Startup Gate, Q3 A)
- 앱 시작 순서: ① 설정 읽기 → ② 로그 설정 → ③ DB 무결성 검사 → ④ 스키마 버전 적용 → ⑤ 오늘 백업 → ⑥ RUNNING 작업 정리 → ⑦ 서버 시작 · 브라우저 열기
- ③ 실패 (손상) 면 ④ ~ ⑥ 을 하지 않고 "DB 손상 안내" 전용 화면만 띄움 (콘솔 · 브라우저에 최근 백업 날짜와 README 복구 절차 안내). 손상 파일로 백업하지 않음
- 대응: CNFR-REL-02 · 04 · 07, CNFR-PERF-03, CNFR-MAINT-06 · LC-01, LC-04, LC-05, LC-06, LC-11

### NP-04 일관된 온라인 백업
- `sqlite3` 백업 기능으로 실행 중에도 일관된 복사본 생성 → 백업 파일에 무결성 검사 → 통과하면 `data/backup/pension-YYYYMMDD.db` 로 확정, 실패하면 버리고 로그 ERROR (시작은 계속)
- 오늘 백업이 이미 있으면 건너뜀. 백업 파일이 7개를 넘으면 가장 오래된 것부터 삭제
- 대응: CNFR-REL-02 · 03 · LC-05

### NP-05 작업 상태 영속 + 전체 시간 제한 (Q2 A)
- 작업 = 같은 프로세스의 비동기 작업 (asyncio task). 상태 변화 (시작 · 단계 메시지 · 종료) 마다 DB 의 작업 행을 갱신 → 화면은 DB 를 조회 (BR-JOB-07)
- 작업 전체에 시간 제한을 걸고, 넘으면 작업을 취소하고 `FAILED (TIMEOUT)` 기록 (BR-JOB-03)
- 같은 종류 · 브라우저 작업 동시 실행 금지는 실행기 안의 잠금 + DB 의 RUNNING 행으로 판단 (BR-JOB-01 · 02)
- 작업 함수 안의 예외는 모두 잡아 `FAILED (원인 코드)` 로 기록, 서버는 계속 동작
- 대응: CNFR-REL-07, NFR-5a (U3 에서 사용) · LC-07

### NP-06 전역 오류 처리
- 처리되지 않은 예외 → 화면에는 "처리 중 오류가 발생했습니다 (시각)" 페이지 (htmx 요청이면 작은 오류 조각), 로그에는 ERROR + 스택
- 화면 응답에 파일 경로 · 스택 · 내부 메시지를 넣지 않음
- 대응: CNFR-REL-06 · LC-10

## 2. 확장성 (Scalability) — 패턴 없음 (근거: CNFR-SCAL-01)

### NP-07 최근 스냅샷 색인
- 스냅샷 테이블에 `(taken_at, id)` 색인 → 스냅샷 1만 개 이상에서도 "최근 1개" 조회가 색인 탐색 1회
- 대응: CNFR-SCAL-02, CNFR-PERF-01 · LC-03

## 3. 성능 (Performance)

### NP-08 캐시 없는 요청 단위 계산 (Q4 A)
- 현황 화면 요청마다 최근 스냅샷 + 분류 + 자산군을 읽어 C2 로 계산. 캐시 없음 (항상 최신)
- 한 요청 안에서 DB 조회는 3회 이내 (스냅샷 + 보유 종목 1회 조인, 분류 1회, 자산군 1회)
- 대응: CNFR-PERF-01 · 04 · LC-03

### NP-09 CSV 한 번 읽기
- 파일을 메모리에서 한 번 읽어 인코딩 판별 → 행 단위 검증. 미리보기는 서버 메모리에 보관 (preview_id, 최근 1개만, 앱 재시작 시 폐기)
- 1MB · 500행 제한으로 처리 시간 상한 보장
- 대응: CNFR-PERF-02 · LC-03 (C7)

### NP-10 빠른 시작
- 시작 단계 (NP-03) 는 모두 로컬 파일 작업 (네트워크 없음). 백업은 하루 1회만, 로그 정리는 날짜 변경 시만
- 대응: CNFR-PERF-03 · LC-11

## 4. 보안 (Security)

### NP-11 루프백 바인딩
- 서버는 `127.0.0.1` 에만 바인딩 (`0.0.0.0` 금지). 포트는 설정값 → 사용 중이면 빈 포트 (NP-18)
- 대응: CNFR-SEC-01 · LC-11

### NP-12 요청 출처 검사 (Q5 A)
- 상태를 바꾸는 메서드 (POST) 는 `Origin` 헤더 (없으면 `Referer`) 가 `http://127.0.0.1:<실행 포트>` 와 같을 때만 통과, 아니면 403
- 둘 다 없으면 거부 (브라우저 폼 · htmx 요청은 Origin 을 보냄). GET 은 상태를 바꾸지 않음 (BR · 엔드포인트 설계 규칙)
- 대응: CNFR-SEC-07 · LC-09

### NP-13 비밀 값 마스킹
- API 키 등 비밀 값은 설정에서 마스킹 타입 (`SecretStr`) 으로만 보관 → 문자열로 찍으면 `**********`
- 로그 가림 필터: 로그 메시지에서 비밀 값 원문 · 계좌번호 형태 (숫자 8자리 이상 + `-` + 2자리) 를 찾아 끝 2자리 외 `*` 처리
- 대응: CNFR-SEC-05, CNFR-LOG-03, NFR-12 · LC-01, LC-08

### NP-14 저장 금지 항목 스키마 검사
- 테스트가 DB 스키마의 모든 열 이름을 읽어 금지 단어 (`password`, `api_key`, `account_no`, `secret`, `token`) 가 없는지 확인
- 대응: CNFR-SEC-03 · LC-04 (테스트)

### NP-15 입력 검증 · 출력 이스케이프 · 매개변수 SQL
- 모든 입력은 서비스의 C3 검증을 거침 (화면 쪽 검사는 안내용), 템플릿 자동 이스케이프 켬 (끄는 곳 없음), SQL 은 `?` 매개변수만
- 대응: CNFR-SEC-06 · LC-03, LC-10 (템플릿 설정)

### NP-16 데이터 위치 · 버전 관리 제외
- 모든 실행 데이터는 `data/` 아래 (DB, backup, logs). `.gitignore` 에 `data/`, `.env`, `.venv/`. 암호화 없음 (CNFR-SEC-04, README 명시)
- 대응: CNFR-SEC-02 · 04 · LC-01

## 5. 유지보수성 · 사용성 · 로그

### NP-17 계층 의존 검사 테스트
- 테스트가 `core/domain` 의 모든 모듈 import 목록을 읽어 웹 · DB · 외부 라이브러리 (fastapi, sqlite3, jinja2 등) import 가 없는지 확인. unit 간 허용 방향 (unit-of-work-dependency.md) 도 같은 방식으로 검사
- 대응: CNFR-MAINT-01 · 테스트

### NP-18 빈 포트 선택 + 브라우저 열기
- 설정 포트 (기본 8765) 에 바인딩 시도 → 실패하면 운영체제가 정해 주는 빈 포트 사용 → 콘솔에 주소 출력 → 서버 준비 후 기본 브라우저로 주소 열기. 콘솔 종료 = 서버 종료
- 대응: CNFR-USE-01 · 02 · LC-11

### NP-19 로컬 정적 파일
- htmx · CSS 는 `core/web/static/` 에서 제공 (외부 CDN 없음)
- 대응: CNFR-USE-06 · LC-10

### NP-20 접근성 기본 템플릿 규칙
- 공통 레이아웃 · 부품에서 일괄 적용: 모든 입력에 라벨, 표 `<th scope>`, 경고 · 위반은 아이콘 + 문구 + 색, 도움말 툴팁은 버튼 요소 (포커스 · Enter 로 열림), 포커스 표시 숨기지 않음
- 대응: CNFR-USE-05 · LC-10

### NP-21 일자별 로그 회전
- 파일 로그 날짜별 회전, 14개 초과분 삭제, 콘솔 INFO. 검증 위반은 로그 안 남김, 예외는 ERROR + 스택
- 대응: CNFR-LOG-01 · 02 · 04 · LC-08

### NP-22 테스트 구조
- 포트 가짜 구현 (`tests/fakes/`: 메모리 저장소, 고정 설정, 고정 시계) + 임시 폴더 SQLite (실제 Repository 테스트) + TestClient (화면 HTTP 테스트). 테스트 이름 · 설명에 AC · BR ID 기재. 커버리지 측정 (도메인 90%, 전체 70%)
- 대응: CNFR-MAINT-02 · 03 · 04 · 05 · LC-12

### NP-23 스키마 버전 적용
- `schema_version(unit, version)` 표 + unit 별 SQL 스크립트 목록 (`core` 1, 2, …). 시작 때 unit 순서 (core → recommendation → rebalance → collection) 로 아직 안 한 버전만 트랜잭션 안에서 적용
- 대응: CNFR-MAINT-06 · LC-04

## 6. NFR ↔ 패턴 추적

| CNFR | 패턴 |
| --- | --- |
| PERF-01 | NP-01, NP-07, NP-08 |
| PERF-02 | NP-09 |
| PERF-03 | NP-03, NP-10 |
| PERF-04 | NP-08 |
| SCAL-01 | (패턴 없음 — 단일 사용자 전제, NP-08 로 충분) |
| SCAL-02 | NP-07 |
| REL-01 | NP-18 (사용자 실행 동안만) |
| REL-02 | NP-03, NP-04 |
| REL-03 | NP-04 |
| REL-04 | NP-03 (안내 화면 + README) |
| REL-05 | NP-01, NP-02 |
| REL-06 | NP-06 |
| REL-07 | NP-03, NP-05 |
| SEC-01 | NP-11 |
| SEC-02 | NP-16 |
| SEC-03 | NP-14 |
| SEC-04 | NP-16 |
| SEC-05 | NP-13 |
| SEC-06 | NP-15 |
| SEC-07 | NP-12 |
| MAINT-01 | NP-17 |
| MAINT-02 | NP-22 |
| MAINT-03 | NP-22 |
| MAINT-04 | NP-22 |
| MAINT-05 | NP-22 (ruff 설정) |
| MAINT-06 | NP-23 |
| MAINT-07 | NP-03 · NP-16 (README 항목: 복구 절차, 암호화 없음 전제) |
| USE-01 | NP-18 |
| USE-02 | NP-18 |
| USE-03 | NP-20 (표준 HTML · CSS 만 사용) |
| USE-04 | (Functional Design BR-FMT, 패턴 불필요) |
| USE-05 | NP-20 |
| USE-06 | NP-19 |
| LOG-01 | NP-21 |
| LOG-02 | NP-21 |
| LOG-03 | NP-13 |
| LOG-04 | NP-21 |
