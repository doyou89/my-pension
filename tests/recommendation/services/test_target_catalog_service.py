"""목표 포트폴리오 (C10, US-13 · US-14-AC3) · 종목 목록 (C11, F9) 서비스 테스트."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from pension_manager.core.domain.models import JobStatus, Kind, Risk, TargetOrigin
from pension_manager.recommendation.domain.catalog import TradableSource
from pension_manager.recommendation.services.catalog import CatalogKeyMissingError
from pension_manager.recommendation.services.target_portfolio import DraftForm
from tests.fakes.data import T0, class_id
from tests.fakes.instruments import LISTED, FakeInstrumentSource
from tests.fakes.llm import FakeLlm, good_raw
from tests.recommendation.conftest import FORM, build_u3

BOND = "KR1035010A12"


async def recommended(u3):
    started = await u3.rec.start_recommendation(FORM)
    await u3.jobs.wait(started.job.id)
    return u3.rec.record_by_job(started.job.id)


def form(codes, weights, classes, risks, cash, origin="MANUAL", record_id=""):
    return DraftForm(codes, weights, [str(class_id(c)) for c in classes], risks, cash, origin, record_id)


async def test_draft_from_recommendation_br_tp_01_us_13_ac1():
    u3 = build_u3(FakeLlm([good_raw()]))
    record = await recommended(u3)
    draft = u3.tp.draft_from_recommendation(record.id)
    assert draft.origin is TargetOrigin.RECOMMEND and draft.record_id == record.id
    assert [(ln.code, ln.weight_text) for ln in draft.lines] == [
        ("069500", "40.00"),
        ("360750", "20.00"),
        (BOND, "35.00"),
    ]
    assert draft.cash_text == "5.00" and draft.lines[0].reason == "국내 대표 지수"
    assert draft.strategy_summary and draft.price_date.isoformat() == "2026-11-26"
    assert draft.target_risk_pct == Decimal("60.00")


async def test_confirm_from_recommendation_saves_and_classifies_us_13_ac2():
    """BR-TP-04 · BR-RISK-U3-04: 확정 저장 + 기본값과 다른 분류만 U1 에 저장."""
    u3 = build_u3(FakeLlm([good_raw()]))
    record = await recommended(u3)
    f = form(
        ["069500", "360750", BOND],
        ["40", "20", "35"],
        ["국내주식 ETF", "해외주식 ETF", "국채"],
        ["RISK", "RISK", "SAFE"],
        "5",
        "RECOMMEND",
        str(record.id),
    )
    portfolio, check = u3.tp.confirm(u3.tp.parse_form(f))
    assert check.can_confirm and portfolio.id == 1 and portfolio.origin is TargetOrigin.RECOMMEND
    assert portfolio.recommendation_id == record.id and portfolio.target_risk_pct == Decimal("60.00")
    assert [ln.reason for ln in portfolio.lines][0] == "국내 대표 지수"  # 이유는 기록에서
    saved = u3.classifications.get_all()
    assert set(saved) == {"360750"}  # ETF 기본값 (국내주식 ETF) 과 다른 것만
    assert saved["360750"].asset_class_id == class_id("해외주식 ETF")
    assert u3.tp.current() == portfolio


def test_confirm_rejects_violations_us_13_ac3_ac4():
    u3 = build_u3()
    f = form(
        ["069500", "360750", BOND],
        ["40", "20", "35"],
        ["국내주식 ETF"] * 2 + ["국채"],
        ["RISK", "RISK", "SAFE"],
        "4",
    )
    portfolio, check = u3.tp.confirm(u3.tp.parse_form(f))
    assert portfolio is None and [v.message for v in check.violations] == ["비중 합계 99.00% ≠ 100%"]
    assert u3.tp.current() is None


def test_manual_cash_only_br_tp_06_07_us_14_ac3():
    """키 없이도 직접 입력 → 확정 (현금 100%)."""
    u3 = build_u3(key_set=False)
    draft = u3.tp.draft_manual()
    assert draft.origin is TargetOrigin.MANUAL and draft.lines == () and draft.cash_text == ""
    portfolio, check = u3.tp.confirm(u3.tp.parse_form(form([], [], [], [], "100")))
    assert check.can_confirm and portfolio.lines == () and portfolio.cash_weight_pct == Decimal(100)


def test_history_and_current_br_tp_05_us_13_ac6():
    u3 = build_u3()
    first, _ = u3.tp.confirm(u3.tp.parse_form(form([], [], [], [], "100")))
    u3.clock.advance(days=1)
    second, _ = u3.tp.confirm(u3.tp.parse_form(form(["069500"], ["60"], ["국내주식 ETF"], ["RISK"], "40")))
    assert u3.tp.current().id == second.id
    assert [p.id for p in u3.tp.history()] == [second.id, first.id]
    assert u3.tp.get(first.id).cash_weight_pct == Decimal(100)
    assert second.confirmed_at == T0 + timedelta(days=1)


def test_new_line_tradable_only_and_program_class_us_13_ac5():
    u3 = build_u3()
    line = u3.tp.new_line("360750")
    assert (line.code, line.kind, line.risk, line.asset_class_id) == (
        "360750",
        Kind.ETF,
        Risk.RISK,
        class_id("해외주식 ETF"),
    )
    assert u3.tp.new_line("122630") is None and u3.tp.new_line("999999") is None
    bond = u3.tp.new_line(BOND)
    assert bond.kind is Kind.BOND and bond.asset_class_id == class_id("국채")


def test_parse_form_uses_catalog_names_and_drops_unknown():
    u3 = build_u3()
    draft = u3.tp.parse_form(
        form(["069500", "ZZZ"], ["50", "50"], ["국내주식 ETF"] * 2, ["RISK", "RISK"], "0")
    )
    assert [ln.name for ln in draft.lines] == ["KODEX 200"]


def test_recheck_returns_comparison_when_snapshot():
    from tests.fakes.data import etf, snapshot

    u3 = build_u3()
    u3.snapshots.save(snapshot(etf("069500", 10, 10_000), cash=100_000))
    check, cmp = u3.tp.recheck(u3.tp.parse_form(form(["069500"], ["60"], ["국내주식 ETF"], ["RISK"], "40")))
    assert (
        check.can_confirm
        and check.total_pct == Decimal(100)
        and cmp.row("069500").current_ratio == Decimal("0.5")
    )


# ---------- C11 종목 목록 (F9) ----------


async def test_refresh_success_replaces_catalog_br_cat_02():
    u3 = build_u3(catalog_items=[])
    job = await u3.catalog.start_refresh()
    job = await u3.jobs.wait(job.id)
    assert job.status is JobStatus.DONE
    assert job.result == {"etf": 6, "bond": 1, "tradable": 5, "price_date": "2026-11-26"}
    snap = u3.catalog.snapshot()
    assert not snap.is_empty and snap.meta.tradable_source is TradableSource.RULE
    assert snap.meta.listed_refreshed_at == T0


async def test_refresh_failure_keeps_previous_list_rnfr_rel_08():
    u3 = build_u3(source=FakeInstrumentSource(error="API"))
    before = u3.catalog.snapshot()
    job = await u3.jobs.wait((await u3.catalog.start_refresh()).id)
    assert job.status is JobStatus.FAILED and job.error_code == "API"
    assert u3.instruments.replaced == 0 and u3.catalog.snapshot().instruments == before.instruments


async def test_refresh_empty_bonds_is_failure():
    only_etf = [li for li in LISTED if li.type == "ETF"]
    u3 = build_u3(source=FakeInstrumentSource(listed=only_etf))
    job = await u3.jobs.wait((await u3.catalog.start_refresh()).id)
    assert job.status is JobStatus.FAILED and u3.instruments.replaced == 0


async def test_refresh_needs_key_br_cat_06():
    u3 = build_u3(catalog_key=False)
    assert not u3.catalog.key_set
    with pytest.raises(CatalogKeyMissingError):
        await u3.catalog.start_refresh()


def test_refresh_tradable_broker_u2():
    u3 = build_u3()
    u3.catalog.refresh_tradable(["A069500", BOND], T0)
    snap = u3.catalog.snapshot()
    assert snap.tradable_codes == {"069500", BOND} and snap.meta.tradable_source is TradableSource.BROKER


def test_search_and_get():
    u3 = build_u3()
    assert [i.code for i in u3.catalog.search_tradable("S&P")] == ["360750"]
    assert u3.catalog.get("A069500").name == "KODEX 200"
