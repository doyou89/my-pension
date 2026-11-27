"""현황 계산 (C2) — BR-CALC-01 ~ 09, BR-RISK-01 ~ 04.

정밀 값 (int 원 · Decimal 비율) 으로 계산하고 반올림은 표시 때만 한다 (BR-CALC-09).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from decimal import Decimal

from .classification import cash_class, effective_classification
from .models import (
    RISK_LIMIT_RATIO,
    AssetClass,
    AssetClassRow,
    Classification,
    HoldingRow,
    HoldingsView,
    Kind,
    Risk,
    RiskSummary,
    Snapshot,
    WeightDiff,
)


def _ratio(part: int, total: int) -> Decimal | None:
    """BR-CALC-06 · 08: 총 적립금 0 이면 비중 없음."""
    return None if total == 0 else Decimal(part) / Decimal(total)


def analyze(
    snapshot: Snapshot,
    saved: Mapping[str, Classification],
    asset_classes: Iterable[AssetClass],
) -> HoldingsView:
    classes = sorted(asset_classes, key=lambda ac: ac.sort_order)
    total = snapshot.total  # BR-CALC-05

    rows: list[HoldingRow] = []
    for h in snapshot.holdings:
        eval_amount = h.eval_amount
        rows.append(
            HoldingRow(
                holding=h,
                eval_amount=eval_amount,
                cost=h.cost,
                pnl=h.pnl,
                return_ratio=h.return_ratio,
                weight_ratio=_ratio(eval_amount, total),
                classification=effective_classification(h.code, h.kind, saved, classes),
            )
        )

    # BR-CALC-07: 자산군별 합계 (현금은 "현금" 자산군)
    sums: dict[int, int] = {}
    for row in rows:
        ac_id = row.classification.asset_class.id
        sums[ac_id] = sums.get(ac_id, 0) + row.eval_amount
    cash_ac = cash_class(classes)
    if snapshot.cash:
        sums[cash_ac.id] = sums.get(cash_ac.id, 0) + snapshot.cash
    class_rows = tuple(
        AssetClassRow(asset_class=ac, eval_amount=sums[ac.id], weight_ratio=_ratio(sums[ac.id], total))
        for ac in classes
        if ac.id in sums
    )

    # BR-RISK-01 ~ 04
    risk_amount = sum(r.eval_amount for r in rows if r.classification.risk is Risk.RISK)
    risk_ratio = _ratio(risk_amount, total)
    exceeded = risk_ratio is not None and risk_ratio > RISK_LIMIT_RATIO
    risk = RiskSummary(
        risk_amount=risk_amount,
        risk_ratio=risk_ratio,
        limit_ratio=RISK_LIMIT_RATIO,
        exceeded=exceeded,
        excess_ratio=(risk_ratio - RISK_LIMIT_RATIO) if exceeded and risk_ratio is not None else None,
    )

    return HoldingsView(
        snapshot=snapshot,
        rows=tuple(rows),
        cash=snapshot.cash,
        cash_ratio=_ratio(snapshot.cash, total),
        total=total,
        asset_class_rows=class_rows,
        risk=risk,
    )


def operating_base(snapshot: Snapshot) -> tuple[int, int]:
    """운용 기준 금액 (U3 BR-CMP-01, U4 공통): (총 적립금 − 정기예금 평가금액 합, 정기예금 합).

    목표 포트폴리오의 100% 는 정기예금을 뺀 운용 부분 (ETF · 국채 · 현금) 기준.
    """
    deposit = sum(h.eval_amount for h in snapshot.holdings if h.kind is Kind.DEPOSIT)
    return snapshot.total - deposit, deposit


def compare_to_target(
    view: HoldingsView, target_ratios: Mapping[str, Decimal], cash_target_ratio: Decimal
) -> list[WeightDiff]:
    """현재 비중과 목표 비중의 차이 (U3 추천 비교, US-11-AC2). 현금은 code "CASH"."""
    current = {r.holding.code: (r.weight_ratio or Decimal(0)) for r in view.rows}
    codes = list(dict.fromkeys([*current.keys(), *target_ratios.keys()]))
    diffs = [
        WeightDiff(
            code=c, current_ratio=current.get(c, Decimal(0)), target_ratio=target_ratios.get(c, Decimal(0))
        )
        for c in codes
    ]
    diffs.append(
        WeightDiff(code="CASH", current_ratio=view.cash_ratio or Decimal(0), target_ratio=cash_target_ratio)
    )
    return diffs
