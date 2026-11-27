"""U3 SQLite 저장소 (RLC-09 · RLC-11) — 매개변수 SQL, 쓰기 1건 = 트랜잭션 1개 (NP-02).

추천 기록의 조건 · 시도 · 사용량은 JSON 1칸 (payload) 에 보관 (최근 20건, 화면 · 편집용).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from importlib import resources
from typing import Any

from pension_manager.core.adapters.db import Database, from_db_time, to_db_time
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
from pension_manager.recommendation.domain.catalog import (
    CatalogMeta,
    ExclusionReason,
    Instrument,
    InstrumentType,
    TradableSource,
)
from pension_manager.recommendation.domain.draft import (
    Attempt,
    DraftLine,
    Failure,
    RecommendationDraft,
    RecommendationRecord,
    RecStatus,
)
from pension_manager.recommendation.domain.llm_models import LlmSelection
from pension_manager.recommendation.domain.usage import Usage

KEEP_RECORDS = 20  # 추천 기록 최근 20건 (Q15 A)


def register_schema(migrator: SchemaMigrator) -> None:
    sql = (
        resources.files("pension_manager.recommendation.adapters")
        .joinpath("sql/recommendation_v1.sql")
        .read_text("utf-8")
    )
    migrator.register("recommendation", 1, sql)
    # 버전 2 (CR-1): 앱 설정 표 — 기존 표 · 데이터는 그대로
    v2 = (
        resources.files("pension_manager.recommendation.adapters")
        .joinpath("sql/recommendation_v2.sql")
        .read_text("utf-8")
    )
    migrator.register("recommendation", 2, v2)


def _dec(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def _to_dec(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _day(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _to_day(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)


# ---------- 종목 목록 ----------


def _instrument(r: sqlite3.Row) -> Instrument:
    return Instrument(
        code=r["code"],
        name=r["name"],
        type=InstrumentType(r["type"]),
        isin=r["isin"],
        underlying_index=r["underlying_index"],
        tradable=bool(r["tradable"]),
        exclusion_reason=ExclusionReason(r["exclusion_reason"]) if r["exclusion_reason"] else None,
        close_price=r["close_price"],
        price_date=_to_day(r["price_date"]),
        change_rate=_to_dec(r["change_rate"]),
        net_assets=r["net_assets"],
        yield_rate=_to_dec(r["yield_rate"]),
        maturity=r["maturity"],
    )


class SqliteInstrumentRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def replace_all(self, instruments: Sequence[Instrument], meta: CatalogMeta) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM instrument")
            conn.executemany(
                "INSERT INTO instrument (code, isin, name, type, underlying_index, tradable, "
                "exclusion_reason, "
                "close_price, price_date, change_rate, net_assets, yield_rate, maturity) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        i.code,
                        i.isin,
                        i.name,
                        i.type.value,
                        i.underlying_index,
                        int(i.tradable),
                        i.exclusion_reason.value if i.exclusion_reason else None,
                        i.close_price,
                        _day(i.price_date),
                        _dec(i.change_rate),
                        i.net_assets,
                        _dec(i.yield_rate),
                        i.maturity,
                    )
                    for i in instruments
                ],
            )
            self._write_meta(conn, meta)

    @staticmethod
    def _write_meta(conn: sqlite3.Connection, meta: CatalogMeta) -> None:
        conn.execute(
            "INSERT INTO catalog_meta (id, listed_refreshed_at, tradable_refreshed_at, "
            "tradable_source, price_date) "
            "VALUES (1, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET "
            "listed_refreshed_at = excluded.listed_refreshed_at, "
            "tradable_refreshed_at = excluded.tradable_refreshed_at, "
            "tradable_source = excluded.tradable_source, price_date = excluded.price_date",
            (
                to_db_time(meta.listed_refreshed_at) if meta.listed_refreshed_at else None,
                to_db_time(meta.tradable_refreshed_at) if meta.tradable_refreshed_at else None,
                meta.tradable_source.value,
                _day(meta.price_date),
            ),
        )

    def all(self) -> list[Instrument]:
        with self.db.connection() as conn:
            return [_instrument(r) for r in conn.execute("SELECT * FROM instrument ORDER BY code")]

    def meta(self) -> CatalogMeta | None:
        with self.db.connection() as conn:
            r = conn.execute("SELECT * FROM catalog_meta WHERE id = 1").fetchone()
        if r is None:
            return None
        return CatalogMeta(
            listed_refreshed_at=from_db_time(r["listed_refreshed_at"]),
            tradable_refreshed_at=from_db_time(r["tradable_refreshed_at"]),
            tradable_source=TradableSource(r["tradable_source"]),
            price_date=_to_day(r["price_date"]),
        )

    def set_tradable(self, codes: Iterable[str], at: datetime, source: TradableSource) -> None:
        """U2: 매수 가능 = 상장 ∩ 삼성증권 목록 (규칙으로 뺀 레버리지 · 인버스는 계속 제외)."""
        codes = list(codes)
        with self.db.transaction() as conn:
            conn.execute("UPDATE instrument SET tradable = 0")
            conn.executemany(
                "UPDATE instrument SET tradable = 1 WHERE code = ? AND exclusion_reason IS NULL",
                [(c,) for c in codes],
            )
            current = self.meta() or CatalogMeta()
            self._write_meta(
                conn,
                CatalogMeta(current.listed_refreshed_at, at, source, current.price_date),
            )


# ---------- 추천 기록 ----------


def _violation_json(v: Violation) -> dict[str, str]:
    return {"rule": v.rule, "target": v.target, "message": v.message, "severity": v.severity.value}


def _violation(d: dict[str, str]) -> Violation:
    return Violation(d["rule"], d["target"], d["message"], Severity(d["severity"]))


def _draft_json(d: RecommendationDraft) -> dict[str, Any]:
    return {
        "lines": [
            {
                "code": ln.code,
                "raw_code": ln.raw_code,
                "name": ln.name,
                "weight_pct": str(ln.weight_pct),
                "kind": ln.kind.value,
                "risk": ln.risk.value,
                "asset_class_id": ln.asset_class_id,
                "asset_class": ln.asset_class,
                "llm_risk": ln.llm_risk.value if ln.llm_risk else None,
                "reason": ln.reason,
            }
            for ln in d.lines
        ],
        "cash_weight_pct": str(d.cash_weight_pct),
        "strategy_summary": d.strategy_summary,
        "sources": [{"title": s.title, "url": s.url} for s in d.sources],
        "adjustments": list(d.adjustments),
    }


def _draft(d: dict[str, Any]) -> RecommendationDraft:
    return RecommendationDraft(
        lines=tuple(
            DraftLine(
                code=ln["code"],
                raw_code=ln["raw_code"],
                name=ln["name"],
                weight_pct=Decimal(ln["weight_pct"]),
                kind=Kind(ln["kind"]),
                risk=Risk(ln["risk"]),
                asset_class_id=ln["asset_class_id"],
                asset_class=ln["asset_class"],
                llm_risk=Risk(ln["llm_risk"]) if ln["llm_risk"] else None,
                reason=ln["reason"],
            )
            for ln in d["lines"]
        ),
        cash_weight_pct=Decimal(d["cash_weight_pct"]),
        strategy_summary=d["strategy_summary"],
        sources=tuple(SourceLink(s["title"], s["url"]) for s in d["sources"]),
        adjustments=tuple(d["adjustments"]),
    )


def _payload(record: RecommendationRecord) -> str:
    req = record.request
    u = record.usage
    data = {
        "request": {
            "target_risk_pct": str(req.target_risk_pct),
            "profile": req.profile.value,
            "preferences": req.preferences,
            "exclusions": req.exclusions,
            "free_text": req.free_text,
            "min_count": req.min_count,
            "max_count": req.max_count,
        },
        "attempts": [
            {
                "n": a.n,
                "draft": _draft_json(a.draft) if a.draft else None,
                "violations": [_violation_json(v) for v in a.violations],
                "format_error": a.format_error,
                "feedback_sent": a.feedback_sent,
            }
            for a in record.attempts
        ],
        "final_attempt": record.final_attempt,
        "failure": {"reason": record.failure.reason, "message": record.failure.message}
        if record.failure
        else None,
        "usage": {
            "input": u.input_tokens,
            "output": u.output_tokens,
            "requests": u.requests,
            "web_searches": u.web_searches,
            "cost_usd": _dec(u.cost_usd),
        },
    }
    return json.dumps(data, ensure_ascii=False)


def _record(r: sqlite3.Row) -> RecommendationRecord:
    data = json.loads(r["payload"])
    req = data["request"]
    u = data["usage"]
    return RecommendationRecord(
        id=r["id"],
        job_id=r["job_id"],
        requested_at=from_db_time(r["requested_at"]),
        finished_at=from_db_time(r["finished_at"]),
        status=RecStatus(r["status"]),
        provider=r["provider"],
        model=r["model"],
        price_date=_to_day(r["price_date"]),
        request=RecommendationRequest(
            target_risk_pct=Decimal(req["target_risk_pct"]),
            profile=Profile(req["profile"]),
            preferences=req["preferences"],
            exclusions=req["exclusions"],
            free_text=req["free_text"],
            min_count=req["min_count"],
            max_count=req["max_count"],
        ),
        attempts=tuple(
            Attempt(
                n=a["n"],
                draft=_draft(a["draft"]) if a["draft"] else None,
                violations=tuple(_violation(v) for v in a["violations"]),
                format_error=a["format_error"],
                feedback_sent=a["feedback_sent"],
            )
            for a in data["attempts"]
        ),
        final_attempt=data["final_attempt"],
        failure=Failure(**data["failure"]) if data["failure"] else None,
        usage=Usage(u["input"], u["output"], u["requests"], u["web_searches"], _to_dec(u["cost_usd"])),
    )


class SqliteRecommendationRecordRepository:
    def __init__(self, db: Database, keep: int = KEEP_RECORDS) -> None:
        self.db = db
        self.keep = keep

    def save(self, record: RecommendationRecord) -> RecommendationRecord:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO recommendation_record (job_id, requested_at, finished_at, status, provider, "
                "model, price_date, payload) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record.job_id,
                    to_db_time(record.requested_at),
                    to_db_time(record.finished_at) if record.finished_at else None,
                    record.status.value,
                    record.provider,
                    record.model,
                    _day(record.price_date),
                    _payload(record),
                ),
            )
            new_id = cur.lastrowid
            conn.execute(
                "DELETE FROM recommendation_record WHERE id NOT IN "
                "(SELECT id FROM recommendation_record ORDER BY id DESC LIMIT ?)",
                (self.keep,),
            )
        saved = self.get(int(new_id))
        assert saved is not None
        return saved

    def get(self, record_id: int) -> RecommendationRecord | None:
        with self.db.connection() as conn:
            r = conn.execute("SELECT * FROM recommendation_record WHERE id = ?", (record_id,)).fetchone()
        return None if r is None else _record(r)

    def by_job(self, job_id: str) -> RecommendationRecord | None:
        with self.db.connection() as conn:
            r = conn.execute(
                "SELECT * FROM recommendation_record WHERE job_id = ? ORDER BY id DESC LIMIT 1", (job_id,)
            ).fetchone()
        return None if r is None else _record(r)

    def recent(self, limit: int = KEEP_RECORDS) -> list[RecommendationRecord]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM recommendation_record ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [_record(r) for r in rows]


# ---------- 확정 포트폴리오 ----------


class SqliteTargetPortfolioRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def confirm(
        self, portfolio: TargetPortfolio, classifications: Sequence[Classification]
    ) -> TargetPortfolio:
        """확정 저장 + U1 분류 저장 (BR-RISK-U3-04) 을 트랜잭션 1개로."""
        assert portfolio.confirmed_at is not None
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO target_portfolio (confirmed_at, origin, recommendation_id, cash_weight_pct, "
                "strategy_summary, sources, price_date, target_risk_pct) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    to_db_time(portfolio.confirmed_at),
                    portfolio.origin.value,
                    portfolio.recommendation_id,
                    str(portfolio.cash_weight_pct),
                    portfolio.strategy_summary,
                    json.dumps(
                        [{"title": s.title, "url": s.url} for s in portfolio.sources], ensure_ascii=False
                    ),
                    _day(portfolio.price_date),
                    _dec(portfolio.target_risk_pct),
                ),
            )
            new_id = int(cur.lastrowid or 0)
            conn.executemany(
                "INSERT INTO target_line (portfolio_id, seq, code, name, kind, weight_pct, risk, "
                "asset_class, reason) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        new_id,
                        seq,
                        ln.code,
                        ln.name,
                        (ln.kind or Kind.ETF).value,
                        str(ln.weight_pct),
                        ln.risk.value,
                        ln.asset_class,
                        ln.reason,
                    )
                    for seq, ln in enumerate(portfolio.lines, start=1)
                ],
            )
            conn.executemany(
                "INSERT INTO classification (code, asset_class_id, risk, updated_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (code) DO UPDATE SET asset_class_id = excluded.asset_class_id, "
                "risk = excluded.risk, updated_at = excluded.updated_at",
                [(c.code, c.asset_class_id, c.risk.value, to_db_time(c.updated_at)) for c in classifications],
            )
        saved = self.get(new_id)
        assert saved is not None
        return saved

    def _load(self, conn: sqlite3.Connection, r: sqlite3.Row) -> TargetPortfolio:
        lines = conn.execute(
            "SELECT * FROM target_line WHERE portfolio_id = ? ORDER BY seq", (r["id"],)
        ).fetchall()
        return TargetPortfolio(
            id=r["id"],
            lines=tuple(
                WeightLine(
                    code=ln["code"],
                    name=ln["name"],
                    weight_pct=Decimal(ln["weight_pct"]),
                    risk=Risk(ln["risk"]),
                    kind=Kind(ln["kind"]),
                    asset_class=ln["asset_class"],
                    reason=ln["reason"],
                )
                for ln in lines
            ),
            cash_weight_pct=Decimal(r["cash_weight_pct"]),
            confirmed_at=from_db_time(r["confirmed_at"]),
            origin=TargetOrigin(r["origin"]),
            recommendation_id=r["recommendation_id"],
            strategy_summary=r["strategy_summary"],
            sources=tuple(SourceLink(s["title"], s["url"]) for s in json.loads(r["sources"])),
            price_date=_to_day(r["price_date"]),
            target_risk_pct=_to_dec(r["target_risk_pct"]),
        )

    def current(self) -> TargetPortfolio | None:
        history = self.history(1)
        return history[0] if history else None

    def history(self, limit: int = 50) -> list[TargetPortfolio]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM target_portfolio ORDER BY confirmed_at DESC, id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._load(conn, r) for r in rows]

    def get(self, portfolio_id: int) -> TargetPortfolio | None:
        with self.db.connection() as conn:
            r = conn.execute("SELECT * FROM target_portfolio WHERE id = ?", (portfolio_id,)).fetchone()
            return None if r is None else self._load(conn, r)


# ---------- LLM 요청 수 ----------


class SqliteRequestCounterRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def increment(self, day: date, provider: str, keep_days: int = 30) -> int:
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO llm_request_count (day, provider, count) VALUES (?, ?, 1) "
                "ON CONFLICT (day, provider) DO UPDATE SET count = count + 1",
                (day.isoformat(), provider),
            )
            conn.execute(
                "DELETE FROM llm_request_count WHERE day < ?",
                ((day - timedelta(days=keep_days)).isoformat(),),
            )
            row = conn.execute(
                "SELECT count FROM llm_request_count WHERE day = ? AND provider = ?",
                (day.isoformat(), provider),
            ).fetchone()
        return int(row[0])

    def count(self, day: date, provider: str) -> int:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT count FROM llm_request_count WHERE day = ? AND provider = ?",
                (day.isoformat(), provider),
            ).fetchone()
        return 0 if row is None else int(row[0])


# ---------- LLM 선택 (CR-1, RNP-23) ----------

SETTING_PROVIDER = "llm_provider"
SETTING_MODEL = "llm_model"


class SqliteLlmSelectionRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self) -> LlmSelection | None:
        with self.db.connection() as conn:
            rows = {
                r["name"]: r
                for r in conn.execute(
                    "SELECT name, value, updated_at FROM app_setting WHERE name IN (?, ?)",
                    (SETTING_PROVIDER, SETTING_MODEL),
                )
            }
        if SETTING_PROVIDER not in rows or SETTING_MODEL not in rows:
            return None
        return LlmSelection(
            provider=rows[SETTING_PROVIDER]["value"],
            model=rows[SETTING_MODEL]["value"],
            updated_at=from_db_time(rows[SETTING_MODEL]["updated_at"]),
        )

    def save(self, provider: str, model: str, at: datetime) -> LlmSelection:
        with self.db.transaction() as conn:
            for name, value in ((SETTING_PROVIDER, provider), (SETTING_MODEL, model)):
                conn.execute(
                    "INSERT INTO app_setting (name, value, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT (name) DO UPDATE SET value = excluded.value, "
                    "updated_at = excluded.updated_at",
                    (name, value, to_db_time(at)),
                )
        return LlmSelection(provider, model, at)
