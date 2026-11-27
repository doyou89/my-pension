"""종목 목록 서비스 (C11) — F9 목록 갱신, 검색, 매수 가능 판정. BR-CAT-01 ~ 08."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.domain.models import Job, JobKind
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.external import InstrumentSourcePort, SourceUnavailableError
from pension_manager.core.services.jobs import JobContext, JobFailed, JobRunner
from pension_manager.recommendation.domain import catalog as cat
from pension_manager.recommendation.domain.catalog import (
    CatalogMeta,
    CatalogSnapshot,
    Instrument,
    TradableSource,
)

from .repositories import InstrumentRepository

log = get_logger("recommendation.catalog")

CATALOG_FAILURE_TEXTS = {
    "NO_KEY": "공공데이터포털 인증키가 설정되지 않았습니다",
    "NETWORK": "공공데이터포털에 연결할 수 없습니다 (네트워크)",
    "API": "공공데이터포털 API 오류가 발생했습니다",
    "FORMAT": "공공데이터포털 응답 형식 오류",
}


class CatalogKeyMissingError(Exception):
    """BR-CAT-06: 인증키가 없으면 갱신하지 않음."""


class CatalogService:
    def __init__(
        self,
        repo: InstrumentRepository,
        source: InstrumentSourcePort | None,
        jobs: JobRunner,
        clock: Clock,
        timeout_s: int,
    ) -> None:
        self.repo = repo
        self.source = source  # 인증키가 없으면 None
        self.jobs = jobs
        self.clock = clock
        self.timeout_s = timeout_s

    @property
    def key_set(self) -> bool:
        return self.source is not None

    def snapshot(self) -> CatalogSnapshot:
        items = self.repo.all()
        return CatalogSnapshot(
            instruments={i.code: i for i in items},
            meta=self.repo.meta() or CatalogMeta(),
            now=self.clock.now(),
        )

    def search_tradable(self, query: str) -> list[Instrument]:
        """BR-CAT-08."""
        return cat.search(self.snapshot(), query)

    def get(self, code: str) -> Instrument | None:
        return self.snapshot().get(code)

    def running_job(self) -> Job | None:
        running = self.jobs.repo.running(frozenset({JobKind.CATALOG}))
        return running[0] if running else None

    async def start_refresh(self) -> Job:
        """BR-CAT-06: 사용자가 누를 때만. 같은 작업이 실행 중이면 그 작업 (BR-JOB-01)."""
        if not self.key_set:
            raise CatalogKeyMissingError(CATALOG_FAILURE_TEXTS["NO_KEY"])
        return await self.jobs.start(
            JobKind.CATALOG, self.refresh_listed, self.timeout_s, "종목 목록 받는 중"
        )

    async def refresh_listed(self, ctx: JobContext) -> dict:
        """F9: ETF · 국채를 모두 받아야 목록을 통째로 바꿈. 하나라도 실패하면 이전 목록 그대로 (BR-CAT-02)."""
        assert self.source is not None
        try:
            listed = await self.source.fetch_listed(ctx.report)
        except SourceUnavailableError as exc:
            message = str(exc) if exc.reason == "API" and str(exc) != exc.reason else None
            raise JobFailed(
                exc.reason, message or CATALOG_FAILURE_TEXTS.get(exc.reason, "목록 갱신 실패")
            ) from None
        instruments: dict[str, Instrument] = {}
        for li in listed:
            inst = cat.make_instrument(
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
            if inst is not None and inst.code not in instruments:
                instruments[inst.code] = inst
        snap = CatalogSnapshot(instruments=instruments)
        if snap.etf_count == 0 or snap.bond_count == 0:
            raise JobFailed("API", "ETF · 국채 목록 중 비어 있는 것이 있어 갱신하지 않았습니다")
        now = self.clock.now()
        price_date = cat.latest_price_date(instruments.values())
        self.repo.replace_all(
            list(instruments.values()), CatalogMeta(now, now, TradableSource.RULE, price_date)
        )
        result = {
            "etf": snap.etf_count,
            "bond": snap.bond_count,
            "tradable": len(snap.tradable),
            "price_date": price_date.isoformat() if price_date else None,
        }
        log.info(
            "종목 목록 갱신: ETF %d · 국채 %d · 매수 가능 %d",
            result["etf"],
            result["bond"],
            result["tradable"],
        )
        return result

    def refresh_tradable(self, codes: Iterable[str], at: datetime) -> None:
        """U2 이후: 삼성증권 화면에서 읽은 매수 가능 목록 반영 (tradable_source = BROKER)."""
        self.repo.set_tradable({cat.standard_code(c) for c in codes}, at, TradableSource.BROKER)
