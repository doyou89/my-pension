# NFR 요구사항 (NFR Requirements) — U2 collection

- 근거: [collection-nfr-requirements-plan.md](../../plans/collection-nfr-requirements-plan.md) 답변 (Q1 A · Q2 A · Q3 A), [requirements.md](../../../inception/requirements/requirements.md) NFR-3 · 4 · 6 · 7, [collection functional-design](../functional-design/)
- ID 규칙: `KNFR-<분류>-<번호>` (Kollection NFR — C 는 core 와 겹쳐 K). 앱 공통은 [core nfr-requirements.md](../../core/nfr-requirements/nfr-requirements.md) 의 CNFR 그대로

## 1. 성능

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| KNFR-PERF-01 | "로그인 완료" 뒤 계좌잔고 이동 · 조회 · 읽기 · 저장 60초 이내 (보유 50개) | 화면 견본 50개 파싱 · 변환 · 검증 1초 이내 (테스트), 실제 수집 1회 수동 측정 | NFR-4, US-01-AC5 |
| KNFR-PERF-02 | 단계 대기 시간: 화면 이동 15초, "조회" 뒤 표 표시 15초, 요소 찾기 10초. 넘으면 그 항목 `READ_FAILED` (무한 대기 없음) | 가짜 세션 테스트 | NFR-4 |
| KNFR-PERF-03 | 작업 전체 420초 (`PM_COLLECT_TIMEOUT_S`, 로그인 대기 300초 `PM_LOGIN_TIMEOUT_S` 포함) | U1 JobRunner 시간 제한 | NFR-4 |

## 2. 신뢰성

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| KNFR-REL-01 | 전부 아니면 안 함: 읽기 · 변환 · 검증 중 하나라도 실패하면 저장하지 않음, 이전 스냅샷 유지 | 실패 원인 9종마다 저장 0건 (테스트) | NFR-6, US-02-AC2 |
| KNFR-REL-02 | 저장 전 합계 확인 (상품 합 = 총 평가금액, 현금성 합 = 요약) + U1 입력 검증 | 테스트 | NFR-6 |
| KNFR-REL-03 | 화면 읽기 (파서) 는 브라우저 없이 HTML 문자열로 테스트 가능하게 분리: 브라우저는 화면 HTML · 표 내용만 넘기고, 표 해석 · 변환은 순수 함수 | 화면 견본 HTML 테스트 | NFR-9 |
| KNFR-REL-04 | 테스트용 화면 견본: 실제 계좌잔고 화면의 구조 (표 · 열 · 버튼 · 2줄 구조) 만 본뜨고 값은 지어낸 숫자 · 상품명 (Q3 A). 견본 변형 (열 이름 변경 · 열 순서 바꿈 · 줄 빠짐 · 알 수 없는 상품) 으로 실패 경로 검사 | 견본에 실제 금액 · 상품 · 계좌번호 · 이름이 없음 | NFR-9 |
| KNFR-REL-05 | 실제 수집 1회를 사용자가 수동 확인 (unit 완료 기준). 기본 `pytest` 는 브라우저 · 인터넷 없이 통과 | 수동 확인 기록 | unit-of-work U2 완료 기준 |

## 3. 보안

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| KNFR-SEC-01 | 입력 칸에 값을 넣는 코드 없음 (`fill` · `type` · 키 입력 함수를 쓰지 않음), 쿠키 · 저장소를 읽는 코드 없음 | 코드 검사 테스트 (금지 함수 이름) | NFR-3, US-01-AC2 |
| KNFR-SEC-02 | 누르기 허용 목록: SelectorConfig 의 탭 · 계좌 선택 · "조회" 만. 글자에 주문 · 매수 · 매도 · 매매 · 이체 · 신청 · 변경 · 해지 · 로그아웃이 있으면 누르기 전에 막음 | 금지 글자 요소를 누르려 하면 실패 (테스트) | FR-1.6, US-01-AC6 |
| KNFR-SEC-03 | 이동은 `samsungpop.com` 안에서만, 확인 창은 닫기 (취소) | 테스트 | FR-1.6 |
| KNFR-SEC-04 | 브라우저 실행 (Q1 A): 설치된 Edge 를 앱 전용 프로필 (`data/browser-profile/`) · 원격 디버깅 포트 (127.0.0.1 만, 고정 포트) 로 실행하고 Playwright 가 붙음. 포트는 127.0.0.1 에만 열려 외부 컴퓨터는 붙을 수 없음. **창이 열려 있는 동안 내 PC 의 다른 프로그램은 붙을 수 있음** — README 에 안내, 사용이 끝나면 창을 닫도록 권함. 앱을 끝내도 창 · 포트는 사용자가 닫을 때까지 열려 있음 (변경 2026-11-27) | 포트가 127.0.0.1 에만 열림 (실행 인자 검사 테스트) | NFR-3 |
| KNFR-SEC-05 | 프로필 폴더는 `data/` 안 (버전 관리 제외). 백업 (U1) 대상 아님. 앱은 프로필 파일을 읽지 않음 | `.gitignore` · 백업 대상 확인 | NFR-3 |
| KNFR-SEC-06 | 계좌번호: 계좌 선택 칸 글자에서 계좌유형 ("퇴직연금(DC)") 만 씀. 계좌번호는 DB · 로그 · 화면 · 오류 문구에 넣지 않음 (U1 가림 필터도 거침) | 로그 · 스냅샷에 계좌번호 모양 없음 (테스트) | NFR-3, CNFR-SEC-03 |

## 4. 유지보수성

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| KNFR-MNT-01 | 화면 주소 · 선택자 · 표 머리 글자는 파이썬 모듈 1개 (`collection/adapters/selectors.py`) 에만 (Q2 A). 항목마다 이름 (화면 문구에 쓰는 한국어) · 선택자 · 설명 | 다른 파일에 삼성증권 주소 · 선택자 문자열이 없음 (검사 테스트) | NFR-7, US-03-AC1 |
| KNFR-MNT-02 | 선택자 모듈의 값 형식 검사 테스트 (빈 값 · 중복 이름 · 허용 목록 밖 버튼) | 테스트 | US-03-AC2 |
| KNFR-MNT-03 | 실패 로그: 항목 이름 · 선택자 · 시각 · 원인 + 그때 표의 머리 글자 (열 이름) 목록 (WARNING, NFR Design Q3 A). 계좌번호 · 로그인 정보 · 금액 · 상품명 · 화면 본문 없음 | 로그 테스트 | US-03-AC3 |
| KNFR-MNT-04 | 계층: 도메인 (변환 · 검증) 은 Playwright 를 import 하지 않음, Playwright 는 어댑터 1곳에만 | 계층 검사 테스트 | NFR-9 |

## 5. 사용성

| ID | 요구사항 | 측정 기준 | 원 NFR |
| --- | --- | --- | --- |
| KNFR-USA-01 | 로그인 대기 화면에 남은 시간 표시, "로그인 완료" · "취소" 버튼 | 화면 테스트 | US-01-AC1 |
| KNFR-USA-02 | 실패 문구는 원인별 + 직접 입력 · CSV 버튼, 성공은 현황 이동 + 한 줄 요약 | 화면 테스트 | US-02-AC1 · AC3 |
| KNFR-USA-03 | Edge 가 설치돼 있지 않으면 수집 버튼을 눌렀을 때 "Edge 를 찾지 못했습니다 — 직접 입력 · CSV 를 쓰세요" | 테스트 | (경계) |

## 6. 원 NFR ↔ U2

| 원 NFR | U2 대응 |
| --- | --- |
| NFR-3 (로그인 정보 미저장) | KNFR-SEC-01 · 04 · 05 · 06 |
| NFR-4 (수집 60초) | KNFR-PERF-01 ~ 03 |
| NFR-6 (실패 시 저장 안 함) | KNFR-REL-01 · 02 |
| NFR-7 (선택자 한 곳) | KNFR-MNT-01 · 02 |
| NFR-9 (외부 없이 테스트) | KNFR-REL-03 ~ 05, KNFR-MNT-04 |
