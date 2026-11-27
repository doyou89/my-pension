"""SQLite 저장소 (LC-03, C17 U1 테이블) — 매개변수 SQL 만 사용 (CNFR-SEC-06, NP-15)."""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal

from pension_manager.core.domain.models import (
    AssetClass,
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

from .db import Database, from_db_time, to_db_time

_HOLDING_COLS = (
    "code, name, kind, quantity, price, avg_price, eval_amount_override, cost_override, "
    "reported_eval_amount, reported_pnl, reported_return"
)


def _holding(row: sqlite3.Row) -> Holding:
    return Holding(
        code=row["code"],
        name=row["name"],
        kind=Kind(row["kind"]),
        quantity=row["quantity"],
        price=row["price"],
        avg_price=row["avg_price"],
        eval_amount_override=row["eval_amount_override"],
        cost_override=row["cost_override"],
        reported_eval_amount=row["reported_eval_amount"],
        reported_pnl=row["reported_pnl"],
        reported_return=None if row["reported_return"] is None else Decimal(row["reported_return"]),
    )


class SqliteSnapshotRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save(self, snapshot: Snapshot) -> Snapshot:
        """스냅샷 + 보유 종목 = 트랜잭션 1개 (CNFR-REL-05, NP-02)."""
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO snapshot (taken_at, source, cash) VALUES (?, ?, ?)",
                (to_db_time(snapshot.taken_at), snapshot.source.value, snapshot.cash),
            )
            snapshot_id = cur.lastrowid
            conn.executemany(
                f"INSERT INTO snapshot_holding (snapshot_id, seq, {_HOLDING_COLS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        snapshot_id,
                        seq,
                        h.code,
                        h.name,
                        h.kind.value,
                        h.quantity,
                        h.price,
                        h.avg_price,
                        h.eval_amount_override,
                        h.cost_override,
                        h.reported_eval_amount,
                        h.reported_pnl,
                        None if h.reported_return is None else str(h.reported_return),
                    )
                    for seq, h in enumerate(snapshot.holdings)
                ],
            )
        return Snapshot(
            id=snapshot_id,
            taken_at=snapshot.taken_at,
            source=snapshot.source,
            holdings=snapshot.holdings,
            cash=snapshot.cash,
        )

    def _load(self, conn: sqlite3.Connection, row: sqlite3.Row) -> Snapshot:
        holdings = tuple(
            _holding(h)
            for h in conn.execute(
                f"SELECT {_HOLDING_COLS} FROM snapshot_holding WHERE snapshot_id = ? ORDER BY seq",
                (row["id"],),
            )
        )
        return Snapshot(
            id=row["id"],
            taken_at=from_db_time(row["taken_at"]),
            source=Source(row["source"]),
            holdings=holdings,
            cash=row["cash"],
        )

    def latest(self) -> Snapshot | None:
        """BR-HIST-02: taken_at 최신, 같으면 id 큰 것 (색인 ix_snapshot_taken, NP-07)."""
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM snapshot ORDER BY taken_at DESC, id DESC LIMIT 1").fetchone()
            return None if row is None else self._load(conn, row)

    def history(self, limit: int = 20) -> list[Snapshot]:
        """BR-HIST-03: 최근 스냅샷부터."""
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM snapshot ORDER BY taken_at DESC, id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._load(conn, r) for r in rows]

    def latest_holding(self, code: str) -> Holding | None:
        """BR-CL-09: 과거에 보유했던 종목의 이름 · 종류 찾기."""
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {_HOLDING_COLS} FROM snapshot_holding h JOIN snapshot s ON s.id = h.snapshot_id "
                "WHERE h.code = ? ORDER BY s.taken_at DESC, s.id DESC LIMIT 1",
                (code,),
            ).fetchone()
            return None if row is None else _holding(row)


class SqliteClassificationRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_all(self) -> dict[str, Classification]:
        with self.db.connection() as conn:
            return {
                r["code"]: Classification(
                    code=r["code"],
                    asset_class_id=r["asset_class_id"],
                    risk=Risk(r["risk"]),
                    updated_at=from_db_time(r["updated_at"]),
                )
                for r in conn.execute("SELECT code, asset_class_id, risk, updated_at FROM classification")
            }

    def upsert(self, classification: Classification) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO classification (code, asset_class_id, risk, updated_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (code) DO UPDATE SET asset_class_id = excluded.asset_class_id, "
                "risk = excluded.risk, updated_at = excluded.updated_at",
                (
                    classification.code,
                    classification.asset_class_id,
                    classification.risk.value,
                    to_db_time(classification.updated_at),
                ),
            )

    def delete(self, code: str) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM classification WHERE code = ?", (code,))

    def count_using(self, asset_class_id: int) -> int:
        with self.db.connection() as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM classification WHERE asset_class_id = ?", (asset_class_id,)
            ).fetchone()[0]


def _asset_class(r: sqlite3.Row) -> AssetClass:
    return AssetClass(
        id=r["id"],
        name=r["name"],
        builtin=bool(r["builtin"]),
        default_risk=Risk(r["default_risk"]),
        sort_order=r["sort_order"],
    )


class SqliteAssetClassRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list(self) -> list[AssetClass]:
        with self.db.connection() as conn:
            return [
                _asset_class(r) for r in conn.execute("SELECT * FROM asset_class ORDER BY sort_order, id")
            ]

    def get(self, asset_class_id: int) -> AssetClass | None:
        with self.db.connection() as conn:
            r = conn.execute("SELECT * FROM asset_class WHERE id = ?", (asset_class_id,)).fetchone()
            return None if r is None else _asset_class(r)

    def add(self, name: str, default_risk: Risk) -> AssetClass:
        with self.db.transaction() as conn:
            order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM asset_class").fetchone()[0]
            cur = conn.execute(
                "INSERT INTO asset_class (name, builtin, default_risk, sort_order) VALUES (?, 0, ?, ?)",
                (name, default_risk.value, order),
            )
            return AssetClass(
                id=cur.lastrowid, name=name, builtin=False, default_risk=default_risk, sort_order=order
            )

    def delete(self, asset_class_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM asset_class WHERE id = ? AND builtin = 0", (asset_class_id,))


def _job(r: sqlite3.Row) -> Job:
    return Job(
        id=r["id"],
        kind=JobKind(r["kind"]),
        status=JobStatus(r["status"]),
        stage_message=r["stage_message"],
        started_at=from_db_time(r["started_at"]),
        timeout_s=r["timeout_s"],
        finished_at=from_db_time(r["finished_at"]),
        result=None if r["result"] is None else json.loads(r["result"]),
        error_code=r["error_code"],
        error_message=r["error_message"],
    )


class SqliteJobRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save(self, job: Job) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO job (id, kind, status, stage_message, started_at, finished_at, timeout_s, "
                "result, error_code, error_message) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET status = excluded.status, "
                "stage_message = excluded.stage_message, finished_at = excluded.finished_at, "
                "result = excluded.result, error_code = excluded.error_code, "
                "error_message = excluded.error_message",
                (
                    job.id,
                    job.kind.value,
                    job.status.value,
                    job.stage_message,
                    to_db_time(job.started_at),
                    None if job.finished_at is None else to_db_time(job.finished_at),
                    job.timeout_s,
                    None if job.result is None else json.dumps(job.result, ensure_ascii=False),
                    job.error_code,
                    job.error_message,
                ),
            )

    def get(self, job_id: str) -> Job | None:
        with self.db.connection() as conn:
            r = conn.execute("SELECT * FROM job WHERE id = ?", (job_id,)).fetchone()
            return None if r is None else _job(r)

    def running(self, kinds: frozenset[JobKind]) -> list[Job]:
        if not kinds:
            return []
        marks = ", ".join("?" for _ in kinds)
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM job WHERE status = 'RUNNING' AND kind IN ({marks}) ORDER BY started_at",
                [k.value for k in kinds],
            ).fetchall()
            return [_job(r) for r in rows]

    def fail_running(self, error_code: str, message: str) -> int:
        """BR-JOB-04: 앱 시작 때 RUNNING 작업 정리."""
        with self.db.transaction() as conn:
            return conn.execute(
                "UPDATE job SET status = 'FAILED', error_code = ?, error_message = ?, stage_message = ? "
                "WHERE status = 'RUNNING'",
                (error_code, message, message),
            ).rowcount

    def prune(self, kind: JobKind, keep: int) -> None:
        """BR-JOB-06: 종류별 최근 keep 개만 보관 (실행 중인 작업은 지우지 않음)."""
        with self.db.transaction() as conn:
            conn.execute(
                "DELETE FROM job WHERE kind = ? AND status != 'RUNNING' AND id NOT IN "
                "(SELECT id FROM job WHERE kind = ? ORDER BY started_at DESC LIMIT ?)",
                (kind.value, kind.value, keep),
            )
