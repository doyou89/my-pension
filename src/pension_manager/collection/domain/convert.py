"""종류 판정 · 변환 · 합계 확인 (순수 함수) — RawBalance → U1 Holding · 예수금.

근거: domain-entities 3 · 4절, BR-READ-04 ~ 07, BR-SAVE-01.
"""

from __future__ import annotations

import re
from collections import Counter
from decimal import Decimal

from pension_manager.core.domain.models import Holding, Kind, round_won

from .models import CollectedSnapshot, CollectFailure, ColumnNames, ProductType, RawBalance, RawProduct

_ETF = re.compile(r"^A[0-9A-Z]{6}$")
_BOND = re.compile(r"^KR[0-9A-Z]{10}$")
_DEPOSIT = re.compile(r"^\d{6}$")


def classify(product: RawProduct, cols: ColumnNames) -> ProductType:
    """상품코드 모양으로 종류 판정 (BR-READ-04). 맞지 않으면 UNKNOWN_PRODUCT (Q5 A)."""
    code = product.code
    if code == cols.cash_equivalent_code or cols.cash_equivalent_mark in product.name:
        return ProductType.CASH_EQUIVALENT
    if _ETF.fullmatch(code):
        return ProductType.ETF
    if _BOND.fullmatch(code):
        return ProductType.BOND
    if _DEPOSIT.fullmatch(code):
        return ProductType.DEPOSIT
    raise CollectFailure("UNKNOWN_PRODUCT", name=product.name, product_code=code)


def to_holding(product: RawProduct, kind: ProductType) -> Holding:
    reported = {
        "reported_eval_amount": product.eval_amount,
        "reported_pnl": product.pnl,
        "reported_return": product.return_rate,
    }
    if kind is ProductType.ETF:
        # BR-READ-05: 화면에 현재가 · 평균 매입가 열이 없어 평가금액 · 매입원금 ÷ 수량 (원 단위 0.5 올림)
        qty = Decimal(product.quantity)
        return Holding(
            code=product.code,
            name=product.name,
            kind=Kind.ETF,
            quantity=product.quantity,
            price=round_won(Decimal(product.eval_amount) / qty),
            avg_price=round_won(Decimal(product.cost) / qty),
            **reported,
        )
    # BR-READ-06: 채권 · 예금은 화면 금액을 그대로
    return Holding(
        code=product.code,
        name=product.name,
        kind=Kind.BOND if kind is ProductType.BOND else Kind.DEPOSIT,
        quantity=product.quantity,
        eval_amount_override=product.eval_amount,
        cost_override=product.cost,
        **reported,
    )


def check_totals(balance: RawBalance, cash_equivalent_sum: int) -> None:
    """BR-SAVE-01: ① 상품 평가금액 합 = 총 평가금액 ② 현금성 상품 합 = 요약 "현금성자산"."""
    if sum(p.eval_amount for p in balance.products) != balance.total_eval:
        raise CollectFailure("TOTAL_MISMATCH")
    if cash_equivalent_sum != balance.cash_equivalent_total:
        raise CollectFailure("TOTAL_MISMATCH")


def to_snapshot(balance: RawBalance, cols: ColumnNames) -> CollectedSnapshot:
    holdings: list[Holding] = []
    counts: Counter[str] = Counter()
    cash_equivalent_sum = 0
    for product in balance.products:
        kind = classify(product, cols)
        counts[kind.value] += 1
        if kind is ProductType.CASH_EQUIVALENT:
            cash_equivalent_sum += product.eval_amount
            continue
        if product.quantity <= 0:
            # 수량이 없으면 단가를 구할 수 없음 → 조용히 빼지 않고 실패 (합계가 달라질 수 있음)
            raise CollectFailure("READ_FAILED", field=cols.quantity)
        holdings.append(to_holding(product, kind))
    check_totals(balance, cash_equivalent_sum)
    return CollectedSnapshot(
        holdings=tuple(holdings),
        cash=cash_equivalent_sum + balance.cash_balance,
        taken_at=balance.read_at,
        counts=dict(counts),
    )
