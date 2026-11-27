# NFR 요구사항 (NFR Requirements) — U1 core

- 근거: [core-nfr-requirements-plan.md](../../plans/core-nfr-requirements-plan.md) 답변 (Q1 ~ Q9 모두 A), [requirements.md](../../../inception/requirements/requirements.md) NFR-1 ~ NFR-12, [core functional-design](../functional-design/)
- ID 규칙: `CNFR-<분류>-<번호>` (Core NFR). "원 NFR" 열은 requirements.md 의 상위 NFR
- 범위: U1 기능 + **앱 전체 공통 기반** (실행 · 저장 · 로그 · 백업 · 품질). U2 · U3 · U4 고유 NFR (수집 60초, LLM 180초, 계획 1초) 은 각 unit 에서 세부화
- 미결: Functional Design 검토 질문 R1 ~ R9 (계좌 · 종류 · 정기예금) — 아래 항목은 그 답과 무관하게 성립하도록 정함 (CNFR-SEC-03 만 R7 답에 따라 세부 조정)

## 1. 성능 (Performance) — Q5 A

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-PERF-01 | 화면 요청 (현황 · 직접 입력 · 종목 분류) 응답 | 서버 응답 1초 이내 — 보유 종목 50개, 저장된 스냅샷 1,000개 기준 | (신규, Q5) |
| CNFR-PERF-02 | CSV 업로드 미리보기 | 500행 · 1MB 파일 2초 이내 | (신규, Q5) |
| CNFR-PERF-03 | 앱 시작 (서버 준비 + 스키마 적용 + 백업 포함) | 5초 이내 (DB 파일 10MB 이하) | (신규, Q5) |
| CNFR-PERF-04 | 현황 계산 (C2) | 종목 50개 100ms 이내 (CNFR-PERF-01 안에 포함) | NFR-5 (계산 · 검사 1초) |

## 2. 확장성 (Scalability) — Q9 A 전제

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-SCAL-01 | 사용 규모 가정: 사용자 1명, 동시 브라우저 탭 1 ~ 2개, 보유 종목 ≤ 50, 하루 수회 사용 | 이 규모에서 CNFR-PERF 충족. 별도 확장 설계 없음 | NFR-2, Q7 (요구) |
| CNFR-SCAL-02 | 데이터 증가: 스냅샷은 삭제하지 않고 누적 (BR-HIST-01) | 하루 3회 × 10년 ≈ 11,000개에서도 "최근 스냅샷 조회" 가 CNFR-PERF-01 충족 (시각 기준 정렬 · 색인) | (신규) |

## 3. 가용성 · 신뢰성 (Availability · Reliability) — Q4 A, Q9 A

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-REL-01 | 가용성: 사용자가 실행한 동안만 동작 (상시 가동 요구 없음) | 해당 없음 (로컬 개인 도구) | NFR-1 |
| CNFR-REL-02 | 자동 백업: 앱 시작 때 오늘 백업이 없으면 DB 파일 백업 1개 생성 (`data/backup/`, 파일 이름에 날짜), 최근 7개만 보관 | 시작 후 백업 파일 존재, 8번째부터 가장 오래된 것 삭제 | (신규, Q4) |
| CNFR-REL-03 | 백업 일관성: 백업은 DB 의 일관된 시점 복사본 (쓰는 도중 복사 금지) | 백업 파일을 열어 무결성 검사 통과 | (신규) |
| CNFR-REL-04 | 복구 방법: 백업 파일로 DB 를 되돌리는 절차를 README 에 안내 (화면 기능 없음) | README 에 절차 있음 | (신규, Q4) |
| CNFR-REL-05 | 쓰기 원자성: 스냅샷 1건 (보유 종목 포함) 저장은 전부 되거나 전부 안 됨 | 저장 중 오류 시 DB 에 일부 행이 남지 않음 (테스트) | NFR-6 (부분 저장 금지), BR-IN-10 |
| CNFR-REL-06 | 오류 처리: 예상 못한 오류는 화면에 "처리 중 오류가 발생했습니다 (시각)" 간단 표시 + 로그에 상세 (스택 포함) | 화면에 내부 경로 · 스택 노출 없음 | (신규, Q9) |
| CNFR-REL-07 | 작업 (Job) 상태 일관성: 앱 재시작 시 RUNNING 작업 정리 | BR-JOB-04 테스트 통과 | services.md |

## 4. 보안 (Security) — Q3 A (보안 확장 미적용)

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-SEC-01 | 서버는 `127.0.0.1` 에만 바인딩, 외부 접속 불가 | 다른 기기에서 접속 실패 (US-06-AC1) | NFR-2 |
| CNFR-SEC-02 | 저장 위치: DB · 백업 · 로그는 작업 공간의 `data/` (사용자 계정 폴더 아래), 버전 관리 제외 (`.gitignore`) | `.gitignore` 에 `data/`, `.env` 있음 | NFR-3, Q3 A |
| CNFR-SEC-03 | DB 에 넣지 않는 정보: 증권사 로그인 정보, API 키. 계좌번호는 저장하지 않거나 끝자리만 (R7 답에 따라 U2 에서 확정) | 스키마에 해당 열 없음 (테스트로 열 이름 검사) | NFR-3, NFR-12 |
| CNFR-SEC-04 | 파일 암호화 없음 — 보호는 Windows 사용자 계정에 맡김 (요구사항 Q10 "파일 암호화 정도" 를 이 방식으로 확정) | README 에 "PC 계정 보호 전제" 명시 | Q10 → Q3 A |
| CNFR-SEC-05 | 비밀 정보 읽기: API 키는 환경 변수 또는 `.env` (버전 관리 제외) 에서만, 화면 · 로그 · 예외 메시지에 값이 나오지 않음 (마스킹 타입 사용) | 로그 · 화면 출력에 키 문자열이 없음 (테스트) | NFR-12 |
| CNFR-SEC-06 | 입력 처리: 모든 사용자 입력은 서버에서 검증 (BR-IN), HTML 출력은 템플릿 자동 이스케이프, SQL 은 매개변수 바인딩만 (문자열 이어 붙이기 금지) | 코드 검토 · 테스트 (종목명에 `<script>` 입력 시 그대로 문자로 표시) | (신규) |
| CNFR-SEC-07 | 상태를 바꾸는 요청은 POST 만, 다른 사이트에서 보낸 요청 거부 (Origin 검사) — 로컬 서버라도 브라우저의 다른 탭에서 오는 요청 방지 | Origin 이 다른 POST 거부 (테스트) | (신규) |

## 5. 유지보수성 (Maintainability) — Q6 A

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-MAINT-01 | 계층 · 의존 규칙 (domain ← services ← web/adapters, unit 간 허용 방향만) 준수 | 도메인 패키지가 웹 · DB 모듈을 import 하지 않음 (테스트로 import 검사) | NFR-9, application-design |
| CNFR-MAINT-02 | 테스트: pytest, 도메인 (C2 · C3) · 서비스 (C5 · C7 · C8) 단위 테스트, 화면은 HTTP 요청 테스트 | 모든 테스트가 브라우저 · 인터넷 없이 통과 | NFR-9 |
| CNFR-MAINT-03 | 커버리지: 도메인 (`core/domain`) 90% 이상, 전체 70% 이상 (줄 기준) | 커버리지 보고서 | Q6 A |
| CNFR-MAINT-04 | AC 테스트: US-04 ~ US-08 AC 18개마다 테스트 1개 이상, 테스트 이름 · 설명에 AC ID 기재 | AC ID 로 검색해 18/18 | Q5 A (Units) |
| CNFR-MAINT-05 | 코드 품질: ruff 린트 · 포맷 통과 (타입 검사는 하지 않음) | `ruff check` · `ruff format --check` 오류 0 | Q6 A |
| CNFR-MAINT-06 | 스키마 변경: unit 별 스키마 버전으로 앱 시작 때 자동 적용 (Q4 A, Units Generation) | 빈 DB · 이전 버전 DB 모두 시작 성공 (테스트) | (신규) |
| CNFR-MAINT-07 | 문서: README (설치 · 실행 · `.env` 설정 · 백업 복구), 코드 주석은 규칙 ID (BR-*) 참조 | README 항목 존재 | (신규) |

## 6. 사용성 (Usability) — Q7 A, Q8 A

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-USE-01 | 실행: 명령 하나로 서버 시작 + 기본 브라우저 자동 열기, 콘솔 창을 닫으면 종료 | `uv run pension-manager` 후 5초 안에 브라우저에 현황 화면 | Q7 A |
| CNFR-USE-02 | 포트: 기본 포트가 사용 중이면 다른 빈 포트를 골라 그 주소로 브라우저를 엶 (주소는 콘솔에 표시) | 기본 포트 점유 상태에서도 시작 성공 | (신규) |
| CNFR-USE-03 | 지원 브라우저: Windows 의 Edge · Chrome 최신 버전 | 두 브라우저에서 화면 4개 동작 확인 (수동) | Q7 A |
| CNFR-USE-04 | 언어 · 형식: 한국어, BR-FMT 형식 | BR-FMT 테스트 통과 | NFR-10 |
| CNFR-USE-05 | 접근성 기본: 키보드만으로 모든 입력 · 버튼 사용, 표 머리글 지정, 위반 · 경고는 색 + 문구 · 아이콘, 도움말은 키보드 포커스로도 열림 | 화면별 수동 점검표 통과 | Q8 A |
| CNFR-USE-06 | 화면 리소스: htmx 등 화면 라이브러리는 앱에 파일로 포함 (인터넷 없이 화면 동작) | 인터넷을 끊어도 U1 화면 동작 | NFR-1, Q2 A |

## 7. 로그 (Logging) — Q9 A

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| CNFR-LOG-01 | 파일 로그: `data/logs/` 에 날짜별 파일, 14일 지난 파일 자동 삭제 | 15일째 파일 없음 (테스트는 시각 주입) | Q9 A |
| CNFR-LOG-02 | 기록 수준: 시작 · 종료 · 저장 · 작업 상태 변화 = INFO, 검증 위반 = 기록 안 함 (사용자 입력 오류), 예외 = ERROR (스택 포함) | 로그 내용 검사 | Q9 A |
| CNFR-LOG-03 | 가림 처리: API 키 · 로그인 정보는 남기지 않음, 계좌번호는 끝 2자리 외 가림, 금액 · 종목은 기록 가능 | 가림 함수 테스트 | NFR-3, NFR-12, Q9 A |
| CNFR-LOG-04 | 콘솔에도 INFO 이상 출력 (실행 중 상태 확인용) | — | Q9 A |

## 8. 원 NFR ↔ U1 대응

| 원 NFR | U1 대응 |
| --- | --- |
| NFR-1 (로컬 실행) | CNFR-REL-01, CNFR-USE-01 · 06 |
| NFR-2 (사용자 1명, `127.0.0.1`) | CNFR-SEC-01, CNFR-SCAL-01 |
| NFR-3 (로그인 정보 미저장 · 로컬 저장) | CNFR-SEC-02 · 03 · 04, CNFR-LOG-03 (U2 · U3 세부는 각 unit) |
| NFR-5 (계산 · 검사 1초) | CNFR-PERF-04 (U1 계산 부분) |
| NFR-6 (부분 저장 금지) | CNFR-REL-05 (U1 저장 원자성, U2 수집 흐름은 U2) |
| NFR-8 (결정적 계산) | BR-CALC-09 (Functional Design), CNFR-MAINT-02 테스트 |
| NFR-9 (테스트 용이성) | CNFR-MAINT-01 · 02 |
| NFR-10 (한국어 · 형식) | CNFR-USE-04 |
| NFR-11 (기술 스택) | tech-stack-decisions.md (이 stage 에서 확정 → Deferred 해소) |
| NFR-12 (API 키 비노출) | CNFR-SEC-05, CNFR-LOG-03 (설정 읽기 기반. LLM (Gemini · Claude) 호출 쪽은 U3) |
| NFR-4 · 5a · 7 | 해당 없음 (U2 · U3 소관) |
