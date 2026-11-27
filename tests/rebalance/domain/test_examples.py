"""FD 검산 예시 1 ~ 5 · US-15 ~ US-17 AC (PNFR-REL-04)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from pension_manager.core.domain.models import Kind, Risk
from pension_manager.rebalance.domain.models import (
    Action,
    PlanUnavailable,
    RebalancePlan,
    UnavailableReason,
    Unit,
    WarningCode,
)
from pension_manager.rebalance.domain.planner import plan, qty_text
from tests.rebalance.helpers import cat, etf, example1, inputs, line, snap, target


def by_code(result: RebalancePlan):
    return {ln.code: ln for ln in result.lines}


def test_example1_quantities_us_15_ac1():
    """ETF A 매도 20주 (1,000,000), 국채 B 매도 액면 500,000원, ETF C 매수 66주 (1,980,000)."""
    p = plan(example1())
    lines = by_code(p)
    assert (lines["A"].action, lines["A"].quantity, lines["A"].amount) == (Action.SELL, 20, 1_000_000)
    assert (lines["B"].action, lines["B"].quantity, lines["B"].amount, lines["B"].unit) == (
        Action.SELL,
        500_000,
        500_000,
        Unit.FACE_WON,
    )
    assert (lines["C"].action, lines["C"].quantity, lines["C"].amount) == (Action.BUY, 66, 1_980_000)
    assert qty_text(500_000, Unit.FACE_WON) == "액면 500,000원" and qty_text(20, Unit.SHARE) == "20주"


def test_example1_post_plan_us_15_ac2():
    """계획 후: A 40.00%, C 19.80%, B 35.00%, 현금 520,000 (5.20%), 위험자산 59.80%."""
    p = plan(example1())
    lines = by_code(p)
    assert lines["A"].post_ratio == Decimal("0.4") and lines["C"].post_ratio == Decimal("0.198")
    assert lines["B"].post_ratio == Decimal("0.35")
    assert p.cash_after == 520_000 and p.cash_post_ratio == Decimal("0.052")
    assert p.risk_post_operating == Decimal("0.598") == p.risk_post_account
    assert (p.sell_total, p.buy_total, p.cash_now) == (1_500_000, 1_980_000, 1_000_000)


def test_example1_steps_us_17_ac1_ac2():
    """① A · B 매도 → ② C 33주 지금 매수 (990,000) → ③ 결제 후 C 33주."""
    p = plan(example1())
    assert [ln.code for ln in p.step(1)] == ["A", "B"]
    c = by_code(p)["C"]
    assert [ln.code for ln in p.step(2)] == ["C"] and (c.now_qty, c.now_amount) == (33, 990_000)
    assert [ln.code for ln in p.step(3)] == ["C"] and (c.later_qty, c.later_amount) == (33, 990_000)


def test_example2_cash_short_us_16_ac1():
    """현금 10,000 + A 매도 1주 60,000 = 70,000 → C (50,000) 2주 대신 1주 + 문구."""
    # 총 130,000: A 목표 23.07% (29,991) → 초과 1.5주 → 1주 매도, C (새 종목) 목표 76.93% (100,009) → 2주 필요
    s = snap(etf("A", 2, 60_000, "ETF A"), cash=10_000)
    t = target(line("A", "23.07", Risk.SAFE, name="ETF A"), line("C", "76.93", Risk.SAFE, name="ETF C"))
    p = plan(inputs(s, t, [cat("C", 50_000)]))
    c = by_code(p)["C"]
    assert by_code(p)["A"].quantity == 1 and (c.action, c.quantity, c.amount) == (Action.BUY, 1, 50_000)
    assert "가용 현금 부족으로 ETF C 을(를) 목표보다 1주 적게 매수" in c.notes
    assert p.has(WarningCode.CASH_SHORT) and p.buy_total <= p.cash_now + p.sell_total
    assert p.cash_after == 20_000


def test_example3_limit_adjust_us_16_ac2():
    """E 25주 × 300,000 (75%), 목표 70% → 1주로는 72% → 2주 매도, 69.00%, 문구."""
    s = snap(etf("E", 25, 300_000, "ETF E"), cash=2_500_000)
    p = plan(inputs(s, target(line("E", "70", name="ETF E"), cash="30")))
    e = by_code(p)["E"]
    assert (e.quantity, e.amount) == (2, 600_000) and p.risk_post_account == Decimal("0.69")
    assert "70% 한도를 위해 1주 더 매도" in e.notes and p.has(WarningCode.LIMIT_ADJUSTED)


def test_limit_adjust_sells_last_unit():
    """1주뿐인 위험 종목이 71% → 그 1주를 더 팔아 0% (단위 안에서 맞춤)."""
    s = snap(etf("E", 1, 7_100_000, "ETF E"), cash=2_900_000)
    p = plan(inputs(s, target(line("E", "70", name="ETF E"), cash="30")))
    assert isinstance(p, RebalancePlan) and by_code(p)["E"].quantity == 1 and p.risk_post_account == 0


def test_example4_deposit_us_15_ac10():
    """정기예금 5,100,000: 매매 불가 · 유지, 운용 기준 비중은 예시 1 과 같고 계좌 전체 위험 39.60%."""
    p = plan(example1(deposit_value=5_100_000))
    dep = by_code(p)["DEP1"]
    assert (dep.action, dep.quantity, dep.current_value) == (Action.LOCKED, 0, 5_100_000)
    assert dep.notes == ("매매 불가 · 유지",)
    assert by_code(p)["A"].quantity == 20 and p.risk_post_operating == Decimal("0.598")
    assert f"{p.risk_post_account * 100:.2f}" == "39.60" and p.deposit_total == 5_100_000
    assert p.operating_base == 10_000_000


def test_example5_bond_buy_lot_1000():
    """새 국채 K 종가 9,950, 목표 523,400 → 526단위 → 액면 526,000원, 523,370원."""
    s = snap(etf("A", 1, 476_600, "ETF A"), cash=523_400)  # 총 1,000,000
    t = target(line("A", "47.66", name="ETF A"), line("K", "52.34", Risk.SAFE, Kind.BOND, name="국채 K"))
    p = plan(inputs(s, t, [cat("K", 9_950, Kind.BOND)]))
    k = by_code(p)["K"]
    assert (k.action, k.quantity, k.amount, k.unit) == (Action.BUY, 526_000, 523_370, Unit.FACE_WON)


def test_hold_when_equal_us_15_ac3():
    s = snap(etf("A", 6, 10_000), cash=40_000)
    k = by_code(plan(inputs(s, target(line("A", "60"), cash="40"))))["A"]
    assert (k.action, k.quantity) == (Action.HOLD, 0)


def test_target_zero_sells_all_us_15_ac4():
    """목표 0% · 목표에 없는 보유 종목 D (10주) → 전량 매도."""
    s = snap(etf("A", 10, 10_000), etf("D", 10, 5_000), cash=0)
    lines = by_code(plan(inputs(s, target(line("A", "66.67"), line("X", "0"), cash="33.33"))))
    assert (lines["D"].action, lines["D"].quantity, lines["D"].amount) == (Action.SELL, 10, 50_000)


def test_snapshot_price_only_us_15_ac5():
    p = plan(example1())
    lines = by_code(p)
    assert lines["A"].price == 50_000 and lines["A"].price_source.value == "SNAPSHOT"
    assert lines["C"].price_source.value == "CATALOG" and lines["C"].price_date.isoformat() == "2026-11-26"
    assert p.snapshot_taken_at.isoformat().startswith("2026-11-27")


def test_deterministic_us_15_ac6():
    assert plan(example1()) == plan(example1())
    assert all(isinstance(ln.amount, int) for ln in plan(example1()).lines)


def test_no_target_us_15_ac9():
    p = plan(replace(example1(), target=None))
    assert isinstance(p, PlanUnavailable) and p.reason is UnavailableReason.NO_TARGET
    assert p.message == "먼저 목표 포트폴리오를 확정하세요"
