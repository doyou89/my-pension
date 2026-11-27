"""불변 조건 (PNFR-REL-03, PNP-07) — 고정 씨앗 무작위 포트폴리오 300개 + 성능 (PNFR-PERF-01)."""

from __future__ import annotations

import random
import time
from decimal import Decimal

from pension_manager.core.domain.models import Holding, Kind, Risk, WeightLine
from pension_manager.rebalance.domain.models import Action, PlanUnavailable, RebalancePlan
from pension_manager.rebalance.domain.planner import plan
from tests.rebalance.helpers import cat, deposit, inputs, snap, target

SEED = 20261127
CASES = 300


def _weights(rng: random.Random, n: int) -> list[Decimal]:
    """합 100 (현금 포함 n + 1 칸), 소수 둘째 자리."""
    cuts = sorted(rng.randint(0, 10_000) for _ in range(n))
    edges = [0, *cuts, 10_000]
    return [Decimal(edges[i + 1] - edges[i]) / 100 for i in range(n + 1)]


def random_input(rng: random.Random, n_max: int = 12):
    """절반은 "빠듯한" 경우: 위험 비중을 70% 가까이, 비싼 종목 · 적은 수량 (내림 오차가 커서 현금 부족 ·
    70% 맞춤 분기를 지나가게)."""
    if rng.random() < 0.5:
        return tight_input(rng)
    n = rng.randint(0, n_max)
    holdings: list[Holding] = []
    lines: list[WeightLine] = []
    catalog = []
    weights = _weights(rng, n)
    risk_budget = Decimal(70)
    for i in range(n):
        kind = rng.choice([Kind.ETF, Kind.ETF, Kind.BOND, Kind.STOCK])
        code = f"C{i:02d}"
        price = rng.randint(9_000, 11_000) if kind is Kind.BOND else rng.randint(1_000, 200_000)
        if rng.random() < 0.6:
            qty = rng.randint(0, 20_000) * 1_000 if kind is Kind.BOND else rng.randint(0, 500)
            if qty:
                holdings.append(Holding(code, code, kind, qty, price=price))
        if kind is not Kind.STOCK and rng.random() < 0.8:
            w = weights[i]
            risk = Risk.SAFE if kind is Kind.BOND else rng.choice([Risk.RISK, Risk.SAFE])
            if risk is Risk.RISK:
                w = min(w, risk_budget)
                risk_budget -= w
            lines.append(WeightLine(code, code, w, risk, kind))
            catalog.append(cat(code, price if rng.random() < 0.9 else None, kind, rng.random() < 0.95))
    for j in range(rng.randint(0, 2)):
        holdings.append(deposit(f"DEP{j}", rng.randint(100_000, 20_000_000)))
    cash_w = Decimal(100) - sum((ln.weight_pct for ln in lines), Decimal(0))
    s = snap(*holdings, cash=rng.randint(0, 5_000_000))
    return inputs(s, target(*lines, cash=str(cash_w)), catalog)


def tight_input(rng: random.Random):
    n = rng.randint(2, 8)
    holdings: list[Holding] = []
    lines: list[WeightLine] = []
    catalog = []
    risk_left = Decimal(70)
    rest = Decimal(100)
    for i in range(n):
        code = f"T{i:02d}"
        price = rng.randint(50_000, 300_000)
        if rng.random() < 0.7:
            holdings.append(Holding(code, code, Kind.ETF, rng.randint(1, 15), price=price))
        risk = Risk.RISK if rng.random() < 0.7 else Risk.SAFE
        cap = min(rest, risk_left) if risk is Risk.RISK else rest
        w = (Decimal(rng.randint(0, int(cap * 100))) / 100) if cap > 0 else Decimal(0)
        if risk is Risk.RISK:
            risk_left -= w
        rest -= w
        lines.append(WeightLine(code, code, w, risk, Kind.ETF))
        catalog.append(cat(code, price))
    if risk_left > 0 and lines and lines[0].risk is Risk.RISK and rest >= risk_left:
        first = lines[0]
        lines[0] = WeightLine(first.code, first.code, first.weight_pct + risk_left, Risk.RISK, Kind.ETF)
        rest -= risk_left
    s = snap(*holdings, cash=rng.randint(0, 300_000))
    return inputs(s, target(*lines, cash=str(rest)), catalog)


def check(inp, result) -> None:
    assert result == plan(inp), "같은 입력 → 같은 결과"
    if isinstance(result, PlanUnavailable):
        return
    assert isinstance(result, RebalancePlan)
    assert result.cash_after >= 0, "남는 현금 ≥ 0"
    assert result.buy_total <= result.cash_now + result.sell_total, "매수 ≤ 현금 + 매도 대금"
    assert result.risk_post_account is None or result.risk_post_account <= Decimal("0.70"), "70% 이하"
    now_total = sum(ln.now_amount for ln in result.lines)
    assert now_total <= result.cash_now, "지금 매수분 ≤ 지금 현금"
    for ln in result.lines:
        if ln.action is Action.SELL:
            assert ln.quantity <= ln.current_qty, "매도 ≤ 보유"
            lot = 1_000 if ln.kind is Kind.BOND else 1
            assert ln.quantity % lot == 0 or ln.quantity == ln.current_qty, "단위 배수 (전량 매도 제외)"
        if ln.action is Action.BUY:
            lot = 1_000 if ln.kind is Kind.BOND else 1
            assert ln.quantity % lot == 0 and ln.now_qty + ln.later_qty == ln.quantity


def test_invariants_random_portfolios():
    rng = random.Random(SEED)
    produced = 0
    covered: set[str] = set()
    for case in range(CASES):
        inp = random_input(rng)
        result = plan(inp)
        try:
            check(inp, result)
        except AssertionError as exc:
            raise AssertionError(f"씨앗 {SEED} 경우 {case}: {exc}") from exc
        produced += isinstance(result, RebalancePlan)
        if isinstance(result, RebalancePlan):
            covered |= {w.code.value for w in result.warnings}
    assert produced > CASES // 2  # 대부분은 계획이 나옴
    assert covered >= {"CASH_SHORT", "LIMIT_ADJUSTED", "NOT_TRADABLE", "PRICE_NEEDED"}, covered


def test_performance_50_items_under_1s():
    """PNFR-PERF-01 · US-15-AC7: 종목 50개, 현금 부족 · 70% 맞춤이 일어나는 경우 포함."""
    rng = random.Random(7)
    worst = 0.0
    for _ in range(20):
        inp = random_input(rng, n_max=50)
        start = time.perf_counter()
        plan(inp)
        worst = max(worst, time.perf_counter() - start)
    assert worst < 1.0
