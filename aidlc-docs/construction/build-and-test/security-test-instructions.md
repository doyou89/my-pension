# 보안 테스트 안내 (Security Test Instructions)

- 범위: 로컬 전용 앱 (서버는 `127.0.0.1` 에만 열림, 사용자 1명). 확장 "Security Baseline" 은 Requirements Analysis 에서 쓰지 않기로 했으므로, 요구사항 (NFR-1 · 3 · 12) 과 unit 별 보안 요구에 한해 확인한다
- 침투 테스트 · 외부 스캔은 하지 않는다 (외부에 열린 주소 없음)

## 1. 의존성 취약점 점검
```powershell
uv export --no-hashes --no-emit-project --format requirements-txt > requirements-audit.txt
uvx pip-audit -r requirements-audit.txt --disable-pip --no-deps
Remove-Item requirements-audit.txt
```
- **기대 결과**: `No known vulnerabilities found`
- 2026-11-27: 고정된 패키지 56개에서 알려진 취약점 없음

## 2. 자동 테스트로 확인하는 것 (기본 실행에 포함)

| 요구 | 내용 | 테스트 |
| --- | --- | --- |
| NFR-1 · CNFR-SEC-01 | 서버는 127.0.0.1 에만, 다른 출처의 POST 거절 | `tests/core/test_launcher.py`, `test_origin_guard`, 각 unit 화면 테스트의 다른 출처 POST |
| NFR-3 · KNFR-SEC-01 | 수집 코드가 입력 칸에 값을 넣지 않고 쿠키 · 저장소를 읽지 않음 | `test_u2_never_types_or_reads_cookies_and_changes_screen_only_in_safe_actions` |
| FR-1.6 · KNFR-SEC-02 · 03 | 조회 전용: 허용 목록 · 금지 글자 · 삼성증권 주소만 · 확인 창 닫기 | `tests/collection/adapters/test_adapters.py` |
| KNFR-SEC-04 | 디버깅 포트는 127.0.0.1 에만 | `test_launch_args_bind_debug_port_to_loopback_and_app_profile` |
| KNFR-SEC-06 · CNFR-LOG | 계좌번호 · 금액 · 상품명이 로그 · 오류 문구에 없음 | `tests/collection/services/` 의 로그 테스트, `tests/core/adapters/test_backup_settings_logging.py` |
| NFR-12 | API 키가 화면 · 로그 · DB 에 없음 | U3 화면 · 저장소 테스트 (금지 열 이름), `test_settings_page_shows_providers_models_and_web_search` |
| NFR-3 (LLM 전송 범위) | LLM 에 잔고 · 계좌 정보를 보내지 않음, 계좌번호 모양 입력 차단 | `tests/recommendation/services/` (프롬프트 · `test_account_like_blocked`) |
| 입력 검증 · 출력 이스케이프 | 잘못된 값 거절, 스크립트 글자 이스케이프 | `test_script_in_name_is_escaped`, `test_script_escaped_rnfr_sec_09`, `test_custom_model_bad_values_and_key_missing_provider` |

## 3. 빌드 산출물 점검
- sdist · wheel 에 `.env` · `data/` · 브라우저 프로필 · 화면 탐색 출력이 들어 있지 않음 (2026-11-27 확인)
- `.gitignore`: `data/` · `.env` · `.lab/screen-explorer/out/` · `profile/` · `dist/`

## 4. 알고 쓰는 것 (설계에서 받아들인 위험)
- **DB 파일은 암호화하지 않음** — Windows 사용자 계정에 맡김 (README "데이터와 보안")
- **수집용 Edge 의 디버깅 포트**: 창이 열려 있는 동안 내 PC 의 다른 프로그램이 그 포트로 브라우저를 조작할 수 있음. 2026-11-27 변경으로 앱을 끝내도 창을 닫지 않으므로, 사용이 끝나면 직접 닫아야 함 (README 에 안내)
- **Gemini 무료 등급**: 입력 내용을 Google 이 제품 개선에 사용할 수 있음 (화면에 안내)
