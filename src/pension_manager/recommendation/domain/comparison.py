"""현재 보유 ↔ 목표 비교 (BR-CMP-01 ~ 04) — 정기예금을 뺀 운용 부분 기준.

비율은 0 ~ 1 Decimal (U1 표시 필터 pct · pp 를 그대로 씀).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from pension_manager.core.domain.analyzer import operating_base
from pension_manager.core.domain.models import Kind, Snapshot

from .catalog import standard_code

HUNDRED = Decimal(100)


@dataclass(frozen=True)
class CompareRow:
    code: str
    name: str
    current_ratio: Decimal
    target_ratio: Decimal

    @property
    def diff_ratio(self) -> Decimal:
        """차이 = 목표 − 현재 (BR-CMP-02)."""
        return self.target_ratio - self.current_ratio


@dataclass(frozen=True)
class OperatingComparison:
    base_amount: int
    excluded_deposit_amount: int
    rows: tuple[CompareRow, ...]
    cash_row: CompareRow
    snapshot_taken_at: datetime

    def row(self, code: str) -> CompareRow | None:
        return next((r for r in self.rows if r.code == code), None)


def operating_compare(
    snapshot: Snapshot | None,
    targets: Sequence[tuple[str, str, Decimal]],
    cash_weight_pct: Decimal,
) -> OperatingComparison | None:
    """targets = (표준 코드, 종목명, 목표 비중 %). 스냅샷이 없으면 None (BR-CMP-03)."""
    if snapshot is None:
        return None
    base, deposit = operating_base(snapshot)

    def ratio(amount: int) -> Decimal:
        return Decimal(0) if base <= 0 else Decimal(amount) / Decimal(base)

    current: dict[str, tuple[str, Decimal]] = {}
    for h in snapshot.holdings:
        if h.kind is Kind.DEPOSIT:
            continue
        code = standard_code(h.code)
        prev = current.get(code, (h.name, Decimal(0)))[1]
        current[code] = (h.name, prev + ratio(h.eval_amount))

    rows: list[CompareRow] = []
    seen: set[str] = set()
    for code, name, pct in targets:
        rows.append(CompareRow(code, name, current.get(code, (name, Decimal(0)))[1], pct / HUNDRED))
        seen.add(code)
    for code, (name, cur) in current.items():
        if code not in seen:
            rows.append(CompareRow(code, name, cur, Decimal(0)))
    cash_row = CompareRow("CASH", "현금", ratio(snapshot.cash), cash_weight_pct / HUNDRED)
    return OperatingComparison(base, deposit, tuple(rows), cash_row, snapshot.taken_at)
