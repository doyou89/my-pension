"""종목 목록 테스트 데이터 + 가짜 P3 (InstrumentSourcePort)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from pension_manager.core.ports.external import ListedInstrument, SourceUnavailableError
from pension_manager.recommendation.domain.catalog import (
    CatalogMeta,
    CatalogSnapshot,
    Instrument,
    make_instrument,
)
from tests.fakes.data import T0

PRICE_DATE = date(2026, 11, 26)

# 예시 1 · 3 · 6 의 종목 (ETF A · C, 국채 B, 레버리지)
LISTED: list[ListedInstrument] = [
    ListedInstrument(
        "A069500",
        "KODEX 200",
        "ETF",
        isin="KR7069500007",
        underlying_index="코스피 200",
        close_price=50_000,
        price_date=PRICE_DATE,
        change_rate=Decimal("0.52"),
        net_assets=6_000_000_000_000,
    ),
    ListedInstrument(
        "360750",
        "TIGER 미국S&P500",
        "ETF",
        underlying_index="S&P 500",
        close_price=21_000,
        price_date=PRICE_DATE,
        change_rate=Decimal("-0.31"),
        net_assets=4_000_000_000_000,
    ),
    ListedInstrument(
        "148070",
        "KOSEF 국고채10년",
        "ETF",
        underlying_index="KTB 10Y",
        close_price=110_000,
        price_date=PRICE_DATE,
    ),
    ListedInstrument("132030", "KODEX 골드선물(H)", "ETF", close_price=15_000, price_date=PRICE_DATE),
    ListedInstrument("122630", "KODEX 레버리지", "ETF", close_price=20_000, price_date=PRICE_DATE),
    ListedInstrument("114800", "KODEX 인버스", "ETF", close_price=4_000, price_date=PRICE_DATE),
    ListedInstrument(
        "KR1035010A12",
        "국고02750-2706(22-4)",
        "BOND",
        isin="KR1035010A12",
        close_price=9_950,
        price_date=PRICE_DATE,
        yield_rate=Decimal("2.85"),
        maturity="2027-06",
    ),
    ListedInstrument(
        "KR6012341234",
        "국민주택1종25-11",
        "BOND",
        isin="KR6012341234",
        close_price=9_000,
        price_date=PRICE_DATE,
    ),
]


def instruments() -> list[Instrument]:
    out = []
    for li in LISTED:
        inst = make_instrument(
            code=li.code,
            name=li.name,
            source_type=li.type,
            isin=li.isin,
            underlying_index=li.underlying_index,
            close_price=li.close_price,
            price_date=li.price_date,
            change_rate=li.change_rate,
            net_assets=li.net_assets,
            yield_rate=li.yield_rate,
            maturity=li.maturity,
        )
        if inst is not None:
            out.append(inst)
    return out


def catalog(items: list[Instrument] | None = None, *, refreshed_days_ago: int = 1) -> CatalogSnapshot:
    items = instruments() if items is None else items
    at = T0 - timedelta(days=refreshed_days_ago)
    return CatalogSnapshot(
        instruments={i.code: i for i in items},
        meta=CatalogMeta(listed_refreshed_at=at, tradable_refreshed_at=at, price_date=PRICE_DATE),
        now=T0,
    )


class FakeInstrumentSource:
    """가짜 P3: 정해 둔 목록을 돌려주거나 오류를 냄."""

    def __init__(self, listed: list[ListedInstrument] | None = None, error: str | None = None) -> None:
        self.listed = LISTED if listed is None else listed
        self.error = error
        self.calls = 0

    async def fetch_listed(self, progress) -> list[ListedInstrument]:
        self.calls += 1
        progress("ETF 1/1 페이지 · 채권 1/1 페이지")
        if self.error:
            raise SourceUnavailableError(self.error, "공공데이터포털 오류")
        return list(self.listed)
