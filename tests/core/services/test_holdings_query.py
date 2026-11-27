"""현황 조회 · 분류 서비스 — US-06-AC4, US-07-AC1 · AC2, BR-CL-05 ~ 09, BR-HIST-03."""

from __future__ import annotations

from datetime import timedelta

import pytest

from pension_manager.core.domain.models import AssetClass, Holding, Kind, Risk
from pension_manager.core.services.holdings_query import HoldingsQueryService
from tests.fakes.clock import FixedClock
from tests.fakes.data import T0, class_id, etf, snapshot
from tests.fakes.memory_repos import (
    MemoryAssetClassRepository,
    MemoryClassificationRepository,
    MemorySnapshotRepository,
)


@pytest.fixture
def svc():
    return HoldingsQueryService(
        MemorySnapshotRepository(),
        MemoryClassificationRepository(),
        MemoryAssetClassRepository(),
        FixedClock(),
    )


def test_us06_ac4_no_snapshot(svc):
    assert svc.current_view() is None and svc.snapshot_history() == [] and svc.list_classifications() == []


def test_current_view_and_history(svc):
    svc.snapshots.save(snapshot(etf("A", 10, 1_000), cash=500, at=T0))
    svc.snapshots.save(snapshot(etf("A", 20, 1_000), cash=0, at=T0 + timedelta(hours=1)))
    view = svc.current_view()
    assert view.total == 20_000
    assert [h.total for h in svc.snapshot_history()] == [20_000, 10_500]


def test_us07_ac1_and_ac2_classification_flow(svc):
    """US-07-AC1 기본값 → AC2 채권 ETF · 안전으로 변경 → 다음 스냅샷에도 적용 → 기본값으로 되돌리기."""
    svc.snapshots.save(
        snapshot(etf("ETFC", 10, 1_000), Holding("KRB", "국채", Kind.BOND, 10_000, price=10_000))
    )
    rows = {r.code: r for r in svc.list_classifications()}
    assert rows["ETFC"].effective.is_default and rows["ETFC"].effective.risk is Risk.RISK
    assert rows["KRB"].effective.asset_class.name == "국채" and rows["KRB"].effective.risk is Risk.SAFE

    assert svc.update_classification("ETFC", class_id("채권 ETF"), None) == []
    row = svc.classification_row("ETFC")
    assert row.effective.asset_class.name == "채권 ETF" and row.effective.risk is Risk.SAFE  # BR-CL-10
    svc.snapshots.save(snapshot(etf("ETFC", 20, 1_000), at=T0 + timedelta(days=1)))
    view = svc.current_view()
    assert view.rows[0].classification.risk is Risk.SAFE and view.risk.risk_amount == 0

    assert svc.update_classification("ETFC", class_id("채권 ETF"), Risk.RISK) == []
    assert svc.classification_row("ETFC").effective.risk is Risk.RISK
    svc.reset_classification("ETFC")
    assert svc.classification_row("ETFC").effective.is_default


def test_past_holdings_listed_when_classified(svc):
    """BR-CL-09: 지금은 없지만 분류를 저장한 과거 종목도 목록에 나옴."""
    svc.snapshots.save(snapshot(etf("OLD", 1, 100), at=T0))
    svc.update_classification("OLD", class_id("해외주식 ETF"), None)
    svc.snapshots.save(snapshot(etf("NEW", 1, 100), at=T0 + timedelta(days=1)))
    rows = svc.list_classifications()
    assert [(r.code, r.held_now) for r in rows] == [("NEW", True), ("OLD", False)]
    svc.classifications.upsert(svc.classifications.get_all()["OLD"].__class__("GHOST", 1, Risk.RISK, T0))
    assert "GHOST" not in [r.code for r in svc.list_classifications()]


def test_update_rejects_cash_unknown_class_and_unknown_code(svc):
    """BR-CL-05 · 09."""
    svc.snapshots.save(snapshot(etf("A", 1, 100)))
    assert svc.update_classification("A", class_id("현금"), None)[0].rule == "BR-CL-05"
    assert svc.update_classification("A", 999, None)[0].rule == "BR-CL-05"
    assert svc.update_classification("NOPE", 1, None)[0].rule == "BR-CL-09"


def test_asset_class_add_delete(svc):
    """BR-CL-06 · 07 · 10."""
    added = svc.add_asset_class("  리츠  ", Risk.RISK)
    assert isinstance(added, AssetClass) and added.name == "리츠"
    assert svc.add_asset_class("리츠", Risk.SAFE)[0].rule == "BR-CL-06"
    svc.snapshots.save(snapshot(etf("R", 1, 100)))
    svc.update_classification("R", added.id, None)
    assert svc.delete_asset_class(added.id)[0].rule == "BR-CL-07"
    svc.reset_classification("R")
    assert svc.delete_asset_class(added.id) == []
    assert svc.delete_asset_class(1)[0].rule == "BR-CL-07"
    assert len(svc.list_asset_classes()) == 8
