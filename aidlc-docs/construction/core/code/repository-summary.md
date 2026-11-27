# Repository · 저장소 요약 — U1 core (Step 8 ~ 13)

## 포트 (Step 8)

| 파일 | 내용 |
| --- | --- |
| `src/pension_manager/core/ports/repositories.py` | P4 — Snapshot · Classification · AssetClass · Job 저장소 프로토콜 |
| `src/pension_manager/core/ports/clock.py` | 시계 프로토콜 + `SystemClock` (UTC) |
| `src/pension_manager/core/ports/external.py` | P1 브라우저 (U2 구현), P2 LLM (U3), P3 종목 목록 (U3) 인터페이스, `LlmUnavailableError` · `ReadFailureError` |
| P5 설정 | `core/adapters/settings.py` 의 `Settings` 를 그대로 주입 (별도 프로토콜 없음) |

## 어댑터 (Step 9 ~ 11)

| 파일 | 내용 | 패턴 · NFR |
| --- | --- | --- |
| `core/adapters/settings.py` | 환경 변수 `PM_*` · `.env`, `GEMINI_API_KEY` · `ANTHROPIC_API_KEY` 는 `SecretStr`, `PM_LLM_PROVIDER` · `PM_LLM_MODEL` (2026-11-27 U3 NFR Requirements 로 추가), 주소 `HOST = 127.0.0.1` 고정 | NP-13, CNFR-SEC-01 · 05 |
| `core/adapters/logging_setup.py` | 콘솔 + `data/logs/pension-manager.log` 자정 회전 14개, 비밀 값 · 계좌번호 (끝 2자리 외) 가림 필터 | NP-13 · 21, CNFR-LOG-01 ~ 04 |
| `core/adapters/db.py` | 연결마다 WAL · busy_timeout 5000 · foreign_keys, `transaction()` (BEGIN IMMEDIATE / ROLLBACK), `check_integrity()`, 시각은 UTC ISO 문자열 | NP-01 · 02 · 03 |
| `core/adapters/schema.py` + `sql/core_v1.sql` | `schema_version(unit, version)`, unit 순서 core → recommendation → rebalance → collection, 버전마다 트랜잭션 1개 | NP-23, CNFR-MAINT-06 |
| `core/adapters/repositories.py` | Snapshot (저장 = 트랜잭션 1개, 최근 · 이력 · 과거 종목 찾기), Classification, AssetClass, Job (RUNNING 정리 · 종류별 20개 보관) | NP-02 · 07 · 15 |
| `core/adapters/backup.py` | `data/backup/pension-YYYYMMDD.db` (한국 날짜), 온라인 백업 → 무결성 검사 → 확정, 7개 보관, 실패해도 시작 계속 | NP-04, CNFR-REL-02 · 03 |

## 테이블 (core_v1)

| 테이블 | 주요 열 | 색인 · 제약 |
| --- | --- | --- |
| `snapshot` | id, taken_at (UTC), source (AUTO · MANUAL · CSV), cash | `ix_snapshot_taken (taken_at, id)`, cash ≥ 0 |
| `snapshot_holding` | snapshot_id, seq, code, name, kind (ETF · STOCK · BOND · DEPOSIT), quantity, price, avg_price, eval_amount_override, cost_override, reported_eval_amount · pnl · return | PK (snapshot_id, code), quantity > 0, `ix_holding_code` |
| `asset_class` | id, name (UNIQUE), builtin, default_risk, sort_order | 기본 8개 초기값 (BR-CL-10) |
| `classification` | code (PK), asset_class_id (FK), risk, updated_at | |
| `job` | id, kind, status, stage_message, started_at, finished_at, timeout_s, result (JSON), error_code, error_message | `ix_job_kind (kind, started_at)` |
| `schema_version` | unit, version | |

- 금지 열 (로그인 정보 · API 키 · 계좌번호) 없음 — 테스트로 검사 (NP-14)

## 테스트 (Step 12)

| 파일 | 대상 |
| --- | --- |
| `tests/core/adapters/test_repositories.py` | 스냅샷 왕복 · 최근 규칙 (BR-HIST-02) · 원자적 저장 (CNFR-REL-05) · 과거 종목, 분류 (US-07-AC2), 자산군 초기값 · 추가 · 삭제, 작업 (BR-JOB-04 · 06), 스키마 적용 · 재적용 · 실패 되돌림, 금지 열, PRAGMA · 무결성 |
| `tests/core/adapters/test_backup_settings_logging.py` | 백업 하루 1회 · 7개 · 무결성 · 실패 시 임시 파일 없음, 설정 기본값 · 키 마스킹, 로그 가림 (메시지 · 예외) · 14개 회전 · 폴더 실패 시 콘솔 |

- 실행 결과 (Step 12 시점): `uv run pytest tests/core/adapters` → 20 passed
