# 비즈니스 로직 모델 (Business Logic Model) — U3 recommendation

- 근거: [business-rules.md](business-rules.md), [domain-entities.md](domain-entities.md), [services.md](../../../inception/application-design/services.md) S4 · S5 · S6 · S8
- 계층: 정규화 · 검증 · 판정 · 비교는 도메인 (순수 함수, LLM · 인터넷 없이 테스트, NFR-9). 서비스 (C9 · C10 · C11) 가 포트 (P2 · P3 · 저장소) 와 작업 (C5) 을 묶음

## F1 추천 화면 열기 (C9 · C11) — US-09-AC1 · AC3

```text
GET /recommend
  status = C9.llm_status()                 키 있음 → "LLM 사용 가능 (키 설정됨)" / 없음 → 안내 + 요청 버튼 비활성 (BR-FB-03)
  catalog = C11.snapshot()                 비어 있음 → "먼저 종목 목록을 갱신하세요" + 버튼 막음 / 7일 초과 → 경고 (BR-CAT-05)
                                           tradable_source = RULE → 추정 안내 (BR-MSG-03)
  조건 폼 = 마지막 추천 기록의 조건 | 기본값 (BR-REQ-07)
  실행 중 RECOMMEND 작업 있음 → 진행 상태 패널 표시
  최근 추천 기록 목록 (최대 20), 현재 확정 포트폴리오 요약, "직접 입력" 버튼 (항상)
```

## F2 추천 요청 (C9 `start_recommendation`) — US-10-AC1 · AC2 · AC4 · AC6

```text
POST /recommend (조건)
  violations = BR-REQ-01 ~ 04 (조건) + BR-PRIV-04 (계좌번호 모양)
  위반 있음 → 400, 폼 다시 표시 + 칸 옆 위반 (BR-REQ-08), 작업 시작 안 함
  키 없음 · 목록 비어 있음 → 거부 (BR-REQ-05)
  job = C5.start(RECOMMEND, timeout = 180초)   이미 실행 중이면 그 작업 (BR-JOB-01)
  → 진행 상태 패널 (1.5초마다 GET /jobs/{id})
```

- 사용자가 누를 때만 실행. 타이머 · 시작 시 자동 실행 없음 (BR-REQ-06)

## F3 추천 작업 본문 (C9 `run_recommendation`) — US-10-AC3 · AC5, US-12, US-14-AC2

```text
record = 새 RecommendationRecord(request)
catalog = C11.snapshot()
catalog_lines = 매수 가능 종목의 (code, name, type) + 공개 시세 정보   BR-PRIV-01 ③ (보유 정보 없음)
feedback = []
for n in 1..3:                                                   BR-REC-01
    n ≥ 2 이고 남은 시간 < 30초 → record FAILED(TIMEOUT "시간 부족으로 재요청 못 함") → 대체 안내 (F8)   BR-REC-12
    report("추천 생성 중 (시도 n/3)")                            BR-REC-14 (Claude 첫 시도는 "웹 검색 · 추천 생성 중")
    try raw = session.attempt(feedback, progress)   # session = P2.open_session(request, DcRules, catalog_lines), 추천 1회에 1번 엶 (RNP-04)
    except LlmUnavailableError(reason) → record FAILED(reason) → 작업 FAILED → 대체 안내 (F8)
    except LlmFormatError(detail)      → attempt(n, 형식 오류 위반 BR-REC-03) ; feedback = 형식 안내 ; continue
    report("검증 중")
    draft = normalize(raw, catalog, classifications)              BR-REC-02 (표준 코드 · 이름 · 반올림 · 프로그램 구분)
    draft = fix_small_sum(draft)                                  BR-REC-04
    violations = check_format(draft)                              BR-REC-03  BLOCK
               + validate_weights(draft, target)                  BR-REC-05  BLOCK(70%) / CONDITION(목표 초과)
               + check_floor(draft, target)                       BR-REC-06  CONDITION
               + validate_tradable(draft.codes, catalog)          BR-REC-07  BLOCK
               + check_count(draft, min, max)                     BR-REC-08  CONDITION
               + check_sources(draft)  (P2.supports_web_search 일 때만)  BR-REC-09  CONDITION
    attempt(n, draft, violations)
    if violations 없음 → record PASSED(n) ; 끝
    feedback = violations 메시지 + draft 요약 (code, weight)      BR-REC-10
    report("규칙 위반 k건 — 다시 요청 중")
끝까지 위반 → 형식이 맞은 시도가 있으면 record VIOLATIONS(마지막으로 형식이 맞은 시도)
              없으면 record FAILED(FORMAT)                         BR-REC-11
기록 저장 (최근 20건 유지) → 작업 DONE, result = record.id
전체 180초 초과 → C5 가 작업 FAILED(TIMEOUT) → record FAILED(TIMEOUT) (BR-REC-12)
취소 → CANCELLED (BR-REC-13)
```

- 로그: 시도 번호 · 위반 규칙 ID · 소요 시간만 (BR-PRIV-06)

## F4 추천 결과 보기 (C9 `outcome_view`) — US-11, US-12-AC5

```text
GET /recommend/{record_id}
  record → 표시 시도 (BR-REC-11)
  lines: 종목명 · 코드 · 목표 비중 · 구분 (프로그램, "구분 다름 (AI: …)" BR-RISK-U3-03) · 이유
  comparison = operating_compare(최근 스냅샷, draft)                BR-CMP-01 ~ 04
  위반: BLOCK 빨강 + 사유, CONDITION 노랑 + 사유. adjustments ("합계 맞춤" 등) 표시
  전략 요약, 출처 링크 목록 (없으면 "출처 없음" 경고), "AI 추천은 참고용…" (BR-MSG-01)
  status = FAILED → 원인 + 대체 안내 (F8)
  "이 안으로 편집 · 확정" → F5
```

## F5 초안 편집 · 다시 계산 (C10 `draft_from_recommendation` · `recheck`) — US-13-AC1 · AC5

```text
GET /portfolio/edit?from={record_id}  → draft = BR-TP-01
GET /portfolio/edit?manual=1          → draft = 빈 초안 (BR-TP-06)
편집 (비중 · 삭제 · 추가 · 현금 · 자산군 · 위험) → POST /portfolio/draft/recheck (폼 전체)
  check = 합계, 위험자산 %, 위반 (BR-TP-03: BR-W-01 ~ 03 (70% 만), BR-W-05, 중복), 비교 (BR-CMP)
  → 합계 · 위험자산 · 위반 · 비교 조각만 바꿈 (초안은 서버에 저장 안 함)
종목 추가: GET /instruments/search?q= → 매수 가능 종목만 (BR-CAT-08) → 고르면 줄 추가 (구분 = BR-RISK-U3-01)
떠나려 하면 확인 창 (BR-TP-08)
```

## F6 확정 (C10 `confirm`) — US-13-AC2 · AC3 · AC4 · AC6

```text
POST /portfolio/confirm (폼 전체)
  catalog 비어 있음 → 거부 (BR-CAT-05)
  violations = BR-TP-03 (서버에서 다시)
  있음 → 400, 편집 화면 + 위반 ("비중 합계 99.00% ≠ 100%" · "위험자산 71.00% > 70%")
  없음 → 한 번에 (트랜잭션):
          TargetPortfolio 저장 (confirmed_at = 지금, origin, 이유 · 요약 · 출처 · 목표 위험 복사)
          구분이 U1 적용 분류와 다른 줄 → Classification 저장 (BR-RISK-U3-04)
       → 303 → GET /portfolio (현재 기준 + 이력)
이전 확정 포트폴리오는 이력으로 남음 (BR-TP-05)
```

## F7 목표 포트폴리오 보기 (C10 `current`) — US-13-AC6

```text
GET /portfolio          현재 기준 (가장 늦게 확정한 것): 줄 · 현금 · 확정 시각 · 출처 (추천 / 직접 입력) · 전략 요약 · 출처 링크 + 비교
                        이력 목록 (확정 시각 · 출처 · 종목 수)
GET /portfolio/{id}     이력 한 건 상세 (읽기만)
없음 → "확정한 목표 포트폴리오가 없습니다" + 추천 · 직접 입력 버튼
```

## F8 LLM 을 쓸 수 없을 때 (C9 + C10) — US-14

```text
원인 (BR-FB-01) 표시
  C10.current() 있음 → "YYYY-MM-DD 확정 포트폴리오를 계속 사용합니다" + 계획 (U4 전에는 목표 포트폴리오) 링크
  없음 → "직접 입력" → F5 (manual) → F6
키 없음 (US-14-AC3): 추천 요청 버튼은 비활성, "직접 입력" 은 사용 가능
```

## F9 종목 목록 갱신 (C11 `start_refresh` · `refresh_listed`) — US-12, US-13-AC5

```text
POST /instruments/refresh → 인증키 없음 → 거부 (BR-CAT-06) / C5.start(CATALOG)
  [작업]
  report("ETF 목록 받는 중") ; etfs  = P3 (ETF)
  report("국채 목록 받는 중") ; bonds = P3 (채권) → 국채만 (BR-CAT-03)
  둘 중 하나라도 실패 → 작업 FAILED(원인), 이전 목록 그대로 (BR-CAT-02)
  instruments = 표준 코드 (BR-CAT-01) + 매수 가능 판정 (BR-CAT-04, RULE) + 종가 · 기준일 (BR-CAT-07)
  목록 통째로 바꿈, listed_refreshed_at · tradable_refreshed_at = 지금, tradable_source = RULE
  → DONE, result = { ETF n개, 국채 m개, 매수 가능 k개, 종가 기준일 }
U2 이후: 수집 작업이 C11.refresh_tradable(codes, at) 호출 → tradable_source = BROKER, 매수 가능 = 상장 ∩ 삼성증권 목록
```

## F10 LLM 연결 확인 (C9) — US-09-AC1 보조

```text
POST /settings/llm-check → 키 없음 → "{제공자} API 키가 설정되지 않았습니다" (Gemini · Claude)
                         → P2.check() (짧은 요청) → 성공 "연결 확인됨 (HH:MM)" / 실패 원인 (BR-FB-01)
결과는 앱 실행 중 메모리에만 (Q14 A)
```

## 검산 예시

### 예시 1 — US-11-AC2 (비교, 정기예금 없음)

| 항목 | 값 |
| --- | --- |
| 스냅샷 | ETF A 5,000,000 · 국채 B 4,000,000 · 예수금 1,000,000 → 총 10,000,000, 정기예금 0 → 기준 금액 10,000,000 |
| 현재 비중 | ETF A 50.00% · 국채 B 40.00% · 현금 10.00% |
| 추천안 | ETF A 40% · ETF C 20% · 국채 B 35% · 현금 5% |
| 차이 (목표 − 현재) | ETF A **-10.00%p**, ETF C **+20.00%p** (현재 0), 국채 B **-5.00%p**, 현금 **-5.00%p** ✓ AC 값과 같음 |

### 예시 2 — 정기예금이 있을 때 (Q6 A, BR-CMP-01)

| 항목 | 값 |
| --- | --- |
| 스냅샷 | 예시 1 + 정기예금 2,000,000 → 총 12,000,000 |
| 기준 금액 | 12,000,000 − 2,000,000 = 10,000,000 → 현재 비중은 예시 1 과 같음, 화면에 "정기예금 2,000,000원 제외 기준" |
| 계좌 전체 위험자산 | 운용 부분 목표 위험 60% 면 계좌 전체로는 6,000,000 ÷ 12,000,000 = 50.00% (≤ 70%) — 운용 부분이 70% 이하면 계좌 전체도 70% 이하 |
| LLM 요청 | 정기예금 금액 · 비중을 보내지 않음 (BR-PRIV-02) |

### 예시 3 — US-12-AC1 · AC2 (재요청)

| 시도 | 추천안 (목표 위험 60%) | 검증 | 결과 |
| --- | --- | --- | --- |
| 1 | KODEX 200 (069500, 위험) 40, KODEX 레버리지 (122630, 위험) 20, 국고채 B (안전) 35, 현금 5 | 합계 100 ✓, 위험 60 (하한 55 ~ 목표 60) ✓, 122630 은 목록에 있지만 `LEVERAGE` → BR-REC-07 BLOCK "레버리지 ETF KODEX 레버리지 (122630) 는 DC 매수 불가" | 재요청 (feedback = 위반 1건 + 초안 요약) |
| 2 | 069500 40, ETF C (위험) 20, 국고채 B 35, 현금 5 | 위반 없음 | `PASSED`, 2차 안 표시 (US-12-AC2). 1차부터 이랬다면 재요청 없이 표시 (US-12-AC1) |

### 예시 4 — 합계 오차 (Q9 A, BR-REC-04 · US-12-AC3)

| 응답 | 처리 |
| --- | --- |
| 세 종목 33.33 · 33.33 · 33.33, 현금 0 → 합계 99.99 | 차이 0.01 ≤ 0.10 → 현금 0.01, "합계 맞춤: 현금 +0.01%p" → 합계 100.00 ✓ |
| 종목 합 + 현금 = 95.00 | 차이 5.00 > 0.10 → BR-W-02 "비중 합계 95.00% ≠ 100%" → 재요청 (US-12-AC3) |
| 합계 100.05, 현금 0.02 | 차이 0.05 ≤ 0.10 이지만 맞추면 현금 −0.03 < 0 → 맞추지 않음 → BR-W-02 위반 |

### 예시 5 — 목표 위험자산 비중 범위 (Q8 A, BR-REC-05 · 06)

| 목표 | 추천 위험 | 판정 |
| --- | --- | --- |
| 60 | 60 | 통과 (US-12-AC1) |
| 60 | 55 | 통과 (하한 55 와 같음) |
| 60 | 50 | CONDITION "목표 60.00% 보다 5%p 넘게 낮습니다" → 재요청 |
| 60 | 65 | CONDITION "목표 60.00% 를 넘습니다" → 재요청 |
| 60 | 75 | BLOCK "위험자산 75.00% 가 목표 60.00% · 한도 70% 초과" → 재요청 (US-12-AC4) |
| 3 | 0 | 통과 (하한 0) |
| 확정 단계 | 50 (목표 60) | 하한 · 목표 초과 검사 없음 → 70% 이하면 확정 가능 |

### 예시 6 — US-13 확정 검사

| 초안 | 결과 |
| --- | --- |
| ETF A 40, ETF C 20, 국채 B 35, 현금 5 | 합계 100, 위험 60 → 확정 저장 (US-13-AC2) |
| … 현금 4 | "비중 합계 99.00% ≠ 100%" → 확정 안 됨 (US-13-AC3) |
| ETF A 51, ETF C 20, 국채 B 29 | "위험자산 71.00% > 70%" → 확정 안 됨 (US-13-AC4) |

## 데이터 흐름 요약

| 데이터 | 만드는 곳 | 저장 | 쓰는 곳 |
| --- | --- | --- | --- |
| Instrument (목록 · 종가) | F9 (P3) | ✅ 통째로 교체 | 검증 · 검색 · LLM 요청 (코드 · 이름 · 종류만) · U4 가격 |
| RecommendationRecord | F3 | ✅ 최근 20건 | F4 · F5 · 조건 미리 채움 |
| PortfolioDraft | F5 | ❌ (화면 폼) | F5 · F6 |
| TargetPortfolio | F6 | ✅ 전부 | F7 · U4 |
| Classification | F6 (다른 것만) | ✅ (U1 테이블) | U1 현황 · U4 |
| LlmStatus 확인 결과 | F10 | ❌ (메모리) | 설정 화면 |
| LlmSelection (LLM 선택) | F11 | ✅ (U3 설정 표, 1건) | 설정 화면 · 추천 · 연결 확인 |

## F11 LLM 선택 저장 (CR-1, 2026-11-27) — US-09-AC4 ~ AC6

```text
GET /settings
  선택 = 저장된 LlmSelection, 없으면 .env 값 (BR-LLM-01)
  → 제공자 2개 (키 설정 여부 · 웹 검색 지원) + 모델 목록 + 직접 입력 칸, 지금 선택이 골라져 있음

POST /settings/llm  (provider, model 또는 custom_model)
  provider 가 gemini · claude 가 아님            → 400 "제공자를 다시 고르세요"
  모델 이름이 비었거나 형식에 맞지 않음           → 400 "모델 이름 형식이 올바르지 않습니다" (BR-LLM-02), 저장 안 함
  → LlmSelection 저장 (1건, 덮어씀) · 이전 연결 확인 결과 지움 (BR-LLM-06)
  → 설정 화면 조각: "저장했습니다 — 다음 추천부터 {제공자} · {모델} 을 씁니다" + 새 상태 (키 없음이면 안내)

추천 시작 (F1) · 연결 확인 (F10)
  선택을 읽어 그 제공자 · 모델의 어댑터를 씀 (BR-LLM-05). 진행 중인 추천은 시작 때의 어댑터 그대로
```

- F1 · F9 · F10 의 "고른 제공자" 는 모두 이 선택. 추천 기록 · 오늘 요청 수는 그 추천에 실제로 쓴 제공자 · 모델로 남음 (기존과 같음)
