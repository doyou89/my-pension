"""현황 계산 — US-06-AC2, US-08-AC1 ~ AC4 (FD 예시 1 · 2), 표시 형식 BR-FMT."""

from datetime import UTC, datetime
from decimal import Decimal

from pension_manager.core.domain.analyzer import analyze, compare_to_target
from pension_manager.core.domain.formatting import (
    format_dt,
    format_kind,
    format_number,
    format_pct,
    format_pp,
    format_risk,
    format_source,
    format_won,
)
from pension_manager.core.domain.models import Classification, Holding, Kind, Risk, Source
from tests.fakes.data import builtin_classes, class_id, etf, snapshot


def _example1():
    bond = Holding("KRB", "국채 B", Kind.BOND, 40, eval_amount_override=4_000_000, cost_override=4_000_000)
    return snapshot(etf("ETFA", 100, 50_000, avg=45_000, name="ETF A"), bond, cash=1_000_000)


def test_us06_ac2_holdings_view_numbers():
    """US-06-AC2 · FD 예시 1.

    ETF A 5,000,000 · 500,000 · 11.11% · 50.00%, 국채 B 4,000,000 · 0 · 0.00% · 40.00%.
    """
    view = analyze(_example1(), {}, builtin_classes())
    a, b = view.rows
    assert (a.eval_amount, a.pnl, format_pct(a.return_ratio), format_pct(a.weight_ratio)) == (
        5_000_000,
        500_000,
        "11.11%",
        "50.00%",
    )
    assert (b.eval_amount, b.pnl, format_pct(b.return_ratio), format_pct(b.weight_ratio)) == (
        4_000_000,
        0,
        "0.00%",
        "40.00%",
    )
    assert view.total == 10_000_000 and format_pct(view.cash_ratio) == "10.00%"
    assert format_pct(view.risk.risk_ratio) == "50.00%" and not view.risk.exceeded


def _example2(saved_overseas=True):
    snap = snapshot(
        etf("DOM", 100, 50_000),
        etf("OVS", 100, 25_000),
        Holding("KRB", "국채", Kind.BOND, 2_000_000, price=10_000),
        cash=500_000,
    )
    saved = {}
    if saved_overseas:
        saved["OVS"] = Classification("OVS", class_id("해외주식 ETF"), Risk.RISK, datetime.now(UTC))
    return snap, saved


def test_us08_ac1_asset_class_weights():
    """US-08-AC1 · 예시 2: 국내주식 ETF 50 · 해외주식 ETF 25 · 국채 20 · 현금 5."""
    snap, saved = _example2()
    view = analyze(snap, saved, builtin_classes())
    got = {r.asset_class.name: format_pct(r.weight_ratio) for r in view.asset_class_rows}
    assert got == {"국내주식 ETF": "50.00%", "해외주식 ETF": "25.00%", "국채": "20.00%", "현금": "5.00%"}
    assert [r.asset_class.name for r in view.asset_class_rows] == [
        "국내주식 ETF",
        "해외주식 ETF",
        "국채",
        "현금",
    ]


def test_us08_ac2_risk_exceeded():
    """US-08-AC2 · BR-RISK-01 ~ 04: 위험자산 7,500,000 / 10,000,000 = 75.00%, 초과 5.00%p."""
    snap, saved = _example2()
    risk = analyze(snap, saved, builtin_classes()).risk
    assert risk.risk_amount == 7_500_000
    assert format_pct(risk.risk_ratio) == "75.00%" and risk.exceeded
    assert format_pp(risk.excess_ratio) == "+5.00%p"


def test_us08_ac3_exactly_70_not_exceeded():
    """US-08-AC3 · BR-RISK-03: 70.00% 는 초과 아님."""
    snap = snapshot(etf("A", 70, 100_000), Holding("B", "국채", Kind.BOND, 3_000_000, price=10_000))
    risk = analyze(snap, {}, builtin_classes()).risk
    assert risk.risk_ratio == Decimal("0.7") and not risk.exceeded and risk.excess_ratio is None


def test_us08_ac4_risk_formula_and_us07_saved_safe():
    """US-08-AC4 · US-07-AC2: 안전으로 바꾼 ETF 는 위험자산에서 빠짐."""
    snap = snapshot(etf("A", 10, 1_000), etf("C", 10, 1_000), cash=0)
    saved = {"C": Classification("C", class_id("채권 ETF"), Risk.SAFE, datetime.now(UTC))}
    view = analyze(snap, saved, builtin_classes())
    assert view.risk.risk_amount == 10_000 and view.risk.risk_ratio == Decimal("0.5")


def test_zero_total_gives_none_ratios():
    """BR-CALC-08."""
    view = analyze(snapshot(cash=0), {}, builtin_classes())
    assert view.risk.risk_ratio is None and view.cash_ratio is None and view.asset_class_rows == ()


def test_compare_to_target():
    """US-11-AC2 계산 부분: 목표 − 현재."""
    view = analyze(_example1(), {}, builtin_classes())
    diffs = {
        d.code: d.diff_ratio
        for d in compare_to_target(
            view, {"ETFA": Decimal("0.4"), "ETFC": Decimal("0.2"), "KRB": Decimal("0.35")}, Decimal("0.05")
        )
    }
    assert {k: format_pp(v) for k, v in diffs.items()} == {
        "ETFA": "-10.00%p",
        "KRB": "-5.00%p",
        "ETFC": "+20.00%p",
        "CASH": "-5.00%p",
    }


def test_formatting():
    """BR-FMT-01 ~ 06 · US-06-AC5."""
    assert format_won(10_000_000) == "10,000,000원" and format_won(None) == "-"
    assert format_number(1234) == "1,234" and format_number(None) == "-"
    assert format_pct(Decimal("0.111111")) == "11.11%" and format_pct(Decimal("0.00005")) == "0.01%"
    assert format_pct(Decimal("-0.00001")) == "0.00%" and format_pct(None) == "-"
    assert (
        format_pp(Decimal("-0.1")) == "-10.00%p"
        and format_pp(Decimal(0)) == "0.00%p"
        and format_pp(None) == "-"
    )
    assert format_dt(datetime(2026, 11, 26, 12, 40, tzinfo=UTC)) == "2026-11-26 21:40"
    assert format_dt(datetime(2026, 11, 26, 12, 40)) == "2026-11-26 21:40" and format_dt(None) == "-"
    assert format_source(Source.CSV) == "CSV 업로드" and format_source("AUTO") == "자동 수집"
    assert format_kind("BOND") == "채권" and format_risk(Risk.SAFE) == "안전"
