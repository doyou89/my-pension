"""매매 계획 계산 (C4 · PLC-01) — 순수 함수 `plan(PlanInput)` (PNP-01).

FD business-logic-model F2 의 10단계: 기준 → 대상 줄 → 가격 · 단위 → 목표 금액 → 매도 → 매수
→ 현금 범위 → 70% 맞춤 → 실행 순서 → 결과. 금액은 Decimal, 원 단위 반올림은 결과 금액에서만 (PNP-02).
계산할 수 없는 경우는 예외 대신 PlanUnavailable · SKIP · 경고로 돌려줌 (PNP-04).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from pension_manager.core.domain.analyzer import operating_base
from pension_manager.core.domain.classification import effective_classification
from pension_manager.core.domain.formatting import KST
from pension_manager.core.domain.models import Holding, Kind, Risk
from pension_manager.recommendation.domain.catalog import standard_code

from .constants import (
    ALLOCATE_ROUNDS_PER_ITEM,
    BOND_LOT_FACE,
    BOND_PRICE_BASE,
    HUNDRED,
    LIMIT_ADJUST_MAX_STEPS,
    RISK_LIMIT,
    SHARE_LOT,
)
from .models import (
    Action,
    PlanInput,
    PlanLine,
    PlanUnavailable,
    PlanWarning,
    PriceSource,
    RebalancePlan,
    UnavailableReason,
    Unit,
    WarningCode,
)


def money(value: Decimal) -> int:
    """원 단위 반올림 (0.5 올림)."""
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def floor_int(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_FLOOR))


def qty_text(qty: int, unit: Unit) -> str:
    """BR-PMSG-04: 20주 · 액면 500,000원."""
    return f"{qty:,}주" if unit is Unit.SHARE else f"액면 {qty:,}원"


@dataclass
class _Row:
    """계산 중인 종목 1줄 (내부용, 바뀌는 값)."""

    order: int
    code: str
    name: str
    kind: Kind
    risk: Risk
    target_weight: Decimal
    holding: Holding | None
    unit: Unit
    lot_size: int
    price: Decimal | None = None  # 가격 기준 수량당 가격
    price_base: int = 1  # 가격 기준 수량 (국채 10,000, UNIT_VALUE 는 1)
    price_source: PriceSource | None = None
    price_date: date | None = None
    target_value: Decimal = Decimal(0)
    cur_qty: int = 0
    cur_value: Decimal = Decimal(0)
    sell_qty: int = 0
    sell_all: bool = False
    buy_wanted: int = 0  # 단위 수
    buy_lots: int = 0
    now_lots: int = 0
    extra_sell_lots: int = 0
    skip: bool = False
    needs_price: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def lot_value(self) -> Decimal:
        assert self.price is not None
        return Decimal(self.lot_size) * self.price / Decimal(self.price_base)

    def value_of(self, qty: int) -> Decimal:
        assert self.price is not None
        return Decimal(qty) * self.price / Decimal(self.price_base)

    @property
    def sell_amount(self) -> Decimal:
        if self.sell_all:
            return self.cur_value
        return self.value_of(self.sell_qty) if self.sell_qty else Decimal(0)

    @property
    def buy_qty(self) -> int:
        return self.buy_lots * self.lot_size

    @property
    def buy_amount(self) -> Decimal:
        return self.value_of(self.buy_qty) if self.buy_lots else Decimal(0)

    @property
    def post_value(self) -> Decimal:
        return self.cur_value - self.sell_amount + self.buy_amount


def _unit_of(kind: Kind) -> tuple[Unit, int]:
    return (Unit.FACE_WON, BOND_LOT_FACE) if kind is Kind.BOND else (Unit.SHARE, SHARE_LOT)


def _rows(inp: PlanInput) -> list[_Row]:
    """대상 줄 (BR-PL-04 · 06): 목표 순서 → 목표에 없는 보유 종목 (코드 순). 정기예금은 따로."""
    assert inp.snapshot is not None and inp.target is not None
    held: dict[str, Holding] = {}
    for h in inp.snapshot.holdings:
        if h.kind is not Kind.DEPOSIT:
            held.setdefault(standard_code(h.code), h)
    rows: list[_Row] = []
    seen: set[str] = set()
    for line in inp.target.lines:
        code = standard_code(line.code)
        if code in seen:
            continue
        seen.add(code)
        h = held.get(code)
        kind = line.kind or (h.kind if h else Kind.ETF)
        unit, lot = _unit_of(kind)
        rows.append(_Row(len(rows), code, line.name, kind, line.risk, line.weight_pct, h, unit, lot))
    classes = list(inp.asset_classes)
    for code in sorted(c for c in held if c not in seen):
        h = held[code]
        risk = effective_classification(h.code, h.kind, inp.saved, classes).risk if classes else Risk.RISK
        unit, lot = _unit_of(h.kind)
        rows.append(_Row(len(rows), code, h.name, h.kind, risk, Decimal(0), h, unit, lot))
    return rows


def _price(row: _Row, inp: PlanInput, warnings: list[PlanWarning]) -> None:
    """BR-PRC-01 ~ 03 + BR-PFB-04 (매수 가능 확인은 매수가 필요할 때 _buys 에서)."""
    h = row.holding
    if h is not None:
        row.cur_qty = h.quantity
        row.cur_value = Decimal(h.eval_amount)
        if h.price is not None and h.price > 0:
            row.price, row.price_base, row.price_source = Decimal(h.price), h.price_unit, PriceSource.SNAPSHOT
        else:  # 평가금액만 있는 채권: 1단위 가치 (BR-CALC-04)
            row.price, row.price_base, row.price_source = h.unit_value, 1, PriceSource.UNIT_VALUE
        return
    row.needs_price = True
    cat = inp.catalog.get(row.code)
    base = BOND_PRICE_BASE if row.kind is Kind.BOND else 1
    if row.code in inp.overrides:
        row.price, row.price_base, row.price_source = (
            Decimal(inp.overrides[row.code]),
            base,
            PriceSource.MANUAL,
        )
    elif cat is not None and cat.close_price:
        row.price, row.price_base, row.price_source = Decimal(cat.close_price), base, PriceSource.CATALOG
        row.price_date = cat.price_date


def _tradable(row: _Row, inp: PlanInput) -> bool:
    cat = inp.catalog.get(row.code)
    return cat is not None and cat.tradable


def allocate(
    wanted: Sequence[int],
    lot_values: Sequence[Decimal],
    gaps: Sequence[Decimal],
    budget: Decimal,
) -> list[int]:
    """BR-CASH-02 · BR-ORD-02 (PNP-05): 예산 안에서 단위 수 배분.

    모자라면 같은 비율로 줄이고 (내림), 남는 돈으로 "남은 차이가 큰 종목" 부터 1단위씩 (같으면 앞 순서).
    """
    total = sum((w * v for w, v in zip(wanted, lot_values, strict=True)), Decimal(0))
    if total <= budget:
        return list(wanted)
    if budget <= 0 or total <= 0:
        return [0] * len(wanted)
    ratio = budget / total
    lots = [min(w, floor_int(Decimal(w) * ratio)) for w in wanted]
    spent = sum((n * v for n, v in zip(lots, lot_values, strict=True)), Decimal(0))
    for _ in range(len(wanted) * ALLOCATE_ROUNDS_PER_ITEM + 1):
        best = None
        for i, (n, w, v) in enumerate(zip(lots, wanted, lot_values, strict=True)):
            if n < w and spent + v <= budget:
                remaining_gap = gaps[i] - n * v
                if best is None or remaining_gap > best[0]:
                    best = (remaining_gap, i)
        if best is None:
            break
        lots[best[1]] += 1
        spent += lot_values[best[1]]
    return lots


def _limit_adjust(rows: list[_Row], account_total: Decimal, warnings: list[PlanWarning]) -> Decimal | None:
    """BR-LIM-02 ~ 04 (Q5 A): 계좌 전체 위험자산 > 70% 면 위험 종목을 1단위씩 더 매도.

    매수하지 않는 위험 종목 중 (계획 후 − 목표) 가 가장 큰 종목 (같으면 앞 순서). 반환: 맞춘 뒤 초과 금액
    (0 이하면 통과). 초과는 내림 계산에서만 생기므로 반복은 위험 종목의 남은 단위 몇 개 안에서 끝남.
    """

    def risk_total() -> Decimal:
        return sum((r.post_value for r in rows if r.risk is Risk.RISK), Decimal(0))

    excess = risk_total() - RISK_LIMIT * account_total
    for _ in range(LIMIT_ADJUST_MAX_STEPS):
        if excess <= 0:
            break
        best: tuple[Decimal, _Row] | None = None
        for r in rows:
            if r.risk is not Risk.RISK or r.buy_lots or r.sell_all or r.skip or r.price is None:
                continue
            if r.cur_qty - r.sell_qty < r.lot_size:
                continue
            over = r.post_value - r.target_value
            if best is None or over > best[0]:
                best = (over, r)
        if best is None:
            return excess
        r = best[1]
        before = r.post_value
        r.sell_qty += r.lot_size
        r.extra_sell_lots += 1
        excess -= before - r.post_value
    return excess


def _warn(warnings: list[PlanWarning], code: WarningCode, message: str) -> None:
    if not any(w.code is code for w in warnings):
        warnings.append(PlanWarning(code, message))


def plan(inp: PlanInput) -> RebalancePlan | PlanUnavailable:
    # 1. 입력 · 기준 (BR-PL-01 · 02)
    if inp.target is None:
        return PlanUnavailable(UnavailableReason.NO_TARGET, "먼저 목표 포트폴리오를 확정하세요")
    if inp.snapshot is None:
        return PlanUnavailable(UnavailableReason.NO_SNAPSHOT, "먼저 잔고를 입력하세요")
    snap, target = inp.snapshot, inp.target
    base_int, deposit_total = operating_base(snap)
    if base_int <= 0:
        return PlanUnavailable(UnavailableReason.NO_OPERATING_ASSETS, "매매할 운용 자산이 없습니다")
    base = Decimal(base_int)
    warnings: list[PlanWarning] = []

    # 2 ~ 4. 대상 줄 · 가격 · 목표 금액
    rows = _rows(inp)
    for r in rows:
        _price(r, inp, warnings)
        r.target_value = base * r.target_weight / HUNDRED

    # 5. 매도 (BR-QTY-02 · 06)
    for r in rows:
        if r.cur_value <= r.target_value or r.cur_qty == 0:
            continue
        if r.target_weight == 0:
            r.sell_all, r.sell_qty = True, r.cur_qty
            continue
        lots = floor_int((r.cur_value - r.target_value) / r.lot_value)
        r.sell_qty = min(lots * r.lot_size, r.cur_qty)

    # 6. 매수 (BR-QTY-03, BR-PRC-03, BR-PFB-04)
    for r in rows:
        if r.cur_value >= r.target_value:
            continue
        if not _tradable(r, inp):
            r.skip = True
            r.notes.append("매수 불가 종목: 목표 포트폴리오를 다시 확정하세요")
            _warn(
                warnings,
                WarningCode.NOT_TRADABLE,
                "매수할 수 없는 목표 종목이 있습니다 — 목표 포트폴리오를 다시 확정하세요",
            )
            continue
        if r.price is None:
            r.skip = True
            r.notes.append("가격을 입력하세요")
            _warn(warnings, WarningCode.PRICE_NEEDED, "가격이 없는 새 종목은 가격을 입력해야 계산합니다")
            continue
        r.buy_wanted = floor_int((r.target_value - r.cur_value) / r.lot_value)

    # 7. 현금 범위 (BR-CASH-01 ~ 03)
    cash = Decimal(snap.cash)
    buyers = [r for r in rows if r.buy_wanted > 0]
    available = cash + sum((r.sell_amount for r in rows), Decimal(0))
    lots = allocate(
        [r.buy_wanted for r in buyers],
        [r.lot_value for r in buyers],
        [r.target_value - r.cur_value for r in buyers],
        available,
    )
    for r, n in zip(buyers, lots, strict=True):
        r.buy_lots = n
        if n < r.buy_wanted:
            short = qty_text((r.buy_wanted - n) * r.lot_size, r.unit)
            r.notes.append(f"가용 현금 부족으로 {r.name} 을(를) 목표보다 {short} 적게 매수")
            _warn(
                warnings, WarningCode.CASH_SHORT, "가용 현금이 모자라 목표보다 적게 매수하는 종목이 있습니다"
            )

    # 8. 70% 맞춤 (BR-LIM-01 ~ 04) — 계좌 전체 = 운용 기준 + 정기예금 (계획 전후 같음)
    account_total = base + Decimal(deposit_total)
    excess = _limit_adjust(rows, account_total, warnings)
    risk_post = sum((r.post_value for r in rows if r.risk is Risk.RISK), Decimal(0))
    if excess is not None and excess > 0:
        ratio = risk_post / account_total
        return PlanUnavailable(
            UnavailableReason.RISK_LIMIT,
            f"계획 후 위험자산 {ratio * HUNDRED:.2f}% > 70% — 목표 포트폴리오를 다시 확정하세요",
            ratio,
        )
    for r in rows:
        if r.extra_sell_lots:
            r.notes.append(f"70% 한도를 위해 {qty_text(r.extra_sell_lots * r.lot_size, r.unit)} 더 매도")
            _warn(
                warnings, WarningCode.LIMIT_ADJUSTED, "위험자산 70% 한도를 맞추려고 위험 종목을 더 매도합니다"
            )

    # 9. 실행 순서: 지금 현금으로 살 분량 (BR-ORD-02)
    buyers = [r for r in rows if r.buy_lots > 0]
    now = allocate(
        [r.buy_lots for r in buyers],
        [r.lot_value for r in buyers],
        [r.target_value - r.cur_value for r in buyers],
        cash,
    )
    for r, n in zip(buyers, now, strict=True):
        r.now_lots = n

    # 10. 결과 (원 단위 반올림은 여기서만)
    sell_total = sum(money(r.sell_amount) for r in rows)
    buy_total = sum(money(r.buy_amount) for r in rows)
    cash_after = snap.cash + sell_total - buy_total
    cash_exact = (
        cash + sum((r.sell_amount for r in rows), Decimal(0)) - sum((r.buy_amount for r in rows), Decimal(0))
    )
    base_after = sum((r.post_value for r in rows), Decimal(0)) + cash_exact  # = 운용 기준 (전후 같음)
    lines = [_line(r, base_after) for r in rows]
    for h in snap.holdings:
        if h.kind is Kind.DEPOSIT:  # BR-PL-05
            lines.append(
                PlanLine(
                    code=standard_code(h.code),
                    name=h.name,
                    kind=h.kind,
                    action=Action.LOCKED,
                    risk=Risk.SAFE,
                    unit=Unit.SHARE,
                    price=None,
                    price_source=None,
                    price_date=None,
                    current_qty=h.quantity,
                    current_value=h.eval_amount,
                    target_weight=Decimal(0),
                    target_value=Decimal(0),
                    quantity=0,
                    amount=0,
                    post_value=Decimal(h.eval_amount),
                    notes=("매매 불가 · 유지",),
                )
            )
    _basis_warnings(inp, warnings)
    return RebalancePlan(
        lines=tuple(lines),
        snapshot_taken_at=snap.taken_at,
        target_confirmed_at=target.confirmed_at,
        operating_base=base_int,
        deposit_total=deposit_total,
        cash_now=snap.cash,
        sell_total=sell_total,
        buy_total=buy_total,
        cash_after=cash_after,
        cash_target_weight=target.cash_weight_pct,
        cash_post_ratio=cash_exact / base_after if base_after else None,
        risk_post_operating=risk_post / base_after if base_after else None,
        risk_post_account=risk_post / account_total,
        warnings=tuple(warnings),
    )


def _line(r: _Row, base_after: Decimal) -> PlanLine:
    if r.skip:
        action, qty, amount = Action.SKIP, 0, 0
    elif r.sell_qty:
        action, qty, amount = Action.SELL, r.sell_qty, money(r.sell_amount)
    elif r.buy_lots:
        action, qty, amount = Action.BUY, r.buy_qty, money(r.buy_amount)
    else:
        action, qty, amount = Action.HOLD, 0, 0
    now_qty = r.now_lots * r.lot_size if action is Action.BUY else 0
    now_amount = money(r.value_of(now_qty)) if now_qty else 0
    return PlanLine(
        code=r.code,
        name=r.name,
        kind=r.kind,
        action=action,
        risk=r.risk,
        unit=r.unit,
        price=r.price,
        price_source=r.price_source,
        price_date=r.price_date,
        current_qty=r.cur_qty,
        current_value=money(r.cur_value),
        target_weight=r.target_weight,
        target_value=r.target_value,
        quantity=qty,
        amount=amount,
        now_qty=now_qty,
        later_qty=qty - now_qty if action is Action.BUY else 0,
        now_amount=now_amount,
        later_amount=amount - now_amount if action is Action.BUY else 0,
        post_value=r.post_value,
        post_ratio=r.post_value / base_after if base_after else None,
        notes=tuple(r.notes),
        needs_price=r.needs_price,
    )


def _basis_warnings(inp: PlanInput, warnings: list[PlanWarning]) -> None:
    """BR-PFB-03: 오래된 잔고 · 확정보다 먼저 저장된 잔고 (계산은 함)."""
    assert inp.snapshot is not None and inp.target is not None
    snap_day = inp.snapshot.taken_at.astimezone(KST).date()
    days = (inp.today - snap_day).days
    if days > 0:
        warnings.insert(
            0,
            PlanWarning(
                WarningCode.STALE_SNAPSHOT,
                f"가격 기준이 {days}일 전 잔고입니다 — 주문 전에 잔고를 다시 입력 · 수집하세요",
            ),
        )
    confirmed = inp.target.confirmed_at
    if confirmed is not None and inp.snapshot.taken_at < confirmed:
        warnings.append(
            PlanWarning(WarningCode.SNAPSHOT_BEFORE_TARGET, "확정 포트폴리오보다 먼저 저장된 잔고입니다")
        )
