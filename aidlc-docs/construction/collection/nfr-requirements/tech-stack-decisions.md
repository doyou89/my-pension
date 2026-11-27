# 기술 스택 결정 (Tech Stack Decisions) — U2 collection

- 근거: [collection-nfr-requirements-plan.md](../../plans/collection-nfr-requirements-plan.md) 답변 (Q1 A · Q2 A · Q3 A), [nfr-requirements.md](nfr-requirements.md), 화면 탐색 도구 `.lab/screen-explorer` (2026-11-26 실제 동작)
- 앱 공통 스택은 core 그대로. 버전은 Code Generation 때 설치 시점 안정 버전으로 `uv.lock` 고정

## 결정 표

| 영역 | 결정 | 근거 | 검토한 대안 · 제외 이유 |
| --- | --- | --- | --- |
| 브라우저 자동화 | **Playwright (Python, async API)** | core tech-stack, JobRunner (asyncio) 와 맞음, 화면 탐색 도구에서 동작 확인 | Selenium — 비동기 아님 |
| 브라우저 | **설치된 Edge** (없으면 Chrome 경로도 찾음). Playwright 브라우저 내려받기 (`playwright install`) 안 함 | FD Q1 B · 탐색 도구와 같음. 보안 프로그램이 실제 브라우저에서 동작 | Playwright 내장 Chromium — core 문서의 원래 계획이었으나 보안 프로그램 · 로그인 확인 안 됨 → **core tech-stack 의 "Chromium 설치" 를 고침** |
| 실행 방식 | **Edge 를 보통 프로그램으로 실행** (`--user-data-dir=data/browser-profile`, `--remote-debugging-port=<고정>`, 127.0.0.1) → Playwright `connect_over_cdp` 로 붙음. 이미 떠 있으면 그 창에 붙음 (다음 수집 재사용). 앱을 끝내도 Edge 창은 닫지 않음 (변경 2026-11-27) | Q1 A, FD Q7 B, KNFR-SEC-04 | `launch_persistent_context` — 자동화 표시로 보안 프로그램 · 로그인이 막힐 수 있음 (Q1 B 미선택) |
| 선택자 설정 | **파이썬 모듈 1개** `collection/adapters/selectors.py` (데이터클래스: 이름 · 선택자 · 설명) | Q2 A, KNFR-MNT-01 · 02 | TOML 설정 파일 — 사용자가 A 선택 |
| 화면 읽기 구조 | 어댑터는 계좌잔고 화면의 표 내용 (머리 · 행 글자) 을 꺼내 넘기기만, 표 해석 · 변환 · 검증은 도메인 순수 함수 | KNFR-REL-03 · MNT-04 | 어댑터 안에서 해석 — 브라우저 없이 테스트하기 어려움 |
| 테스트용 견본 | **구조만 본뜬 HTML, 값은 지어낸 것** (`tests/collection/fixtures/`) + 변형 견본 | Q3 A, KNFR-REL-04 | 실제 HTML 가림 — 사용자가 A 선택 |
| 테스트 | 가짜 P1 세션 (서비스 흐름), 견본 HTML 파서 테스트 (BeautifulSoup 없이 표준 `html.parser`), 실제 수집은 수동 1회 | KNFR-REL-03 · 05 | 실제 브라우저 자동 테스트 — 로그인이 사람 몫이라 자동화 불가 |
| 표 파싱 (테스트 · 견본용) | 표준 라이브러리 `html.parser` | 새 의존성 없음 | BeautifulSoup · lxml — 의존성 추가 |

## 추가하는 의존성

| 패키지 | 구분 | 용도 |
| --- | --- | --- |
| `playwright` | 실행 | Edge 에 붙어 화면 이동 · 표 읽기 (브라우저 내려받기 없음) |

## 설정 (`.env`)

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `PM_LOGIN_TIMEOUT_S` | 300 | 로그인 대기 (기존) |
| `PM_COLLECT_TIMEOUT_S` | 420 | 수집 전체 (기존) |
| `PM_BROWSER_DEBUG_PORT` | 9334 (NFR Design KNP-01 — 화면 탐색 도구 9333 과 겹치지 않게) | Edge 원격 디버깅 포트 (127.0.0.1 만) |
| `PM_BROWSER_PATH` | (자동 찾기) | Edge 실행 파일 경로를 직접 지정할 때 |

## NFR Design 으로 넘기는 것

- 디버깅 포트 번호 · 이미 떠 있는 브라우저 재사용 판단 · 앱 종료 때 닫기
- 로그인 대기 (버튼 신호) 를 작업과 주고받는 방식
- 누르기 허용 · 금지 검사, 주소 제한, 확인 창 닫기의 위치
- 화면 견본 HTML 의 범위 (정상 1개 + 변형)
