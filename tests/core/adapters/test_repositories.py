"""Repository · 스키마 · DB — CNFR-REL-05, BR-HIST-02, NP-14 · NP-23, US-07-AC2."""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from decimal import Decimal

import pytest

from pension_manager.core.adapters.db import Database
from pension_manager.core.adapters.repositories import (
    SqliteAssetClassRepository,
    SqliteClassificationRepository,
    SqliteJobRepository,
    SqliteSnapshotRepository,
)
from pension_manager.core.adapters.schema import SchemaMigrator, _split_sql
from pension_manager.core.domain.classification import BUILTIN_ASSET_CLASSES
from pension_manager.core.domain.models import (
    BROWSER_JOB_KINDS,
    Classification,
    Holding,
    Job,
    JobKind,
    JobStatus,
    Kind,
    Risk,
    Snapshot,
    Source,
)
from tests.fakes.data import T0, class_id, etf, snapshot

FORBIDDEN_COLUMN_WORDS = ("password", "api_key", "apikey", "account_no", "account", "secret", "token")


def test_snapshot_round_trip(db):
    repo = SqliteSnapshotRepository(db)
    bond = Holding(
        "KR1035010A12",
        "국고채",
        Kind.BOND,
        20_000_000,
        eval_amount_override=14_110_000,
        cost_override=17_000_000,
        reported_return=Decimal("-0.1934"),
    )
    saved = repo.save(
        snapshot(etf("A111110", 2000, 10_500, avg=11_250), bond, cash=123_450, source=Source.CSV)
    )
    assert saved.id is not None
    loaded = repo.latest()
    assert loaded == saved
    assert loaded.holdings[1].reported_return == Decimal("-0.1934")
    assert loaded.taken_at == T0


def test_latest_rule_taken_at_then_id(db):
    """BR-HIST-02: taken_at 최신, 같으면 id 큰 것."""
    repo = SqliteSnapshotRepository(db)
    repo.save(snapshot(cash=1, at=T0 + timedelta(hours=1)))
    repo.save(snapshot(cash=2, at=T0))
    third = repo.save(snapshot(cash=3, at=T0 + timedelta(hours=1)))
    assert repo.latest().id == third.id
    assert [s.cash for s in repo.history()] == [3, 1, 2]
    assert len(repo.history(limit=2)) == 2


def test_snapshot_save_is_atomic(db):
    """CNFR-REL-05: 보유 종목 저장 중 오류 → 스냅샷 행도 남지 않음 (중복 코드로 PK 위반 유도)."""
    repo = SqliteSnapshotRepository(db)
    bad = Snapshot(taken_at=T0, source=Source.MANUAL, holdings=(etf("A", 1, 1), etf("A", 2, 2)), cash=0)
    with pytest.raises(sqlite3.IntegrityError):
        repo.save(bad)
    assert repo.latest() is None
    with db.connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0] == 0


def test_latest_holding_for_past_code(db):
    repo = SqliteSnapshotRepository(db)
    repo.save(snapshot(etf("OLD", 1, 100, name="옛 ETF"), at=T0))
    repo.save(snapshot(etf("NEW", 1, 100), at=T0 + timedelta(days=1)))
    assert repo.latest_holding("OLD").name == "옛 ETF"
    assert repo.latest_holding("NONE") is None


def test_classification_repo(db, clock):
    """US-07-AC2: 저장된 분류는 종목코드 기준으로 유지 · 갱신 · 삭제."""
    repo = SqliteClassificationRepository(db)
    repo.upsert(Classification("C", class_id("채권 ETF"), Risk.SAFE, clock.now()))
    repo.upsert(Classification("C", class_id("해외주식 ETF"), Risk.RISK, clock.now()))
    got = repo.get_all()["C"]
    assert got.asset_class_id == class_id("해외주식 ETF") and got.risk is Risk.RISK
    assert repo.count_using(class_id("해외주식 ETF")) == 1
    repo.delete("C")
    assert repo.get_all() == {}


def test_asset_class_seed_and_user_class(db):
    """BR-CL-10: 기본 자산군 8개 (코드 정의와 같음), 사용자 자산군 추가 · 삭제, 기본은 삭제 안 됨."""
    repo = SqliteAssetClassRepository(db)
    assert [(a.name, a.default_risk, a.sort_order) for a in repo.list()] == list(BUILTIN_ASSET_CLASSES)
    reits = repo.add("리츠", Risk.RISK)
    assert repo.get(reits.id).sort_order == 9 and not reits.builtin
    repo.delete(reits.id)
    repo.delete(1)
    assert repo.get(reits.id) is None and repo.get(1) is not None


def test_job_repo(db, clock):
    repo = SqliteJobRepository(db)
    job = Job("j1", JobKind.COLLECT, JobStatus.RUNNING, "시작", clock.now(), 10)
    repo.save(job)
    assert repo.running(BROWSER_JOB_KINDS)[0].id == "j1"
    assert repo.running(frozenset()) == []
    done = Job(
        "j1",
        JobKind.COLLECT,
        JobStatus.DONE,
        "완료",
        clock.now(),
        10,
        finished_at=clock.now(),
        result={"snapshot_id": 3},
    )
    repo.save(done)
    assert repo.get("j1").result == {"snapshot_id": 3} and repo.get("j1").status is JobStatus.DONE
    assert repo.get("nope") is None


def test_job_fail_running_and_prune(db, clock):
    """BR-JOB-04 · 06."""
    repo = SqliteJobRepository(db)
    for i in range(25):
        clock.advance(seconds=1)
        repo.save(Job(f"d{i}", JobKind.RECOMMEND, JobStatus.DONE, "완료", clock.now(), 10))
    repo.save(Job("r", JobKind.RECOMMEND, JobStatus.RUNNING, "진행", clock.now(), 10))
    assert repo.fail_running("APP_RESTART", "앱 재시작으로 중단됨") == 1
    assert repo.get("r").status is JobStatus.FAILED and repo.get("r").error_code == "APP_RESTART"
    repo.prune(JobKind.RECOMMEND, 20)
    with db.connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM job").fetchone()[0] == 20


def test_schema_apply_is_idempotent(tmp_path):
    """CNFR-MAINT-06 · NP-23: 빈 DB 적용, 다시 적용해도 변화 없음, 다음 버전만 추가 적용."""
    database = Database(tmp_path / "x.db")
    m = SchemaMigrator(database)
    m.register_core()
    assert m.apply() == [("core", 1)]
    assert m.apply() == []
    m.register("recommendation", 1, "CREATE TABLE rec_test (id INTEGER); -- 주석")
    assert m.apply() == [("recommendation", 1)]
    assert m.current_versions() == {"core": 1, "recommendation": 1}
    with pytest.raises(ValueError):
        m.register("nope", 1, "")


def test_schema_failure_rolls_back(tmp_path):
    database = Database(tmp_path / "y.db")
    m = SchemaMigrator(database)
    m.register("core", 1, "CREATE TABLE a (id INTEGER); CREATE TABLE a (id INTEGER)")
    with pytest.raises(sqlite3.OperationalError):
        m.apply()
    assert m.current_versions() == {}


def test_split_sql_ignores_comments():
    assert _split_sql("-- x\nA;\n\nB;") == ["A", "B"]


def test_no_forbidden_columns(db):
    """NP-14 · CNFR-SEC-03: 로그인 정보 · API 키 · 계좌번호 열이 없음."""
    with db.connection() as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        columns = [c[1].lower() for t in tables for c in conn.execute(f"PRAGMA table_info({t})")]
    assert columns
    assert not [c for c in columns if any(w in c for w in FORBIDDEN_COLUMN_WORDS)]


def test_db_pragmas_and_integrity(db, tmp_path):
    """NP-01: WAL · busy_timeout · 외래 키, LC-06 무결성 검사."""
    with db.connection() as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert db.check_integrity()
    assert Database(tmp_path / "missing.db").check_integrity()
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"this is not a sqlite database" * 100)
    assert not Database(broken).check_integrity()
