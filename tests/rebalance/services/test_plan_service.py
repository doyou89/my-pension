"""매매 계획 서비스 (C12) — U1 메모리 저장소 + U3 서비스 (가짜 저장소) 로 조립."""

from __future__ import annotations

import logging
from decimal import Decimal

import pytest

from pension_manager.core.adapters.logging_setup import setup_logging
from pension_manager.core.domain.models import Kind, Risk, WeightLine
from pension_manager.rebalance.domain.models import Action, PlanUnavailable, RebalancePlan, UnavailableReason
from pension_manager.rebalance.services.plan import PRICE_ERROR, PlanService, parse_price
from tests.fakes.data import T0, etf, snapshot
from tests.fakes.llm import target
from tests.recommendation.conftest import build_u3


def service():
    u3 = build_u3()
    svc = PlanService(u3.snapshots, u3.classifications, u3.asset_classes, u3.tp, u3.catalog, u3.clock)
    return u3, svc


def confirm(u3, *lines, cash="0"):
    u3.targets.confirm(target(lines, cash=cash, at=T0), [])


def test_unavailable_without_target_or_snapshot_us_15_ac9():
    u3, svc = service()
    assert svc.compute().result.reason is UnavailableReason.NO_TARGET
    confirm(u3, WeightLine("069500", "KODEX 200", Decimal(60), Risk.RISK, Kind.ETF), cash="40")
    assert svc.compute().result.reason is UnavailableReason.NO_SNAPSHOT


def test_compute_uses_u3_catalog_price_and_snapshot():
    """BR-PRC-01 · 02, PNP-14: 보유 종목은 스냅샷 현재가, 새 종목은 U3 종목 목록 종가 (U3 서비스로만)."""
    u3, svc = service()
    u3.snapshots.save(snapshot(etf("A069500", 100, 50_000, name="KODEX 200"), cash=5_000_000))
    confirm(
        u3,
        WeightLine("069500", "KODEX 200", Decimal(40), Risk.RISK, Kind.ETF),
        WeightLine("360750", "TIGER 미국S&P500", Decimal(20), Risk.RISK, Kind.ETF),
        cash="40",
    )
    view = svc.compute()
    lines = {ln.code: ln for ln in view.result.lines}
    assert isinstance(view.result, RebalancePlan)
    assert lines["069500"].action is Action.SELL and lines["069500"].quantity == 20  # 표준 코드로 맞춤
    # 360750 종가 21,000 (종목 목록) → 목표 2,000,000 ÷ 21,000 = 95.2 → 95주
    assert lines["360750"].quantity == 95 and lines["360750"].price_source.value == "CATALOG"


def test_price_override_and_errors_pnp_09():
    u3, svc = service()
    u3.snapshots.save(snapshot(cash=1_000_000))
    confirm(u3, WeightLine("360750", "S&P", Decimal(50), Risk.RISK, Kind.ETF), cash="50")
    view = svc.compute({"360750": "25,000", "069500": "1"})  # 069500 은 목표가 아니라 무시
    line = view.result.lines[0]
    assert line.price_source.value == "MANUAL" and line.quantity == 20 and view.price_errors == {}
    bad = svc.compute({"360750": "0"})
    assert bad.price_errors == {"360750": PRICE_ERROR} and bad.result.lines[0].price_source.value == "CATALOG"
    assert bad.price_inputs == {"360750": "0"}


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1", 1),
        (" 25,000 ", 25_000),
        ("100000000", 100_000_000),
        ("0", None),
        ("100000001", None),
        ("1.5", None),
        ("abc", None),
    ],
)
def test_parse_price(text, value):
    """BR-PRC-04 · PNP-09: 고친 가격은 1 이상 정수만 (쉼표 허용)."""
    assert parse_price(text) == value


def test_summary_log_without_amounts_pnfr_rel_05(tmp_path):
    u3, svc = service()
    u3.snapshots.save(snapshot(etf("A069500", 123, 45_678, name="KODEX 200"), cash=7_654_321))
    confirm(u3, WeightLine("069500", "KODEX 200", Decimal(30), Risk.RISK, Kind.ETF), cash="70")
    setup_logging(tmp_path / "logs")
    try:
        assert isinstance(svc.compute().result, RebalancePlan)
        assert isinstance(_unavailable(), PlanUnavailable)
    finally:
        setup_logging(None)
        logging.getLogger("pension_manager").handlers.clear()
    text = "".join(p.read_text("utf-8") for p in (tmp_path / "logs").glob("*.log*"))
    assert "계획 계산: 종목" in text
    for secret in ("069500", "KODEX", "45678", "45,678", "7654321", "7,654,321"):
        assert secret not in text


def _unavailable():
    _, svc = service()
    return svc.compute().result
