"""모델 파생 값 — BR-CALC-01 ~ 05 (US-04-AC2, FD 예시 1 · 3)."""

from decimal import Decimal

import pytest

from pension_manager.core.domain.models import Holding, Kind, round_won
from tests.fakes.data import etf, snapshot


def test_us04_ac2_eval_amount_is_quantity_times_price():
    """US-04-AC2 · BR-CALC-01: 수량 100 × 현재가 50,000 = 5,000,000."""
    assert etf("A1", 100, 50_000).eval_amount == 5_000_000


def test_bond_eval_uses_price_per_10000_face():
    """BR-CALC-01: 채권 평가금액 = 수량 × 현재가 ÷ 10,000 (20,000,000 × 6,730 ÷ 10,000)."""
    bond = Holding("KR1035010A12", "국고채", Kind.BOND, 20_000_000, price=6_730)
    assert bond.price_unit == 10_000
    assert bond.eval_amount == 13_460_000


def test_example3_bond_with_overrides():
    """FD 예시 3 (값은 지어낸 것): 평가 14,110,000 · 매입 17,000,000 · −17.00%."""
    bond = Holding(
        "KR1035010A12",
        "국고채",
        Kind.BOND,
        20_000_000,
        eval_amount_override=14_110_000,
        cost_override=17_000_000,
    )
    assert bond.eval_amount == 14_110_000
    assert bond.cost == 17_000_000
    assert bond.pnl == -2_890_000
    assert round(bond.return_ratio * 100, 2) == Decimal("-17.00")
    assert bond.unit_value == Decimal("0.7055")


def test_bond_cost_from_avg_price_uses_price_unit():
    """BR-CALC-02: 매입금액 = 수량 × 평균매입가 ÷ 10,000 (환산 비율 역산 없음)."""
    bond = Holding(
        "KR1", "국고채", Kind.BOND, 20_000_000, price=7_055, avg_price=8_500, eval_amount_override=14_110_000
    )
    assert bond.cost == 17_000_000


def test_deposit_without_cost_has_no_pnl():
    """예금: 평가금액 직접 입력, 매입금액 없으면 손익 · 수익률 없음 (BR-FMT-05 "-")."""
    dep = Holding("100001", "정기예금", Kind.DEPOSIT, 5_000_000, eval_amount_override=5_100_000)
    assert dep.eval_amount == 5_100_000
    assert dep.cost is None and dep.pnl is None and dep.return_ratio is None


def test_zero_cost_return_is_none():
    assert Holding("X", "X", Kind.DEPOSIT, 1, eval_amount_override=10, cost_override=0).return_ratio is None


def test_eval_amount_without_price_or_override_raises():
    with pytest.raises(ValueError):
        _ = Holding("X", "X", Kind.BOND, 1).eval_amount


def test_snapshot_total_is_sum_plus_cash():
    """BR-CALC-05: 총 적립금 = Σ 평가금액 + 예수금."""
    snap = snapshot(etf("A", 100, 50_000), etf("B", 10, 1_000), cash=1_000_000)
    assert snap.total == 6_010_000


def test_round_won_half_up():
    assert round_won(Decimal("2.5")) == 3
    assert round_won(Decimal("2.4")) == 2
