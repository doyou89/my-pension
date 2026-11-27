# NFR Requirements 계획 — U1 core

- 입력: [core functional-design](../core/functional-design/) (domain-entities, business-rules, business-logic-model, frontend-components), [requirements.md](../../inception/requirements/requirements.md) NFR-1 ~ NFR-12, [unit-of-work-story-map.md](../../inception/application-design/unit-of-work-story-map.md) (U1 NFR: NFR-1, 2, 8, 9, 10, 12 기반)
- 산출물: `aidlc-docs/construction/core/nfr-requirements/` — nfr-requirements.md, tech-stack-decisions.md
- U1 은 공통 기반이라 **전체 앱의 기술 스택**도 여기서 정한다 (U3 · U2 고유 라이브러리 — Anthropic SDK, Playwright — 의 세부 설정은 해당 unit 에서)

## 1. 확인한 환경 (2026-11-26, 사용자 PC)

| 항목 | 값 |
| --- | --- |
| OS | Windows 10 Home |
| Python | 3.13 (설치됨, `py -0` 기준 유일한 버전) |
| 패키지 도구 | uv 0.13 · pip 26 설치됨 |
| git | 2.27 (작업 공간은 아직 git 저장소 아님) |
| Node.js | 12 (오래됨, 화면은 Node 없이 만드는 방식이라 사용 안 함) |

## 2. 미결 사항 (Functional Design 검토 질문)

- [core-functional-design-review-questions.md](core-functional-design-review-questions.md) R1 ~ R9 는 사용자가 나중에 답하기로 함 (2026-11-26 audit). NFR 결정은 이 답에 영향받지 않도록 정하고, 답이 오면 Functional Design 을 고칠 때 NFR 영향도 다시 확인

## 3. 실행 체크리스트

- [x] 3.1 질문 답변 반영
- [x] 3.2 nfr-requirements.md: 성능 · 확장성 · 가용성 · 보안 · 신뢰성 · 유지보수성 · 사용성 항목별 측정 기준 (U1 범위 + 전체 공통)
- [x] 3.3 tech-stack-decisions.md: 언어 · 웹 프레임워크 · 템플릿 · 화면 갱신 · DB 접근 · 테스트 · 품질 도구 · 패키지 관리, 각 선택 근거와 대안
- [x] 3.4 점검: U1 에 해당하는 NFR (NFR-1, 2, 8, 9, 10, 12) 이 모두 들어갔는지, 결정마다 근거가 있는지

## 4. 질문

각 `[Answer]:` 뒤에 선택지 문자를 적고, 저장 (Ctrl+S) 후 "답변 완료" 라고 알려 주세요.

## Question 1 (기술 스택 — 언어 · 패키지 관리)
Python 버전과 패키지 관리 도구를 어떻게 할까요?

A) **Python 3.13 (설치된 것) + uv (권장)**: `pyproject.toml` 하나로 의존성 관리, `uv sync` 로 가상 환경 · 설치, `uv run` 으로 실행 · 테스트. 의존성 버전을 잠금 파일 (`uv.lock`) 로 고정

B) Python 3.13 + pip + venv + `requirements.txt` (도구가 익숙한 방식, 잠금은 수동)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2 (기술 스택 — 웹 · DB 접근)
웹 서버와 DB 접근 방식을 어떻게 할까요? (Application Design 에서 FastAPI + Jinja2 + htmx + SQLite 로 정함)

A) **FastAPI + Jinja2 + htmx (CDN 대신 파일로 포함) + 표준 라이브러리 `sqlite3` 직접 SQL (권장)**: 테이블이 적고 단순해 ORM 없이 Repository 안에 SQL 을 둠. 의존성 최소

B) A 와 같되 DB 는 SQLAlchemy (ORM · 마이그레이션 도구 Alembic). 테이블이 늘어도 관리 쉬움, 대신 배울 것 · 의존성 증가

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3 (보안 — 로컬 데이터 보호)
요구사항 Q10 답 "A) 로컬 데이터 — 기본 수준 (파일 암호화 정도)" 를 어떻게 구현할까요? (보안 확장은 미적용)

A) **암호화 없이 OS 계정 보호에 맡김 (권장)**: DB 파일은 내 Windows 사용자 폴더 아래 (`data/`), 계좌번호는 저장하지 않거나 끝자리만, 로그인 정보 · API 키는 DB 에 넣지 않음 (NFR-3 · NFR-12). 내 PC 에 로그인한 사람만 볼 수 있음

B) DB 파일 전체 암호화 (SQLCipher 등) + 앱 시작 때 비밀번호 입력. 다른 사람이 파일을 복사해도 못 읽음, 대신 설치가 복잡하고 비밀번호를 잊으면 데이터 복구 불가

C) 민감 필드만 암호화 (예: 계좌번호 · 금액), 키는 Windows 자격 증명 관리자에 보관

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 (가용성 · 신뢰성 — 백업)
로컬 DB 파일 (스냅샷 · 분류 · 포트폴리오 이력) 백업은 어떻게 할까요?

A) **앱 시작 때 하루 1회 자동 백업 파일 생성, 최근 7개 보관 (권장)** (`data/backup/`). 복구는 백업 파일을 직접 덮어쓰는 방법을 README 에 안내

B) 백업 기능 없음 — 필요하면 사용자가 `data/` 폴더를 직접 복사

C) 화면에 "백업 내려받기" 버튼 (DB 파일 또는 CSV 내보내기) 만 제공

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 (성능 — 화면 응답)
U1 화면 응답 시간 기준을 어떻게 할까요? (요구사항에는 수집 60초 · 계획 1초 · LLM 180초만 있음)

A) **화면 (현황 · 입력 · 분류) 요청 1초 이내, CSV 500행 미리보기 2초 이내, 앱 시작 5초 이내 (권장)** — 종목 50개 · 스냅샷 1,000개 기준

B) 별도 기준 없음 — 개인용이라 체감상 느리지 않으면 됨

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6 (유지보수성 — 테스트 · 코드 품질)
테스트와 코드 품질 기준을 어떻게 할까요?

A) **pytest + 도메인 (C2 · C3) · 서비스 (C5 · C7 · C8) 단위 테스트 필수, 화면은 HTTP 요청 테스트 (FastAPI TestClient), 커버리지 목표 도메인 90% · 전체 70%, ruff (린트 · 포맷) 사용 (권장)**. 타입 검사는 하지 않음

B) A + mypy 타입 검사 (엄격 모드) 까지

C) 커버리지 목표 없이 AC 테스트만

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7 (사용성 — 실행 방법 · 브라우저)
앱을 어떻게 실행하고 열까요?

A) **명령 하나 (`uv run pension-manager`) 로 서버 시작 + 기본 브라우저 자동 열기, 콘솔 창을 닫으면 종료 (권장)**. 지원 브라우저: Windows 의 Edge · Chrome 최신 버전

B) A + 바탕화면 바로가기 (.bat 파일) 제공

C) 브라우저 자동 열기 없이 주소 (`http://127.0.0.1:포트`) 만 안내

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8 (사용성 — 접근성)
화면 접근성 기준을 어떻게 할까요?

A) **기본 수준 (권장)**: 키보드만으로 모든 입력 · 버튼 사용 가능, 표에 머리글 지정, 위반 · 경고는 색만이 아니라 문구 · 아이콘으로도 표시, 도움말 툴팁은 키보드 포커스로도 열림

B) 특별한 기준 없음

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9 (확장성 · 로그)
로그는 어떻게 남길까요? (확장성은 사용자 1명 · 종목 50개 · 하루 수회 사용 기준이라 별도 확장 요구 없음으로 봄)

A) **파일 로그 (`data/logs/`, 날짜별, 14일 보관), 계좌번호 · API 키 · 로그인 정보는 남기지 않음 (가림 처리), 오류는 화면에도 간단히 표시 (권장)**

B) 콘솔 출력만 (파일 로그 없음)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
