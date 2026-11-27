# 서비스 (Services)

- 서비스 = 흐름을 조율하는 컴포넌트 (C5 ~ C12). 계산 · 판단은 도메인 (C2 ~ C4) 에 맡기고, 외부 연동은 포트 (P1 ~ P5) 로만 호출
- 오래 걸리는 작업 (수집 · 추천 · 목록 갱신) 은 C5 JobRunner 로 백그라운드 실행, 화면은 `GET /jobs/{id}` 를 1 ~ 2초마다 조회 (Q3 A)
- 시간 제한 · 재요청 횟수 같은 값은 설정 (P5) 으로 두고 Functional Design · NFR Design 에서 확정

## 서비스 목록

| 서비스 | 책임 | 사용하는 도메인 · 포트 | 스토리 |
| --- | --- | --- | --- |
| C5 JobRunner | 백그라운드 작업 실행 · 상태 · 시간 제한 · 종류별 1개 제한 | P4 JobRepo | US-01, US-02, US-10, US-14 |
| C6 CollectionService | 잔고 자동 수집 흐름 | C3, P1, P4, C11 | US-01, US-02, US-03 |
| C7 SnapshotInputService | 수동 입력 · CSV 흐름 | C3, P4 | US-04, US-05 |
| C8 HoldingsQueryService | 현황 조회 · 분류 수정 | C2, P4 | US-06, US-07, US-08 |
| C9 RecommendationService | LLM 추천 · 검증 · 재요청 · 대체 | C2, C3, P2, P5, C11 | US-09 ~ US-12, US-14 |
| C10 TargetPortfolioService | 편집 · 확정 · 이력 | C3, P4, C11 | US-13, US-14 |
| C11 InstrumentCatalogService | 종목 목록 저장 · 갱신 · 검색 | P1, P3, P4 | US-01, US-12, US-13, US-14 |
| C12 RebalancePlanService | 매매 계획 계산 | C4, P4 | US-15 ~ US-17 |

## 오케스트레이션

### S1 잔고 자동 수집 (C6) — US-01, US-02, US-03

```text
화면 "잔고 수집" → POST /collect → C6.start_collection → C5.start(COLLECT)
  [작업]
  1. report("브라우저에서 직접 로그인해 주세요")       P1.open_login
  2. P1.wait_logged_in(login_timeout)                   실패 → 작업 CANCELLED, 저장 없음 (US-02-AC4)
  3. report("잔고 읽는 중")                              P1.read_dc_balance
       ReadFailure(field) → 작업 FAILED, 실패 항목 · 선택자 로그, 저장 없음 (US-02-AC1~3)
  4. C3.validate_snapshot_input                         위반 → FAILED, 저장 없음
  5. P4.SnapshotRepo.save(source=AUTO)                  (US-01-AC4)
  6. report("매수 가능 종목 목록 갱신 중")               P1.read_dc_tradable → C11.refresh_tradable  (Q5 B)
       실패해도 스냅샷은 유지, 경고만 남김
  7. P1.close
화면: GET /jobs/{id} 조회 → DONE 이면 현황 새로고침, FAILED 면 실패 항목 + 직접 입력 · CSV 버튼
```

### S2 수동 입력 · CSV (C7) — US-04, US-05

```text
직접 입력: GET /snapshot/manual (C7.prefill) → POST → C3.validate_snapshot_input
           → 위반 있으면 행 표시 · 저장 안 함 / 없으면 SnapshotRepo.save(source=MANUAL)
CSV:      POST /snapshot/csv → C7.parse_csv (C3 검증 포함) → 미리보기 (위반 행 표시)
           → 위반 없을 때만 confirm → SnapshotRepo.save(source=CSV)
```

### S3 현황 조회 · 분류 (C8) — US-06 ~ US-08

```text
GET / → C8.current_view → SnapshotRepo.latest + ClassificationRepo.get_all (없는 종목은 기본값)
      → C2.analyze → 화면 (종목 표, 자산군 비중, 위험자산 % · 70% 경고, 스냅샷 시각 · 출처)
POST /classifications/{code} → C8.update_classification → 현황 다시 계산
```

### S4 LLM 추천 (C9) — US-09 ~ US-12, US-14

```text
GET /recommend → C9.llm_status (키 없음 → 요청 버튼 비활성, 직접 입력 안내)
POST /recommend → C3.validate_request (위험자산 0 ~ 70%) → C5.start(RECOMMEND, timeout=llm_timeout)
  [작업]
  catalog = C11.snapshot()
  feedback = []
  for attempt in 1..(1 + 최대 재요청 2):
      report("추천 생성 중 (시도 n)")                  Claude 첫 시도는 "웹 검색 · 추천 생성 중"
      draft = session.attempt(feedback)   # session = P2.open_session(req, DcRules, catalog 시세), 추천 1회에 1번 (RNP-04)   요청에는 조건 + 규칙 + 공개 시세 정보만 (보유 정보 없음)
            LlmUnavailable → 작업 FAILED(원인), 대체 안내 (S6)
      violations = C3.validate_weights(draft) + C3.validate_tradable(draft.codes, catalog)
      if 없음: 결과 보관 → DONE
      feedback = violations
  마지막 draft + violations 보관 → DONE (위반 표시, 확정 불가)
  시간 초과 (전체) → C5 가 작업 FAILED("응답 시간 초과") → 대체 안내 (S6)
GET /recommend/{job_id} → C9.outcome_view → 추천안 + C2.compare_to_target (현재 보유와 차이) + 참고용 문구
```

### S5 목표 포트폴리오 편집 · 확정 (C10) — US-13

```text
POST /portfolio/draft (추천 작업 ID 또는 직접 입력) → C10.draft_from_recommendation | draft_manual
편집 (비중 수정 · 종목 삭제 · 추가) → 추가 종목은 C11.search_tradable 결과에서만 (US-13-AC5)
   → POST /portfolio/draft/recheck → C10.recheck (합계 · 위험자산 · 위반 즉시 표시)
POST /portfolio/confirm → C3.validate_weights + validate_tradable → 위반 시 거부
   → PortfolioRepo.save_confirmed (이전 것은 이력으로 유지)
```

### S6 LLM 을 쓸 수 없을 때 (C9 + C10) — US-14

```text
원인 (네트워크 · API 오류 · 키 없음 · 시간 초과) 표시
  C10.current() 있음 → "YYYY-MM-DD 확정 포트폴리오를 계속 사용합니다" + 계획 화면 이동 가능
  C10.current() 없음 → "직접 입력" (C10.draft_manual) → S5 와 같은 검사 · 확정
```

### S7 매매 계획 (C12) — US-15 ~ US-17

```text
GET /plan → C12.compute
   SnapshotRepo.latest 없음 → "먼저 잔고를 입력하세요"
   C10.current 없음 → "먼저 목표 포트폴리오를 확정하세요" + 추천 화면 버튼 (US-15-AC9)
   C4.plan(snapshot, target, classes, prices) → 계획
       계획 후 위험자산 > 70% → 계획 미표시 + 경고 (US-16-AC2)
화면: 종목별 매도 · 매수 · 유지 · 수량 · 금액 · 순서, 지금 매수 가능분, 계획 후 비중, 가격 기준 시각,
      "주문은 삼성증권에서 직접", "수수료 · 세금 제외 참고용", T+2 도움말
```

### S8 종목 목록 갱신 (C11) — US-12, US-13

```text
"종목 목록 갱신" 버튼 → POST /instruments/refresh → C11.start_refresh → C5.start(CATALOG)
  [작업] P3.fetch_listed → CatalogRepo.replace_listed
         로그인 브라우저 (P1) 로 read_dc_tradable → CatalogRepo.replace_tradable  (사용자 로그인 필요)
잔고 수집 (S1 단계 6) 때도 매수 가능 목록 함께 갱신
설정 화면에 상장 목록 · 매수 가능 목록의 마지막 갱신 시각 표시
```

## 작업 동시성 규칙 (C5)

| 규칙 | 내용 |
| --- | --- |
| 종류별 1개 | 같은 kind (COLLECT · RECOMMEND · CATALOG) 작업이 RUNNING 이면 새 시작 거부, 진행 중 작업 ID 반환 |
| 브라우저 공유 금지 | COLLECT 와 CATALOG (브라우저 사용) 는 동시에 실행하지 않음 |
| 앱 재시작 | RUNNING 상태로 남은 작업은 시작 시 FAILED("앱 재시작") 로 정리 |
