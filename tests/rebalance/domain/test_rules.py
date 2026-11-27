"""규칙별 테스트 — BR-PL · PRC · QTY · CASH · LIM · ORD · PFB (PNFR-REL-04)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from pension_manager.core.domain.models import Classification, Kind, Risk
from pension_manager.rebalance.domain.models import (
    Action,
    PlanUnavailable,
    PriceSource,
    UnavailableReason,
    WarningCode,
)
from pension_manager.rebalance.domain.planner import allocate, plan
from tests.fakes.data import T0, class_id
from tests.rebalance.helpers import bond, cat, deposit, etf, example1, inputs, line, snap, target


def by_code(p):
    return {ln.code: ln for ln in p.lines}


def test_br_pl_01_no_snapshot():
    p = plan(replace(example1(), snapshot=None))
    assert isinstance(p, PlanUnavailable) and p.reason is UnavailableReason.NO_SNAPSHOT


def test_br_pl_02_no_operating_assets():
    s = snap(deposit("DEP", 1_000_000), cash=0)
    p = plan(inputs(s, target(line("A", "50"), cash="50")))
    assert isinstance(p, PlanUnavailable) and p.reason is UnavailableReason.NO_OPERATING_ASSETS


def test_br_pl_04_standard_code_and_holding_only_classification():
    """스냅샷 A069500 ↔ 목표 069500, 목표에 없는 보유 종목은 U1 분류 (저장된 SAFE)."""
    s = snap(etf("A069500", 10, 10_000), etf("Z", 10, 1_000), cash=0)
    saved = {"Z": Classification("Z", class_id("채권 ETF"), Risk.SAFE, T0)}
    p = plan(inputs(s, target(line("069500", "50"), cash="50"), saved=saved))
    lines = by_code(p)
    assert lines["069500"].action is Action.SELL and lines["069500"].current_qty == 10
    assert lines["Z"].risk is Risk.SAFE and lines["Z"].action is Action.SELL and lines["Z"].quantity == 10


def test_br_pl_06_order_target_then_holdings_then_deposit():
    s = snap(etf("Y", 1, 1_000), etf("X", 1, 1_000), deposit("DEP", 500), etf("B", 1, 1_000), cash=0)
    p = plan(inputs(s, target(line("B", "50"), line("N", "0"), cash="50")))
    assert [ln.code for ln in p.lines] == ["B", "N", "X", "Y", "DEP"]


def test_br_prc_01_unit_value_for_bond_without_price():
    """평가금액만 있는 국채: 1단위 가치 = 평가금액 ÷ 수량."""
    s = snap(bond("B", 2_000_000, value=1_980_000), cash=20_000)  # 액면 1원 = 0.99원
    p = plan(inputs(s, target(line("B", "50", Risk.SAFE, Kind.BOND), cash="50")))
    b = by_code(p)["B"]
    # 목표 1,000,000 → 초과 980,000 ÷ (1,000 × 0.99) = 989.9 → 989단위 → 액면 989,000원
    assert b.price_source is PriceSource.UNIT_VALUE and b.quantity == 989_000 and b.amount == 979_110


def test_br_prc_02_manual_price_override():
    p = plan(replace(example1(), overrides={"C": 40_000}))
    c = by_code(p)["C"]
    assert c.price_source is PriceSource.MANUAL and c.quantity == 50 and c.needs_price


def test_br_prc_03_price_needed():
    s = snap(etf("A", 10, 10_000), cash=100_000)
    p = plan(inputs(s, target(line("A", "50"), line("N", "20"), cash="30")))
    n = by_code(p)["N"]
    assert n.action is Action.SKIP and "가격을 입력하세요" in n.notes and p.has(WarningCode.PRICE_NEEDED)
    assert by_code(p)["A"].action is Action.HOLD and p.cash_after == 100_000  # N 몫 (40,000) 은 현금으로


def test_br_pfb_04_not_tradable():
    s = snap(etf("A", 10, 10_000), etf("L", 1, 10_000), cash=90_000)
    t = target(line("A", "40"), line("L", "30"), cash="30")
    p = plan(inputs(s, t, [cat("L", 10_000, tradable=False)]))
    l_line = by_code(p)["L"]
    assert l_line.action is Action.SKIP and l_line.quantity == 0 and p.has(WarningCode.NOT_TRADABLE)
    assert "매수 불가 종목: 목표 포트폴리오를 다시 확정하세요" in l_line.notes


def test_br_pfb_04_not_tradable_holding_still_sold():
    """매수 불가여도 보유분이 목표보다 많으면 매도는 그대로."""
    s = snap(etf("L", 10, 10_000), cash=0)
    p = plan(inputs(s, target(line("L", "50"), cash="50"), [cat("L", 10_000, tradable=False)]))
    assert by_code(p)["L"].action is Action.SELL and by_code(p)["L"].quantity == 5


def test_br_qty_06_sell_never_exceeds_holding():
    s = snap(bond("B", 1_500, price=10_000), cash=0)
    p = plan(inputs(s, target(line("B", "0.01", Risk.SAFE, Kind.BOND), cash="99.99")))
    assert by_code(p)["B"].quantity <= 1_500


def test_br_cash_02_allocate_proportional_then_gap():
    """비율로 줄이고 남는 돈은 남은 차이가 큰 종목부터."""
    lots = allocate([10, 10], [Decimal(100), Decimal(100)], [Decimal(1000), Decimal(1050)], Decimal(1050))
    assert lots == [5, 5]  # 비율 0.525 → 5 · 5, 남는 50 < 100
    lots = allocate([10, 10], [Decimal(100), Decimal(50)], [Decimal(1000), Decimal(500)], Decimal(700))
    assert lots == [5, 4]  # 비율 → 4 · 4 (600), 남는 100 → 남은 차이가 큰 앞 종목 (600 > 300) 에 1단위
    assert allocate([3], [Decimal(10)], [Decimal(30)], Decimal(100)) == [3]
    assert allocate([3], [Decimal(10)], [Decimal(30)], Decimal(0)) == [0]


def test_br_lim_04_risk_limit_unavailable():
    """더 팔 위험 종목이 없는데 70% 초과 (매수 중인 위험 종목뿐) → 계획 없음 + 문구."""
    s = snap(etf("X", 2, 100_000), cash=800_000)
    p = plan(inputs(s, target(line("X", "100"))))
    assert isinstance(p, PlanUnavailable) and p.reason is UnavailableReason.RISK_LIMIT
    assert p.message.startswith("계획 후 위험자산 100.00% > 70%")


def test_br_ord_02_all_now_when_cash_enough():
    s = snap(cash=1_000_000)
    p = plan(inputs(s, target(line("A", "30"), cash="70"), [cat("A", 10_000)]))
    a = by_code(p)["A"]
    assert (a.quantity, a.now_qty, a.later_qty) == (30, 30, 0) and p.step(3) == []


def test_br_pfb_03_stale_and_before_target():
    stale = replace(example1(), today=date(2026, 11, 30))
    p = plan(stale)
    assert p.warnings[0].code is WarningCode.STALE_SNAPSHOT and "3일 전 잔고" in p.warnings[0].message
    assert not p.has(WarningCode.SNAPSHOT_BEFORE_TARGET)
    later_target = replace(example1().target, confirmed_at=datetime(2026, 11, 27, 5, 0, tzinfo=UTC))
    assert plan(replace(example1(), target=later_target)).has(WarningCode.SNAPSHOT_BEFORE_TARGET)
    assert not plan(example1()).has(WarningCode.STALE_SNAPSHOT)


def test_pnfr_rel_01_no_float_in_domain():
    src = Path(__file__).resolve().parents[3] / "src" / "pension_manager" / "rebalance" / "domain"
    for py in src.glob("*.py"):
        assert "float(" not in py.read_text("utf-8"), py.name


def test_notes_bond_shortage_text():
    s = snap(cash=500_000)
    t = target(line("K", "80", Risk.SAFE, Kind.BOND), line("C", "20", Risk.SAFE), cash="0")
    p = plan(inputs(s, t, [cat("K", 10_000, Kind.BOND), cat("C", 300_000)]))
    # K 400,000 → 액면 400,000원, C 100,000 → 0주 (300,000 > 목표) → 모두 살 수 있음
    assert by_code(p)["K"].quantity == 400_000 and by_code(p)["C"].action is Action.HOLD
