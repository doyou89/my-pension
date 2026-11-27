# Unit ↔ 스토리 매핑 (Unit of Work Story Map)

- 근거: [stories.md](../user-stories/stories.md), [unit-of-work.md](unit-of-work.md), [components.md](components.md) "스토리 ↔ 컴포넌트"

## 스토리 → Unit

| 스토리 | 제목 | 우선순위 | 주 Unit | 함께 쓰는 Unit (기반) |
| --- | --- | --- | --- | --- |
| US-01 | 로그인 후 잔고 자동 수집 | Must | U2 collection | U1 (스냅샷 저장 · 작업), U3 (매수 가능 목록 저장) |
| US-02 | 수집 실패 알림 · 대체 안내 | Must | U2 collection | U1 (직접 입력 · CSV 화면으로 이동) |
| US-03 | 수집 화면 변경 대응 | Should | U2 collection | — |
| US-04 | 잔고 직접 입력 · 수정 | Must | U1 core | — |
| US-05 | CSV 업로드 | Should | U1 core | — |
| US-06 | 종목별 현황 보기 | Must | U1 core | — |
| US-07 | 자산군 · 위험/안전 구분 지정 | Must | U1 core | — |
| US-08 | 자산군 비중 · 위험자산 한도 보기 | Must | U1 core | — |
| US-09 | LLM API 키 · 제공자 · 모델 설정 | Must | U3 recommendation | U1 (설정 · 마스킹) |
| US-10 | 추천 조건 입력 · 추천 요청 | Must | U3 recommendation | U1 (C3 조건 검증, 작업) |
| US-11 | 추천안 보기 | Must | U3 recommendation | U1 (C2 비교) |
| US-12 | 매수 가능 종목 검증 · 규칙 위반 재요청 | Must | U3 recommendation | U1 (C3 검증) |
| US-13 | 추천안 수정 · 확정 | Must | U3 recommendation | U1 (C3 검증) |
| US-14 | LLM 을 쓸 수 없을 때 | Must | U3 recommendation | U1 (작업 시간 제한) |
| US-15 | 매도 · 매수 수량 계산 | Must | U4 rebalance | U1 (스냅샷), U3 (확정 포트폴리오) |
| US-16 | 현금 범위 · 위험자산 한도 제약 | Must | U4 rebalance | — |
| US-17 | 실행 순서 · 참고용 안내 | Must | U4 rebalance | — |

- 배정 결과: 17 / 17 스토리가 주 Unit 1개에 배정 (배정 안 된 스토리 없음)

## Unit → 스토리

| 순서 | Unit | 스토리 | Must | Should | AC 수 |
| --- | --- | --- | --- | --- | --- |
| 1 | U1 core | US-04, US-05, US-06, US-07, US-08 | 4 | 1 (US-05) | 18 |
| 2 | U3 recommendation | US-09, US-10, US-11, US-12, US-13, US-14 | 6 | 0 | 30 |
| 3 | U4 rebalance | US-15, US-16, US-17 | 3 | 0 | 17 |
| 4 | U2 collection | US-01, US-02, US-03 | 2 | 1 (US-03) | 13 |
| | 합계 | 17 | 15 | 2 | 78 |

- AC 수 합계 78 = stories.md 의 AC 행 수 (스크립트로 확인. 2026-11-26 US-15-AC10 추가, 2026-11-27 CR-1 로 US-09-AC4 ~ AC6 추가 반영 — Unit 배정은 그대로 U3)

## Unit 별 FR · NFR

| Unit | FR | NFR |
| --- | --- | --- |
| U1 core | FR-2.1 ~ 2.3, FR-3.1 ~ 3.6 | NFR-1, NFR-2, NFR-8 (현황 계산 결정성), NFR-9, NFR-10, NFR-12 (설정 · 마스킹 기반) |
| U3 recommendation | FR-4.1 ~ 4.13 | NFR-3 (LLM 미전송), NFR-5a, NFR-8 (참고용 문구), NFR-9, NFR-12 |
| U4 rebalance | FR-5.1 ~ 5.10 | NFR-5, NFR-8, NFR-9 |
| U2 collection | FR-1.1 ~ 1.6 | NFR-3 (로그인 정보 미저장), NFR-4, NFR-6, NFR-7 |
| 공통 (NFR Requirements 에서 확정) | — | NFR-11 기술 스택 |
