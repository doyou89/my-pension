"""U3 서비스 조립 픽스처 — 가짜 P2 · P3 · 타이머 + 메모리 저장소 (외부 호출 없음, RNFR-MNT-04)."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from pension_manager.core.services.jobs import JobRunner
from pension_manager.recommendation.domain.catalog import CatalogMeta
from pension_manager.recommendation.services.catalog import CatalogService
from pension_manager.recommendation.services.recommendation import RecommendationService
from pension_manager.recommendation.services.target_portfolio import TargetPortfolioService
from tests.fakes.clock import FixedClock
from tests.fakes.data import T0
from tests.fakes.instruments import PRICE_DATE, FakeInstrumentSource, instruments
from tests.fakes.llm import (
    FakeLlm,
    FakeTimer,
    MemoryCounterRepository,
    MemoryInstrumentRepository,
    MemoryRecordRepository,
    MemoryTargetRepository,
)
from tests.fakes.memory_repos import (
    MemoryAssetClassRepository,
    MemoryClassificationRepository,
    MemoryJobRepository,
    MemorySnapshotRepository,
)


@dataclass
class U3:
    llm: FakeLlm
    timer: FakeTimer
    clock: FixedClock
    jobs: JobRunner
    snapshots: MemorySnapshotRepository
    classifications: MemoryClassificationRepository
    asset_classes: MemoryAssetClassRepository
    instruments: MemoryInstrumentRepository
    records: MemoryRecordRepository
    targets: MemoryTargetRepository
    counter: MemoryCounterRepository
    source: FakeInstrumentSource
    catalog: CatalogService
    rec: RecommendationService
    tp: TargetPortfolioService


def build_u3(
    llm: FakeLlm | None = None,
    *,
    key_set: bool = True,
    catalog_items=None,
    source: FakeInstrumentSource | None = None,
    catalog_key: bool = True,
    timeout_s: int = 180,
) -> U3:
    clock = FixedClock()
    llm = llm or FakeLlm()
    if llm.timer is None:
        llm.timer = FakeTimer()
    timer = llm.timer  # 가짜 LLM 과 서비스가 같은 시계를 씀
    jobs = JobRunner(MemoryJobRepository(), clock)
    snapshots = MemorySnapshotRepository()
    classifications = MemoryClassificationRepository()
    asset_classes = MemoryAssetClassRepository()
    items = instruments() if catalog_items is None else catalog_items
    meta = CatalogMeta(T0, T0, price_date=PRICE_DATE) if items else None
    inst_repo = MemoryInstrumentRepository(items, meta)
    records = MemoryRecordRepository()
    targets = MemoryTargetRepository(classifications)
    counter = MemoryCounterRepository()
    source = source or FakeInstrumentSource()
    catalog = CatalogService(inst_repo, source if catalog_key else None, jobs, clock, 600)
    rec = RecommendationService(
        llm=llm,
        key_set=key_set,
        records=records,
        counter=counter,
        catalog=catalog,
        targets=targets,
        snapshots=snapshots,
        classifications=classifications,
        asset_classes=asset_classes,
        jobs=jobs,
        clock=clock,
        timeout_s=timeout_s,
        timer=timer,
    )
    tp = TargetPortfolioService(targets, records, catalog, snapshots, classifications, asset_classes, clock)
    return U3(
        llm,
        timer,
        clock,
        jobs,
        snapshots,
        classifications,
        asset_classes,
        inst_repo,
        records,
        targets,
        counter,
        source,
        catalog,
        rec,
        tp,
    )


@pytest.fixture
def u3() -> U3:
    return build_u3()


FORM = {"target_risk_pct": "60", "profile": "NEUTRAL", "min_count": "3", "max_count": "8"}
