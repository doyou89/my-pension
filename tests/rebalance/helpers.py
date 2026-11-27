"""U4 테스트 데이터 — 계획 입력 만들기."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from pension_manager.core.domain.models import (
    Holding,
    Kind,
    Risk,
    Snapshot,
    Source,
    TargetPortfolio,
    WeightLine,
)
from pension_manager.rebalance.domain.models import CatalogPrice, PlanInput
from tests.fakes.data import builtin_classes

T_SNAP = datetime(2026, 11, 27, 0, 30, tzinfo=UTC)  # 한국 시간 2026-11-27 09:30
T_TARGET = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
TODAY = date(2026, 11, 27)
PRICE_DATE = date(2026, 11, 26)


def etf(code: str, qty: int, price: int, name: str | None = None) -> Holding:
    return Holding(code, name or code, Kind.ETF, qty, price=price)


def bond(
    code: str, face: int, price: int | None = None, value: int | None = None, name: str | None = None
) -> Holding:
    """국채: 수량 = 액면 원, 가격 = 액면 10,000원당. value 는 평가금액 직접 입력."""
    return Holding(code, name or code, Kind.BOND, face, price=price, eval_amount_override=value)


def deposit(code: str, value: int) -> Holding:
    return Holding(code, "정기예금", Kind.DEPOSIT, 1, eval_amount_override=value)


def snap(*holdings: Holding, cash: int = 0, at: datetime = T_SNAP) -> Snapshot:
    return Snapshot(at, Source.MANUAL, tuple(holdings), cash)


def line(
    code: str, pct: str, risk: Risk = Risk.RISK, kind: Kind = Kind.ETF, name: str | None = None
) -> WeightLine:
    return WeightLine(code, name or code, Decimal(pct), risk, kind)


def target(*lines: WeightLine, cash: str = "0", at: datetime = T_TARGET) -> TargetPortfolio:
    return TargetPortfolio(tuple(lines), Decimal(cash), confirmed_at=at)


def cat(code: str, price: int | None, kind: Kind = Kind.ETF, tradable: bool = True) -> CatalogPrice:
    return CatalogPrice(code, code, kind, price, PRICE_DATE, tradable)


def inputs(snapshot, tgt, catalog=(), *, overrides=None, today=TODAY, saved=None) -> PlanInput:
    """catalog 를 따로 주지 않은 목표 종목은 매수 가능 (가격 없음) 으로 둠."""
    entries = {c.code: c for c in catalog}
    if tgt is not None:
        for ln in tgt.lines:
            entries.setdefault(ln.code, CatalogPrice(ln.code, ln.name, ln.kind or Kind.ETF, None, None, True))
    return PlanInput(snapshot, tgt, saved or {}, tuple(builtin_classes()), entries, today, overrides or {})


def example1(deposit_value: int | None = None):
    """FD 예시 1 (US-15-AC1, 국채 표기는 Q4 A)."""
    holdings = [etf("A", 100, 50_000, "ETF A"), bond("B", 4_000_000, price=10_000, name="국채 B")]
    if deposit_value:
        holdings.append(deposit("DEP1", deposit_value))
    s = snap(*holdings, cash=1_000_000)
    t = target(
        line("A", "40", name="ETF A"),
        line("C", "20", name="ETF C"),
        line("B", "35", Risk.SAFE, Kind.BOND, name="국채 B"),
        cash="5",
    )
    return inputs(s, t, [cat("C", 30_000)])
