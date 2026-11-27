# 프런트엔드 컴포넌트 (Frontend Components) — U1 core

- 방식: 서버 렌더링 HTML + htmx 부분 갱신 (Application Design Q2 A). "props" = 템플릿에 넘기는 값, "state" = 화면 안에서 바뀌는 값
- U1 이 만드는 것: 공통 레이아웃 · 공통 부품 + 현황 · 직접 입력 · CSV · 종목 분류 화면. 추천 · 계획 · 수집 · 설정 화면은 각 unit 이 이 레이아웃 · 부품을 사용
- 엔드포인트는 [component-methods.md](../../../inception/application-design/component-methods.md) C13 기준, U1 Functional Design 에서 분류 화면 (Q10 B) 엔드포인트를 추가

## 1. 화면 계층

```text
Layout (공통)
├── NavBar: 현황 · 잔고 입력 · 종목 분류 · 포트폴리오 추천 (U3) · 매매 계획 (U4) · 설정 (U3)
├── JobStatusPanel 자리 (작업 진행 중일 때 상단 표시, U2 · U3 사용)
└── 본문
    ├── HoldingsPage           GET /
    │   ├── SnapshotHeader     (시각 · 출처, 이전 스냅샷 목록 펼치기)
    │   ├── EmptyState         (스냅샷 없음)
    │   ├── HoldingsTable
    │   ├── AssetClassTable
    │   └── RiskSummaryCard
    ├── ManualEntryPage        GET /snapshot/manual
    │   ├── HoldingRowEditor × n
    │   ├── CashInput
    │   └── ViolationList
    ├── CsvUploadPage          GET /snapshot/csv
    │   ├── CsvUploadForm
    │   ├── CsvPreviewTable
    │   └── ViolationList
    └── ClassificationPage     GET /classifications
        ├── ClassificationTable (행마다 ClassificationRowForm)
        └── AssetClassManager
공통 부품: MoneyText · PctText · DiffText · DateTimeText · HelpTooltip · ViolationList · SourceBadge
```

## 2. 공통 부품

| 부품 | props | 동작 · 규칙 |
| --- | --- | --- |
| MoneyText | amount (정수 \| 없음) | BR-FMT-01, 없음 → "-" |
| PctText | ratio (정밀 값 \| 없음) | BR-FMT-02, 없음 → "-" |
| DiffText | diff_ratio | BR-FMT-03 (+/− 부호, %p) |
| DateTimeText | utc 시각 | BR-FMT-04 (한국 시간) |
| SourceBadge | source | BR-FMT-06 |
| HelpTooltip | topic (`RISK_SAFE` · `RISK_RATIO` · 이후 unit 이 추가) | 아이콘에 마우스를 올리거나 (키보드 포커스) 누르면 설명 표시. 문구는 아래 표 |
| ViolationList | violations | 위반을 행 번호 순으로 나열, 각 항목을 누르면 해당 행 · 칸으로 이동 |
| JobStatusPanel | job_id | 1.5초마다 `GET /jobs/{id}` (htmx), stage_message 표시, 끝난 상태면 조회 중단 + 결과 링크 (BR-JOB-07) |

### HelpTooltip 문구 (U1)

| topic | 문구 | AC |
| --- | --- | --- |
| RISK_SAFE | "DC 계좌는 위험자산을 적립금의 70% 까지 보유할 수 있습니다. 채권형 등 안전자산으로 인정되는 ETF 는 직접 '안전' 으로 바꿔 주세요." | US-07-AC3 |
| RISK_RATIO | "위험자산 비중 = 위험 종목 평가금액 합계 ÷ 총 적립금 (평가금액 합계 + 현금)" | US-08-AC4 |
| EVAL_OVERRIDE | "채권 · 예금은 삼성증권 '계좌잔고 > 퇴직연금' 화면의 평가금액과 매입원금을 그대로 넣으세요. 채권은 현재가 (액면 10,000원당 시세) 를 넣으면 평가금액 = 수량 × 현재가 ÷ 10,000 으로 계산합니다. 'MY 자산' · '종합잔고' 화면의 채권 평가금액은 시장가격과 다를 수 있습니다. ETF · 주식은 입력할 수 없습니다." | R2 B, R2-1, R4 B, R10 B |
| CASH_EQUIV | "현금성자산 (RP · MMW 등) 은 종목으로 넣지 말고 예수금에 더해 주세요." | R5 |

## 3. 화면

### HoldingsPage (현황) — US-06, US-08

| 구성 | props | 상호작용 |
| --- | --- | --- |
| SnapshotHeader | taken_at, source, history (이전 스냅샷: 시각 · 출처 · 총 적립금) | "이전 스냅샷" 펼치기 (목록만, BR-HIST-03) |
| EmptyState | — | 스냅샷 없을 때만. 버튼: 잔고 수집 (U2 이후 활성, 그 전에는 숨김) · 직접 입력 · CSV 업로드 (US-06-AC4) |
| HoldingsTable | rows (종목명 · 코드 · 수량 · 평균 매입가 · 현재가 · 평가금액 · 평가손익 · 수익률 · 비중 · 자산군 · 위험/안전) + 현금 행 + 총 적립금 | 읽기 전용. 자산군 · 위험/안전 칸 옆 "분류 변경" 링크 → ClassificationPage (Q10 B) |
| AssetClassTable | asset_class_rows | 읽기 전용 (US-08-AC1) |
| RiskSummaryCard | risk_ratio, limit 70%, exceeded, excess_ratio | 초과면 경고 색 + "위험자산 한도 초과 (n.nn%p)" (US-08-AC2), HelpTooltip RISK_RATIO |

### ManualEntryPage (직접 입력) — US-04

| 구성 | props · state | 폼 검증 |
| --- | --- | --- |
| HoldingRowEditor | 종목코드, 종목명, 종류 (선택: ETF · 주식 · 채권 · 예금), 수량, 평균 매입가 (선택), 현재가 (채권 · 예금은 선택), 평가금액 · 매입금액 (채권 · 예금일 때만 입력 가능. 평가금액은 예금 필수, 채권은 현재가가 없으면 필수. HelpTooltip EVAL_OVERRIDE) | 종류를 바꾸면 평가금액 · 매입금액 칸 활성 · 비활성. **최종 검증은 서버 (BR-IN)** |
| 행 추가 · 삭제 | rows (state) | htmx 로 행 조각 추가 · 제거 |
| CashInput | cash | 필수 (BR-IN-08), HelpTooltip CASH_EQUIV |
| 저장 | — | `POST /snapshot/manual` → 위반이면 같은 화면에 ViolationList + 오류 칸 표시 (입력값 유지), 성공이면 현황으로 이동 |

### CsvUploadPage (CSV) — US-05

| 구성 | props · state | 상호작용 |
| --- | --- | --- |
| CsvUploadForm | — | "견본 내려받기" `GET /snapshot/csv/template` (US-05-AC1), 파일 선택 · "업로드" `POST /snapshot/csv` |
| CsvPreviewTable | preview_id, rows (제외 행 표시), cash, violations | 위반 행 강조 (US-05-AC3) |
| 확인 버튼 | violations 가 비었을 때만 활성 | `POST /snapshot/csv/{preview_id}/confirm` → 현황으로 이동 (US-05-AC2) |

### ClassificationPage (종목 분류) — US-07 (Q10 B)

| 구성 | props · state | 상호작용 |
| --- | --- | --- |
| ClassificationTable | 대상 종목 (BR-CL-09): 종목명 · 코드 · 종류 · 자산군 · 위험/안전 · "기본값" 표시 | 행마다 자산군 선택 (현금 제외) · 위험/안전 선택 · "저장" · "기본값으로" |
| ClassificationRowForm | code, asset_class_id, risk | 자산군을 바꾸면 위험 · 안전 선택이 그 자산군의 기본값으로 바뀜 (BR-CL-10, 저장 전 화면에서). `POST /classifications/{code}` (저장), `POST /classifications/{code}/reset` (기본값으로) → 해당 행만 htmx 로 갱신 |
| HelpTooltip | RISK_SAFE | 위험/안전 열 머리글 옆 (US-07-AC3) |
| AssetClassManager | 자산군 목록 (기본 · 사용자, 각 기본 위험 · 안전) | 추가 `POST /asset-classes` (이름 + 기본 위험 · 안전), 삭제 `POST /asset-classes/{id}/delete` (BR-CL-06 · 07 위반 시 메시지) |

## 4. 엔드포인트 (U1)

| 메서드 · 경로 | 화면 · 부품 | 서비스 메서드 | 응답 |
| --- | --- | --- | --- |
| `GET /` | HoldingsPage | C8 `current_view`, 스냅샷 이력 목록 | 전체 페이지 |
| `GET /snapshot/manual` | ManualEntryPage | C7 `prefill` | 전체 페이지 |
| `POST /snapshot/manual` | 저장 | C7 `save_manual` | 성공: 현황으로 이동 / 위반: 폼 다시 표시 |
| `GET /snapshot/csv` | CsvUploadPage | — | 전체 페이지 |
| `GET /snapshot/csv/template` | 견본 | C7 `csv_template` | CSV 파일 |
| `POST /snapshot/csv` | 업로드 | C7 `parse_csv` | 미리보기 조각 |
| `POST /snapshot/csv/{preview_id}/confirm` | 확인 | C7 `save_csv` | 성공: 현황으로 이동 / 위반: 미리보기 |
| `GET /classifications` | ClassificationPage | C8 분류 목록 (추가 메서드 `list_classifications`) | 전체 페이지 |
| `POST /classifications/{code}` | 행 저장 | C8 `update_classification` | 행 조각 |
| `POST /classifications/{code}/reset` | 기본값으로 | C8 `reset_classification` (추가) | 행 조각 |
| `POST /asset-classes` · `POST /asset-classes/{id}/delete` | 자산군 관리 | C8 `add_asset_class` · `delete_asset_class` (추가) | 목록 조각 |
| `GET /jobs/{id}` | JobStatusPanel | C5 `get` | 상태 조각 |

- C8 에 추가된 메서드 (`list_classifications`, `reset_classification`, `add_asset_class`, `delete_asset_class`) 는 Q5 A · Q10 B 에서 나온 것으로, Application Design 의 C8 책임 ("종목 분류 수정 · 저장") 범위 안
