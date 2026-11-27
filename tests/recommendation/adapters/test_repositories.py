"""U3 SQLite 저장소 테스트 (임시 DB, 스키마 적용)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from pension_manager.core.adapters.db import Database
from pension_manager.core.adapters.repositories import SqliteClassificationRepository
from pension_manager.core.adapters.schema import SchemaMigrator
from pension_manager.core.domain.models import (
    Classification,
    Kind,
    Profile,
    RecommendationRequest,
    Risk,
    Severity,
    SourceLink,
    TargetOrigin,
    TargetPortfolio,
    Violation,
    WeightLine,
)
from pension_manager.recommendation.adapters.repositories import (
    SqliteInstrumentRepository,
    SqliteRecommendationRecordRepository,
    SqliteRequestCounterRepository,
    SqliteTargetPortfolioRepository,
    register_schema,
)
from pension_manager.recommendation.domain.catalog import CatalogMeta, TradableSource
from pension_manager.recommendation.domain.draft import (
    Attempt,
    Failure,
    RecommendationRecord,
    RecStatus,
    normalize,
)
from pension_manager.recommendation.domain.usage import Usage
from tests.fakes.data import T0, builtin_classes, class_id
from tests.fakes.instruments import PRICE_DATE, catalog, instruments
from tests.fakes.llm import good_raw

FORBIDDEN_COLUMN_WORDS = (
    "password",
    "api_key",
    "apikey",
    "account_no",
    "account",
    "secret",
    "token",
    "service_key",
)


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "data" / "pension.db")
    migrator = SchemaMigrator(database)
    migrator.register_core()
    register_schema(migrator)
    assert ("recommendation", 1) in migrator.apply()
    return database


def test_no_forbidden_columns(db):
    """NFR-12 · RNFR-SEC-02: 스키마에 키 · 비밀 값을 담는 열이 없음."""
    with db.connection() as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        columns = [c[1].lower() for t in tables for c in conn.execute(f"PRAGMA table_info({t})")]
    assert "llm_request_count" in tables and "target_line" in tables
    assert not [c for c in columns if any(w in c for w in FORBIDDEN_COLUMN_WORDS)]


def test_instrument_replace_all_and_meta(db):
    """RNP-06 · RLC-11: 종목 목록 · 종가 · 기준일을 트랜잭션 1개로 통째로 바꿈."""
    repo = SqliteInstrumentRepository(db)
    assert repo.all() == [] and repo.meta() is None
    meta = CatalogMeta(T0, T0, TradableSource.RULE, PRICE_DATE)
    repo.replace_all(instruments(), meta)
    loaded = {i.code: i for i in repo.all()}
    assert loaded == {i.code: i for i in instruments()}
    assert repo.meta() == meta
    repo.replace_all(instruments()[:2], replace(meta, listed_refreshed_at=T0 + timedelta(days=1)))
    assert len(repo.all()) == 2 and repo.meta().listed_refreshed_at == T0 + timedelta(days=1)


def test_instrument_set_tradable_broker(db):
    """BR-CAT-04 · RLC-11: 매수 가능 목록 반영 (매수 가능 = 상장 ∩ 목록)."""
    repo = SqliteInstrumentRepository(db)
    repo.replace_all(instruments(), CatalogMeta(T0, T0, TradableSource.RULE, PRICE_DATE))
    repo.set_tradable(["069500", "122630"], T0 + timedelta(hours=1), TradableSource.BROKER)
    tradable = {i.code for i in repo.all() if i.tradable}
    assert tradable == {"069500"}  # 레버리지는 계속 제외
    assert repo.meta().tradable_source is TradableSource.BROKER and repo.meta().listed_refreshed_at == T0


def _record(n: int = 1, job: str = "job1") -> RecommendationRecord:
    draft, _ = normalize(good_raw([SourceLink("기사", "https://x.kr")]), catalog(), {}, builtin_classes())
    return RecommendationRecord(
        request=RecommendationRequest(Decimal("60.00"), Profile.ACTIVE, "배당", "중국", "요청 원문", 2, 9),
        provider="claude",
        model="claude-opus-5-5",
        requested_at=T0,
        status=RecStatus.VIOLATIONS,
        attempts=(
            Attempt(1, None, (Violation("BR-REC-03", "response", "응답 형식 오류: x"),), "x", "다시"),
            Attempt(2, draft, (Violation("BR-REC-08", "count", "종목 수", Severity.CONDITION),)),
        ),
        final_attempt=2,
        failure=None,
        price_date=PRICE_DATE,
        usage=Usage(80_000, 2_000, 3, 5, Decimal("0.41")),
        finished_at=T0 + timedelta(seconds=30),
        job_id=job,
    )


def test_record_roundtrip_and_by_job(db):
    """RLC-11: 추천 기록 저장 · 읽기 (작업 ID 로 찾기)."""
    repo = SqliteRecommendationRecordRepository(db)
    saved = repo.save(_record())
    assert saved.id == 1 and replace(saved, id=None) == _record()
    assert repo.by_job("job1") == saved and repo.by_job("none") is None
    failed = replace(
        _record(job="job2"), status=RecStatus.FAILED, final_attempt=None, failure=Failure("QUOTA", "한도")
    )
    assert repo.save(failed).failure == Failure("QUOTA", "한도")


def test_record_keeps_latest_20(db):
    """RLC-11 · RNFR-SCAL-01: 추천 기록은 최근 20건만 남김."""
    repo = SqliteRecommendationRecordRepository(db)
    for i in range(22):
        repo.save(_record(job=f"j{i}"))
    recent = repo.recent()
    assert len(recent) == 20 and recent[0].job_id == "j21" and repo.by_job("j1") is None


def test_target_confirm_with_classifications_and_history(db):
    """BR-TP-04 · 05, BR-RISK-U3-04 (US-13-AC2 · AC6): 확정 + 분류 저장, 이력 보관."""
    repo = SqliteTargetPortfolioRepository(db)
    classes = SqliteClassificationRepository(db)
    tp = TargetPortfolio(
        lines=(
            WeightLine("069500", "KODEX 200", Decimal("40.00"), Risk.RISK, Kind.ETF, "국내주식 ETF", "이유"),
            WeightLine("KR1035010A12", "국고", Decimal("0"), Risk.SAFE, Kind.BOND, "국채", ""),
        ),
        cash_weight_pct=Decimal("60.00"),
        confirmed_at=T0,
        origin=TargetOrigin.RECOMMEND,
        recommendation_id=7,
        strategy_summary="요약",
        sources=(SourceLink("기사", "https://x.kr"),),
        price_date=date(2026, 11, 26),
        target_risk_pct=Decimal("60.00"),
    )
    change = Classification("069500", class_id("해외주식 ETF"), Risk.RISK, T0)
    saved = repo.confirm(tp, [change])
    assert replace(saved, id=None) == tp and saved.lines[1].weight_pct == 0  # 0% 줄도 저장
    assert classes.get_all()["069500"].asset_class_id == class_id("해외주식 ETF")
    second = repo.confirm(replace(tp, confirmed_at=T0 + timedelta(days=1), origin=TargetOrigin.MANUAL), [])
    assert repo.current().id == second.id and [p.id for p in repo.history()] == [second.id, saved.id]
    assert repo.get(saved.id).origin is TargetOrigin.RECOMMEND and repo.get(99) is None


def test_target_confirm_is_atomic(db):
    """BR-TP-04 · BR-RISK-U3-04: 분류 저장이 실패하면 확정도 저장되지 않음 (트랜잭션 1개)."""
    repo = SqliteTargetPortfolioRepository(db)
    tp = TargetPortfolio(lines=(), cash_weight_pct=Decimal(100), confirmed_at=T0)
    bad = Classification("X", 9999, Risk.RISK, T0)  # 없는 자산군 → 외래 키 오류
    with pytest.raises(Exception):  # noqa: B017
        repo.confirm(tp, [bad])
    assert repo.current() is None


def test_request_counter_increment_and_prune(db):
    """RNP-16: 날짜 · 제공자별 요청 수 집계, 30일 지난 줄 삭제."""
    repo = SqliteRequestCounterRepository(db)
    day = date(2026, 11, 27)
    assert repo.count(day, "gemini") == 0
    assert repo.increment(day, "gemini") == 1 and repo.increment(day, "gemini") == 2
    assert repo.increment(day, "claude") == 1 and repo.count(day, "gemini") == 2
    old = day - timedelta(days=40)
    repo.increment(old, "gemini")
    repo.increment(day, "gemini")
    assert repo.count(old, "gemini") == 0  # 30일 지난 줄은 지움
