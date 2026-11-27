"""U2 도메인 모델 (KLC-05) — 화면에서 읽은 값 · 실패 원인.

근거: aidlc-docs/construction/collection/functional-design/domain-entities.md 2 ~ 5절,
nfr-design logical-components.md 4절 (브라우저 실행 실패 2종 추가).
계좌번호는 다루지 않음 — account_label 은 계좌유형만 (KNP-08).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pension_manager.core.domain.models import Holding, Money


class ProductType(StrEnum):
    ETF = "ETF"
    BOND = "BOND"
    DEPOSIT = "DEPOSIT"
    CASH_EQUIVALENT = "CASH_EQUIVALENT"  # 종목이 아니라 예수금에 더함


@dataclass(frozen=True)
class RawProduct:
    """상품 표의 2줄 = 상품 1개 (BR-READ-01)."""

    name: str
    code: str
    quantity: int
    cost: Money
    eval_amount: Money
    return_rate: Decimal | None  # 단순수익률 (비율, 예: -0.0667)
    pnl: Money | None


@dataclass(frozen=True)
class RawBalance:
    account_label: str
    products: tuple[RawProduct, ...]
    cash_equivalent_total: Money
    total_eval: Money
    cash_balance: Money
    read_at: datetime


@dataclass(frozen=True)
class ColumnNames:
    """화면 글자 설정 중 해석에 쓰는 부분. 값은 어댑터의 selectors 모듈 한 곳에서 옴 (KNP-10 · 11).

    기본값을 두지 않음 — 도메인은 삼성증권 화면 글자를 모름.
    """

    product_name: str
    quantity: str
    cost: str
    eval_amount: str
    return_rate: str
    pnl: str
    summary_cash_equivalent: str
    summary_total: str
    cash_currency: str
    cash_balance: str
    krw_marks: tuple[str, ...]
    empty_text: str
    dc_account_mark: str
    cash_equivalent_mark: str
    cash_equivalent_code: str


@dataclass(frozen=True)
class CollectedSnapshot:
    """변환 결과 — U1 스냅샷 입력으로 넘길 값."""

    holdings: tuple[Holding, ...]
    cash: Money
    taken_at: datetime
    counts: dict[str, int] = field(default_factory=dict)  # 종류별 상품 수 (로그용, 금액 없음)


# 실패 원인 → 화면 문구 (domain-entities 5절). {field} · {name} · {code} 는 실패마다 채움
FAILURE_MESSAGES: dict[str, str] = {
    "NO_BROWSER": "Edge 를 찾지 못했습니다 — 직접 입력 · CSV 를 쓰세요",
    "BROWSER_START_FAILED": "수집용 브라우저를 열지 못했습니다",
    "LOGIN_TIMEOUT": "로그인이 완료되지 않아 수집을 취소했습니다",
    "BROWSER_CLOSED": "로그인이 완료되지 않아 수집을 취소했습니다",
    "NO_DC_ACCOUNT": "퇴직연금(DC) 계좌를 찾지 못했습니다",
    "MULTIPLE_DC_ACCOUNTS": "퇴직연금(DC) 계좌가 여러 개라 고를 수 없습니다",
    "READ_FAILED": "{field} 항목을 읽지 못했습니다",
    "UNKNOWN_PRODUCT": "알 수 없는 상품 종류: {name} ({code})",
    "TOTAL_MISMATCH": "총 평가금액이 상품 합계와 맞지 않습니다",
    "INVALID": "수집한 잔고가 입력 규칙에 맞지 않습니다",
}
# 화면에서 진행 문구로만 쓰는 것 (실패 아님, BR-LOGIN-04)
NOT_LOGGED_IN_MESSAGE = "삼성증권 로그인이 확인되지 않았습니다. 로그인한 뒤 다시 누르세요"


class CollectFailure(Exception):
    """수집 실패 — 어떤 원인이든 저장하지 않음 (US-02-AC2)."""

    def __init__(
        self,
        code: str,
        *,
        field: str = "",
        selector: str = "",
        found_headers: tuple[str, ...] = (),
        name: str = "",
        product_code: str = "",
        detail: str = "",
        hint: str = "",
    ) -> None:
        self.code = code
        self.field = field
        self.selector = selector
        self.found_headers = found_headers
        self.product_code = product_code
        self.hint = hint
        template = FAILURE_MESSAGES.get(code, code)
        self.message = template.format(field=field, name=name, code=product_code)
        if detail:
            self.message = f"{self.message} — {detail}"
        super().__init__(self.message)
