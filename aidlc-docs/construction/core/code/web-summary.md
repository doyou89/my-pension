# 화면 · API 요약 — U1 core (Step 16 ~ 20)

## 파일

| 파일 | 내용 | 패턴 · NFR |
| --- | --- | --- |
| `src/pension_manager/core/web/shell.py` | FastAPI 앱 생성 (문서 경로 끔), Jinja2 (자동 이스케이프, 표시 형식 필터), 정적 파일, 메뉴 `NAV_ITEMS` (U3 · U4 · 설정은 비활성 자리), `CoreServices` (다른 unit 확장 자리 `features`), 전역 오류 처리 (404 · 500, htmx 요청은 조각), DB 손상 안내 앱 | NP-06 · 15 · 19 · 03 |
| `src/pension_manager/core/web/middleware.py` | `OriginGuardMiddleware`: Host 이름이 127.0.0.1 · localhost 가 아니면 403, POST 는 Origin (없으면 Referer) 이 `http://<Host>` 와 같아야 함 | NP-12, CNFR-SEC-07 |
| `src/pension_manager/core/web/routes.py` | U1 엔드포인트 (아래 표) | frontend-components 4절 |
| `src/pension_manager/core/web/templates/` | `base` · `macros` (도움말 4종 · 위반 목록 · 출처 표시) · `holdings` · `manual` · `manual_row` · `csv` · `classifications` · `classification_row` · `job_status` · `error` · `error_fragment` · `db_corrupt` | NP-20 |
| `src/pension_manager/core/web/static/` | `htmx.min.js` (2.0.4, cdnjs 에서 받음, sha256 `e209dda5…b447`), `app.css` (포커스 표시 · 경고 아이콘 + 문구 + 색), `app.js` (종류별 평가금액 칸 읽기 전용, 자산군 → 위험 · 안전 기본값, 행 삭제) | NP-19 · 20, BR-IN-11 · BR-CL-10 |
| `src/pension_manager/app.py` | `create_app` (시작 순서 ① ~ ⑦), `find_port` (빈 포트), `main` (127.0.0.1 바인딩 · 브라우저 열기 · `--help`) | NP-03 · 11 · 18, CNFR-USE-01 · 02 |

## 엔드포인트

| 메서드 · 경로 | 화면 · 동작 | 서비스 | 스토리 |
| --- | --- | --- | --- |
| `GET /` | 현황 (빈 상태 · 기준 시각 · 출처 · 이전 스냅샷 · 위험자산 카드 · 종목 표 · 자산군 표) | C8 | US-06, US-08 |
| `GET /snapshot/manual` · `POST /snapshot/manual` | 직접 입력 (미리 채움 · 위반 시 400 + 입력값 유지 · 성공 시 303 → `/`) | C7 | US-04 |
| `GET /snapshot/manual/row?n=` | 행 추가 조각 (htmx) | — | US-04 |
| `GET /snapshot/csv` · `GET /snapshot/csv/template` | CSV 화면 · 견본 내려받기 | C7 | US-05 |
| `POST /snapshot/csv` · `POST /snapshot/csv/{preview_id}/confirm` | 업로드 → 미리보기 (위반 시 확인 버튼 비활성) → 저장 (만료 시 409) | C7 | US-05 |
| `GET /classifications` · `POST /classifications/{code}` · `POST /classifications/{code}/reset` | 종목 분류 화면 · 행 저장 · 기본값으로 (htmx 면 행 조각, 아니면 303) | C8 | US-07 |
| `POST /asset-classes` · `POST /asset-classes/{id}/delete` | 자산군 추가 · 삭제 | C8 | US-07 |
| `GET /jobs/{id}` | 작업 상태 조각 (진행 중이면 1.5초 뒤 다시 조회) | C5 | (U2 · U3 용) |

## data-testid (주요)

- 메뉴 `nav-{key}-link`, 현황 `holdings-empty-*-link` · `snapshot-taken-at` · `snapshot-source-badge` · `risk-ratio-value` · `risk-exceeded-warning` · `total-value` · `holdings-row-{code}` · `holdings-eval-{code}` · `holdings-pnl-{code}` · `holdings-return-{code}` · `holdings-weight-{code}` · `asset-class-weight-{자산군}`
- 직접 입력 `manual-entry-form` · `manual-row-{n}-{field}-input` · `manual-row-{n}-kind-select` · `manual-row-{n}-remove-button` · `manual-entry-add-row-button` · `manual-entry-cash-input` · `manual-entry-save-button`
- CSV `csv-template-download-link` · `csv-file-input` · `csv-upload-button` · `csv-preview-row-{n}` · `csv-confirm-button`
- 분류 `classification-row-{code}-{class-select|risk-select|save-button|reset-button|status}` · `asset-class-{name-input|risk-select|add-button}` · `asset-class-{id}-delete-button`
- 공통 `{topic}-help-button` · `{topic}-help-text` · `{prefix}-list` (위반) · `error-message` · `job-status-{id}`

## 테스트 (Step 18 · 20)

| 파일 | 대상 |
| --- | --- |
| `tests/core/web/test_pages.py` | US-06-AC2 ~ AC5, US-08-AC1 ~ AC4, US-04-AC1 · AC3, US-05-AC1 ~ AC3, US-07-AC1 ~ AC3, 자산군, 작업 상태 조각, Origin · Host 검사, `<script>` 이스케이프, 오류 페이지 내부 정보 없음 · 404, 정적 파일 로컬 제공, 버튼 · 선택 상자의 data-testid |
| `tests/core/test_launcher.py` | US-06-AC1 (127.0.0.1 바인딩 · 브라우저 주소), `--help`, 빈 포트, 시작 순서 (스키마 · 백업 · 로그 · 5초 이내), DB 손상 안내 · 백업 안 함 |
