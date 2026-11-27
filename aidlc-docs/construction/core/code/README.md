# 코드 요약 — U1 core

- 계획: [core-code-generation-plan.md](../../plans/core-code-generation-plan.md) (Step 1 ~ 23)
- 요약 문서: [business-logic-summary.md](business-logic-summary.md) (도메인) · [repository-summary.md](repository-summary.md) (포트 · 저장소 · 설정 · 로그 · 백업) · [web-summary.md](web-summary.md) (화면 · API · 실행기)
- 사용자 안내: 작업 공간 루트 `README.md` (설치 · 실행 · `.env` · 데이터 · 백업 복구 · CSV 형식)

## 스토리 · AC ↔ 파일 ↔ 테스트

| AC | 구현 | 테스트 |
| --- | --- | --- |
| US-04-AC1 | `core/services/snapshot_input.py` (`prefill`, `save_manual`), `web/routes.py` 직접 입력 | `tests/core/services/test_snapshot_input.py::test_us04_ac1_*`, `tests/core/web/test_pages.py::test_us04_ac1_*` |
| US-04-AC2 | `core/domain/models.py` (`Holding.eval_amount`) | `tests/core/domain/test_models.py::test_us04_ac2_*` |
| US-04-AC3 | `core/domain/validation.py`, `snapshot_input.py`, `templates/manual.html` | `test_validation.py::test_us04_ac3_*`, `test_snapshot_input.py::test_us04_ac3_*`, `test_pages.py::test_us04_ac3_*` |
| US-05-AC1 | `core/services/csv_parser.py` (`template_bytes`), `routes.py` | `test_snapshot_input.py::test_us05_ac1_*`, `test_pages.py::test_us05_ac1_*` |
| US-05-AC2 | `csv_parser.py`, `snapshot_input.py` (`parse_csv`, `save_csv`), `templates/csv.html` | `test_snapshot_input.py::test_us05_ac2_*`, `test_pages.py::test_us05_ac2_*` |
| US-05-AC3 | `validation.py`, `csv_parser.py`, `csv.html` | `test_validation.py::test_us05_ac3_*`, `test_snapshot_input.py::test_us05_ac3_*`, `test_pages.py::test_us05_ac3_*` |
| US-06-AC1 | `app.py` (`HOST`, `main`), `adapters/settings.py` | `tests/core/test_launcher.py::test_us06_ac1_*` |
| US-06-AC2 | `models.py`, `domain/analyzer.py`, `templates/holdings.html` | `test_analyzer.py::test_us06_ac2_*`, `test_pages.py::test_us06_ac2_ac3_ac5_*` |
| US-06-AC3 | `domain/formatting.py`, `holdings.html` | `test_pages.py::test_us06_ac2_ac3_ac5_*` |
| US-06-AC4 | `holdings_query.py` (`current_view` → None), `holdings.html` | `test_holdings_query.py::test_us06_ac4_*`, `test_pages.py::test_us06_ac4_*` |
| US-06-AC5 | `formatting.py`, `base.html` | `test_analyzer.py::test_formatting`, `test_pages.py::test_us06_ac2_ac3_ac5_*` |
| US-07-AC1 | `domain/classification.py`, `classifications.html` | `test_classification.py::test_us07_ac1_*`, `test_holdings_query.py::test_us07_*`, `test_pages.py::test_us07_*` |
| US-07-AC2 | `classification.py`, `holdings_query.py`, `adapters/repositories.py` | `test_classification.py::test_us07_ac2_*`, `test_repositories.py::test_classification_repo`, `test_holdings_query.py::test_us07_*`, `test_pages.py::test_us07_*` |
| US-07-AC3 | `templates/macros.html` (RISK_SAFE), `classifications.html` | `test_pages.py::test_us07_*` |
| US-08-AC1 | `analyzer.py`, `holdings.html` | `test_analyzer.py::test_us08_ac1_*`, `test_pages.py::test_us08_ac1_ac2_ac4_*` |
| US-08-AC2 | `analyzer.py`, `holdings.html` | `test_analyzer.py::test_us08_ac2_*`, `test_pages.py::test_us08_ac1_ac2_ac4_*` |
| US-08-AC3 | `analyzer.py` | `test_analyzer.py::test_us08_ac3_*`, `test_pages.py::test_us08_ac3_*` |
| US-08-AC4 | `macros.html` (RISK_RATIO), `analyzer.py` | `test_analyzer.py::test_us08_ac4_*`, `test_pages.py::test_us08_ac1_ac2_ac4_*` |

## 검사 실행 결과 (Step 23, 2026-11-27)

| 명령 | 결과 |
| --- | --- |
| `uv run pytest --cov` | **150 passed**, 0 failed. 커버리지 전체 98% (목표 70%), `core/domain` 99% (목표 90%). 0% 파일: `core/ports/external.py` (U2 · U3 가 구현할 포트 정의만) |
| `uv run ruff check` | All checks passed (src · tests 53개 파일) |
| `uv run ruff format --check` | 53 files already formatted |
| `uv run pension-manager --help` | 사용법 출력 |
| 실제 서버 기동 (`PM_PORT=18765`, 브라우저 끔) | `127.0.0.1:18765` 에서만 LISTEN, `GET /` 200 (빈 상태 문구), Origin 없는 POST 403, `/static/htmx.min.js` 200 → 확인 후 종료 |

- 참고: 테스트 실행 때 `starlette.testclient` 가 "httpx 대신 httpx2 를 쓰라" 는 DeprecationWarning 을 냄 (동작에는 영향 없음, Build and Test 에서 재확인)
- 정식 테스트 보고 · 수동 점검 (Edge · Chrome, 키보드 접근성) 은 Build and Test stage
