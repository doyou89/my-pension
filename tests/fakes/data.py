"""테스트 공용 데이터 — 기본 자산군 (DB 초기값과 같은 id 순서)."""

from __future__ import annotations

from datetime import UTC, datetime

from pension_manager.core.domain.classification import BUILTIN_ASSET_CLASSES
from pension_manager.core.domain.models import AssetClass, Holding, Kind, Snapshot, Source

T0 = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)


def builtin_classes() -> list[AssetClass]:
    return [
        AssetClass(id=i, name=name, builtin=True, default_risk=risk, sort_order=order)
        for i, (name, risk, order) in enumerate(BUILTIN_ASSET_CLASSES, start=1)
    ]


def class_id(name: str) -> int:
    return next(ac.id for ac in builtin_classes() if ac.name == name)


def etf(code: str, qty: int, price: int, avg: int | None = None, name: str | None = None) -> Holding:
    return Holding(code=code, name=name or code, kind=Kind.ETF, quantity=qty, price=price, avg_price=avg)


def snapshot(
    *holdings: Holding, cash: int = 0, at: datetime = T0, source: Source = Source.MANUAL
) -> Snapshot:
    return Snapshot(taken_at=at, source=source, holdings=tuple(holdings), cash=cash)
