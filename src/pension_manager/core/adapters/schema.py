"""스키마 버전 적용 (LC-04, NP-23) — unit 별 SQL 스크립트를 시작 때 순서대로 적용."""

from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources

from .db import Database

UNIT_ORDER = ("core", "recommendation", "rebalance", "collection")

_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_version (
    unit TEXT PRIMARY KEY,
    version INTEGER NOT NULL
)
"""


@dataclass
class SchemaMigrator:
    db: Database
    _scripts: dict[str, list[tuple[int, str]]] = field(default_factory=dict)

    def register(self, unit: str, version: int, sql: str) -> None:
        """다른 unit 은 자기 스크립트를 여기에 등록한다 (U3 · U4 · U2)."""
        if unit not in UNIT_ORDER:
            raise ValueError(f"알 수 없는 unit: {unit}")
        self._scripts.setdefault(unit, []).append((version, sql))

    def register_core(self) -> None:
        sql = resources.files("pension_manager.core.adapters").joinpath("sql/core_v1.sql").read_text("utf-8")
        self.register("core", 1, sql)

    def current_versions(self) -> dict[str, int]:
        with self.db.connection() as conn:
            conn.execute(_VERSION_TABLE)
            return {
                row["unit"]: row["version"]
                for row in conn.execute("SELECT unit, version FROM schema_version")
            }

    def apply(self) -> list[tuple[str, int]]:
        """아직 안 한 버전만 unit 순서대로, 버전마다 트랜잭션 1개로 적용. 적용한 (unit, version) 목록 반환."""
        applied: list[tuple[str, int]] = []
        current = self.current_versions()
        for unit in UNIT_ORDER:
            for version, sql in sorted(self._scripts.get(unit, [])):
                if version <= current.get(unit, 0):
                    continue
                with self.db.transaction() as conn:
                    for statement in _split_sql(sql):
                        conn.execute(statement)
                    conn.execute(
                        "INSERT INTO schema_version (unit, version) VALUES (?, ?) "
                        "ON CONFLICT (unit) DO UPDATE SET version = excluded.version",
                        (unit, version),
                    )
                current[unit] = version
                applied.append((unit, version))
        return applied


def _split_sql(sql: str) -> list[str]:
    """주석 줄을 지우고 ; 로 나눔 (스크립트에 문자열 안 ; 는 쓰지 않는다)."""
    lines = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
