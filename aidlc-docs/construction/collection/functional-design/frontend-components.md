# 프런트엔드 컴포넌트 (Frontend Components) — U2 collection

- 방식: U1 과 같음 (서버 렌더링 + htmx, U1 Layout · JobStatusPanel 재사용). 새 페이지는 없고 U1 화면에 버튼 · 조각을 붙임
- 규칙: [business-rules.md](business-rules.md)

## 1. 붙는 곳

```text
현황 화면 (U1)          ── CollectButton ("잔고 수집", 빈 상태 · 스냅샷 머리)  + CollectNotice (성공 한 줄)
직접 입력 화면 (U1)     ── CollectButton
#job-panel (U1 Layout)  ── CollectStatusPanel (진행 · 로그인 대기 · 실패 안내)
```

- U1 은 이미 `collect_enabled` 로 버튼 자리를 둠 (U2 가 켬)

## 2. 부품

| 부품 | props | 동작 · 표시 | 규칙 |
| --- | --- | --- | --- |
| CollectButton | running_job | `POST /collect` (htmx) → #job-panel 에 CollectStatusPanel. 실행 중 작업이 있으면 그 상태를 보여 줌 | BR-CUI-01, BR-JOB-01 |
| CollectStatusPanel (로그인 대기) | job | "브라우저에서 직접 로그인한 뒤 '로그인 완료' 를 누르세요 (남은 시간 m분)" + [로그인 완료] (`POST /collect/{id}/logged-in`) + [취소] (`POST /jobs/{id}/cancel`). 로그인이 확인되지 않으면 그 안내 한 줄 | BR-LOGIN-01 · 04 · 05 |
| CollectStatusPanel (진행) | job | 단계 문구 (잔고 화면 여는 중 → 잔고 읽는 중 → 저장 중), 1.5초마다 조회 | BR-CUI-02 |
| CollectStatusPanel (성공) | job | 현황 화면으로 자동 이동 (`data-auto-redirect`, U3 와 같은 방식) | BR-CUI-03 |
| CollectStatusPanel (실패 · 취소) | job | 원인 문구 (예: "매입원금 항목을 읽지 못했습니다") + [직접 입력] (`/snapshot/manual`) + [CSV 업로드] (`/snapshot/csv`) | BR-CFAIL-01 · 02, US-02-AC3 |
| CollectNotice | 최근 수집 결과 | 현황 화면 위 "삼성증권에서 잔고를 수집했습니다 (종목 n개, 예수금 m원)" — 방금 끝난 수집으로 이동했을 때만 | BR-CUI-03 |

## 3. 엔드포인트 (U2)

| 메서드 · 경로 | 부품 | 서비스 | 응답 |
| --- | --- | --- | --- |
| `POST /collect` | CollectButton | C6 `start_collection` | CollectStatusPanel 조각 |
| `POST /collect/{job_id}/logged-in` | 로그인 완료 버튼 | C6 `confirm_login` | CollectStatusPanel 조각 |
| `GET /jobs/{id}` · `POST /jobs/{id}/cancel` | U1 그대로 | C5 | 조각 (COLLECT 는 U2 템플릿) |
| `GET /?collected={job_id}` | CollectNotice | C6 결과 조회 | 현황 화면 |

## 4. data-testid

- `collect-start-button` · `collect-status-message` · `collect-login-done-button` · `collect-cancel-button` · `collect-login-remaining` · `collect-failure-text` · `collect-manual-link` · `collect-csv-link` · `collect-success-notice`
