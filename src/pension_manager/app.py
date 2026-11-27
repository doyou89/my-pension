"""실행기 · 조립 (LC-11, C19) — Composition Root.

시작 순서 (NP-03): ① 설정 → ② 로그 → ③ DB 무결성 → ④ 스키마 → ⑤ 오늘 백업
→ ⑥ RUNNING 작업 정리 → ⑦ 서버 · 브라우저
"""

from __future__ import annotations

import socket
import sys
import threading
import webbrowser

from fastapi import FastAPI

from pension_manager.collection.adapters.browser import BrowserLauncher
from pension_manager.collection.adapters.samsung import PlaywrightCollector
from pension_manager.collection.adapters.selectors import SELECTORS
from pension_manager.collection.services.collection import CollectionService
from pension_manager.collection.web.routes import CollectionWeb, install_collection
from pension_manager.core.adapters.backup import BackupManager
from pension_manager.core.adapters.db import Database
from pension_manager.core.adapters.logging_setup import get_logger, setup_logging
from pension_manager.core.adapters.repositories import (
    SqliteAssetClassRepository,
    SqliteClassificationRepository,
    SqliteJobRepository,
    SqliteSnapshotRepository,
)
from pension_manager.core.adapters.schema import SchemaMigrator
from pension_manager.core.adapters.settings import HOST, Settings
from pension_manager.core.domain.formatting import KST
from pension_manager.core.ports.clock import Clock, SystemClock
from pension_manager.core.ports.external import BrokerageCollectorPort
from pension_manager.core.services.holdings_query import HoldingsQueryService
from pension_manager.core.services.jobs import JobRunner
from pension_manager.core.services.snapshot_input import SnapshotInputService
from pension_manager.core.web.shell import CoreServices, create_db_corrupt_app, create_web_app
from pension_manager.rebalance.services.plan import PlanService
from pension_manager.rebalance.web.routes import RebalanceWeb, install_rebalance
from pension_manager.recommendation.adapters.data_go_kr import DataGoKrClient
from pension_manager.recommendation.adapters.llm.factory import RecommenderSelector
from pension_manager.recommendation.adapters.repositories import (
    SqliteInstrumentRepository,
    SqliteLlmSelectionRepository,
    SqliteRecommendationRecordRepository,
    SqliteRequestCounterRepository,
    SqliteTargetPortfolioRepository,
    register_schema,
)
from pension_manager.recommendation.services.catalog import CatalogService
from pension_manager.recommendation.services.recommendation import RecommendationService
from pension_manager.recommendation.services.target_portfolio import TargetPortfolioService
from pension_manager.recommendation.web.routes import RecommendationWeb, install_recommendation

log = get_logger("app")


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    collector: BrokerageCollectorPort | None = None,
) -> FastAPI:
    """collector: 테스트에서 가짜 P1 을 넣는 자리 (없으면 설치된 Edge 에 붙는 Playwright 수집기)."""
    settings = settings or Settings()  # ①
    clock = clock or SystemClock()
    setup_logging(settings.log_dir, settings.secret_values())  # ②
    db = Database(settings.db_path)
    backups = BackupManager(settings.db_path, settings.backup_dir, clock)

    if not db.check_integrity():  # ③ 손상 → 안내 화면만 (Q3 A), ④ ~ ⑥ 하지 않음
        log.error("DB 파일 손상: %s — 백업 복구 안내 화면으로 시작합니다", settings.db_path)
        return create_db_corrupt_app(backups.latest_backup_date())

    migrator = SchemaMigrator(db)  # ④
    migrator.register_core()
    register_schema(migrator)  # U3
    for unit, version in migrator.apply():
        log.info("스키마 적용: %s v%d", unit, version)

    backups.run_daily()  # ⑤

    jobs = JobRunner(SqliteJobRepository(db), clock)  # ⑥
    cleaned = jobs.cleanup_on_start()
    if cleaned:
        log.info("앱 재시작으로 중단된 작업 %d개 정리", cleaned)

    snapshots = SqliteSnapshotRepository(db)
    classifications = SqliteClassificationRepository(db)
    asset_classes = SqliteAssetClassRepository(db)
    services = CoreServices(
        settings=settings,
        snapshot_input=SnapshotInputService(snapshots, clock),
        holdings=HoldingsQueryService(snapshots, classifications, asset_classes, clock),
        jobs=jobs,
        clock=clock,
    )
    app = create_web_app(services)
    u3 = _recommendation(settings, db, jobs, clock, snapshots, classifications, asset_classes)
    install_recommendation(app, u3)
    plan = PlanService(snapshots, classifications, asset_classes, u3.tp, u3.catalog, clock)  # U4
    install_rebalance(app, RebalanceWeb(plan=plan))
    _collection(app, settings, services, clock, collector)  # U2
    return app


def _collection(app: FastAPI, settings: Settings, core: CoreServices, clock: Clock, collector) -> None:
    """U2 조립 (KLC-09): 설정 → 브라우저 실행기 → 수집기 (P1) → 서비스 → 화면.

    시작 때 브라우저를 띄우지 않음 — 사용자가 "잔고 수집" 을 누를 때 띄움.
    앱을 끝내도 수집용 브라우저 창은 닫지 않음 (사용자가 직접 닫음, 다음 실행 때 떠 있으면 다시 씀).
    """
    if collector is None:
        launcher = BrowserLauncher(
            port=settings.browser_debug_port,
            profile_dir=settings.browser_profile_dir,
            start_url=SELECTORS.start_url,
            browser_path=settings.browser_path,
        )
        collector = PlaywrightCollector(launcher, SELECTORS, clock)
    service = CollectionService(
        collector,
        core.snapshot_input,
        core.jobs,
        SELECTORS.columns,
        login_timeout_s=settings.login_timeout_s,
        collect_timeout_s=settings.collect_timeout_s,
    )
    install_collection(app, CollectionWeb(service=service, clock=clock))


def _recommendation(
    settings, db, jobs, clock, snapshots, classifications, asset_classes
) -> RecommendationWeb:
    """U3 조립: LLM 어댑터는 저장된 선택으로 그때그때 고름 (RNP-15, CR-1).

    공공데이터포털 클라이언트는 인증키가 있을 때만 만듦.

    시작 때 외부 호출은 하지 않음 (BR-FB-03).
    """
    catalog_key = settings.catalog_key()
    source = (
        DataGoKrClient(catalog_key, today=lambda: clock.now().astimezone(KST).date()) if catalog_key else None
    )
    catalog = CatalogService(SqliteInstrumentRepository(db), source, jobs, clock, settings.catalog_timeout_s)
    records = SqliteRecommendationRecordRepository(db)
    selections = SqliteLlmSelectionRepository(db)  # 설정 화면에서 고른 제공자 · 모델 (CR-1)
    targets = SqliteTargetPortfolioRepository(db)
    rec = RecommendationService(
        llm=None,  # CR-1: 어댑터는 추천 · 연결 확인 때 저장된 선택으로 고름 (selector)
        key_set=None,
        records=records,
        counter=SqliteRequestCounterRepository(db),
        catalog=catalog,
        targets=targets,
        snapshots=snapshots,
        classifications=classifications,
        asset_classes=asset_classes,
        jobs=jobs,
        clock=clock,
        timeout_s=settings.recommend_timeout_s,
        selector=RecommenderSelector(settings, selections),
        selections=selections,
    )
    tp = TargetPortfolioService(targets, records, catalog, snapshots, classifications, asset_classes, clock)
    return RecommendationWeb(rec=rec, tp=tp, catalog=catalog)


def find_port(preferred: int) -> int:
    """NP-18: 설정 포트가 사용 중이면 운영체제가 정해 주는 빈 포트."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((HOST, preferred))
            return sock.getsockname()[1]
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def main(argv: list[str] | None = None) -> None:
    """`uv run pension-manager` — 서버 시작 + 브라우저 열기 (CNFR-USE-01 · 02). 콘솔을 닫으면 종료."""
    import uvicorn

    args = sys.argv[1:] if argv is None else argv
    if "--help" in args or "-h" in args:
        print("사용법: pension-manager  (설정은 .env 또는 PM_* 환경 변수, README 참고)")
        return
    settings = Settings()
    app = create_app(settings)
    port = find_port(settings.port)
    url = f"http://{HOST}:{port}/"
    print(f"pension_manager 실행 중: {url}  (종료: 이 창을 닫거나 Ctrl+C)")
    if settings.open_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(app, host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
