# NFR Design 계획 — U1 core

- 입력: [nfr-requirements.md](../core/nfr-requirements/nfr-requirements.md) (CNFR 37개), [tech-stack-decisions.md](../core/nfr-requirements/tech-stack-decisions.md), [core functional-design](../core/functional-design/) (2026-11-26 검토 답변 R1 ~ R9 반영본)
- 산출물: `aidlc-docs/construction/core/nfr-design/` — nfr-design-patterns.md, logical-components.md
- 깊이: minimal (execution-plan.md). 로컬 · 단일 사용자 앱이라 큐 · 캐시 서버 · 서킷 브레이커 같은 인프라 컴포넌트는 두지 않고, 앱 안의 패턴으로 해결

## 1. 범주별 평가

| 범주 | 해당 여부 | 근거 | 질문 |
| --- | --- | --- | --- |
| 복원력 (Resilience) | 해당 | 저장 원자성 (CNFR-REL-05), 백업 (REL-02 · 03), 작업 상태 정리 (REL-07), 오류 처리 (REL-06), DB 손상 대응은 미정 | Q1, Q3 |
| 확장성 (Scalability) | **질문 없음** | 사용자 1명 · 종목 ≤ 50 · 동시 탭 1 ~ 2 (CNFR-SCAL-01). 확장 패턴 불필요, 데이터 증가 (SCAL-02) 는 색인 하나로 해결 → 설계에 기록만 | — |
| 성능 (Performance) | 해당 | 화면 1초 · CSV 2초 · 시작 5초 (CNFR-PERF-01 ~ 03). 캐시 여부 결정 필요 | Q4 |
| 보안 (Security) | 해당 | 127.0.0.1 (SEC-01), 마스킹 (SEC-05 · LOG-03), 입력 · 출력 처리 (SEC-06), 다른 사이트 요청 거부 (SEC-07) 방식 결정 필요 | Q5 |
| 논리 컴포넌트 | 해당 | DB 연결 방식, 작업 실행 방식 (JobRunner) 결정 필요 | Q1, Q2 |

## 2. 실행 체크리스트

- [x] 2.1 질문 답변 반영
- [x] 2.2 nfr-design-patterns.md: CNFR 마다 대응 패턴 (트랜잭션, 온라인 백업, 스키마 버전 적용, 작업 실행 · 시간 제한, 마스킹, 요청 출처 검사, 오류 처리, 빈 포트 찾기, 로그 회전, 계층 검사 테스트)
- [x] 2.3 logical-components.md: 앱 내부 논리 컴포넌트 (설정, DB 연결, 스키마 적용기, 백업기, 작업 실행기, 로그 설정 · 가림 필터, 요청 검사 미들웨어, 오류 처리기, 실행기) 와 연결 · 시작 순서
- [x] 2.4 점검: nfr-requirements 항목마다 패턴 · 컴포넌트가 1개 이상 대응 (ND-1)

## 3. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1 (논리 컴포넌트 · 복원력 — DB 연결)
SQLite 연결을 어떻게 쓸까요? (화면 요청과 백그라운드 작업이 동시에 DB 를 쓸 수 있음)

A) **요청 · 작업마다 연결을 새로 열고 닫음 + WAL 모드 + 잠금 대기 5초 (권장)**: 읽기와 쓰기가 서로 덜 막히고, 연결 공유 문제가 없음. 쓰기는 항상 트랜잭션 안에서 (CNFR-REL-05)

B) 앱 전체에서 연결 1개를 공유 (잠금으로 순서 보장). 단순하지만 오래 걸리는 작업 중에는 화면 쓰기가 기다림

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (논리 컴포넌트 — 작업 실행기)
백그라운드 작업 (수집 · 추천 · 목록 갱신) 을 어떻게 실행할까요?

A) **같은 프로세스의 비동기 작업 (asyncio task) + 상태 변화마다 DB 에 기록 (권장)**: Playwright · Anthropic SDK 가 비동기를 지원해 잘 맞음. 화면 조회는 DB 의 작업 상태를 읽음. 시간 제한은 작업 전체에 걸고, 넘으면 작업을 취소하고 FAILED (TIMEOUT)

B) 같은 프로세스의 스레드 풀 + 상태는 메모리에만 (앱이 꺼지면 상태 사라짐)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (복원력 — DB 손상)
앱 시작 때 DB 파일 무결성 검사가 실패하면 (파일 손상) 어떻게 할까요?

A) **시작을 멈추고 콘솔과 브라우저 화면에 "DB 파일이 손상되었습니다. README 의 백업 복구 방법을 따라 주세요 (최근 백업: 날짜)" 표시. 자동 백업은 하지 않음 (손상 파일로 좋은 백업을 덮어쓰지 않게) (권장)**

B) 가장 최근 백업으로 자동 복구하고 시작 (손상 파일은 다른 이름으로 보관), 화면에 "백업 (날짜) 으로 복구했습니다" 표시

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (성능 — 캐시)
현황 계산 결과를 캐시할까요?

A) **캐시 없음 (권장)**: 요청마다 최근 스냅샷과 분류를 읽어 계산 (종목 50개 계산 100ms 이내 목표라 충분). 데이터가 바뀌어도 화면이 항상 최신

B) 최근 스냅샷 · 분류가 바뀔 때만 다시 계산하고 그 사이에는 메모리에 둔 결과 사용

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (보안 — 다른 사이트 요청 거부)
상태를 바꾸는 POST 요청이 이 앱 화면에서 온 것인지 어떻게 확인할까요? (CNFR-SEC-07)

A) **요청 출처 검사 (권장)**: POST 의 `Origin` (없으면 `Referer`) 헤더가 `http://127.0.0.1:<실행 포트>` 가 아니면 403 거부. 폼에 추가할 것이 없어 단순

B) A + 폼마다 숨은 토큰 (CSRF 토큰) 을 넣어 서버에서 확인. 더 엄격하지만 모든 폼 · htmx 요청에 토큰 처리 필요

X) Other (please describe after [Answer]: tag below)

[Answer]: A
