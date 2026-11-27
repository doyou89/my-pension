"""DB 백업 (LC-05, NP-04) — 하루 1회 온라인 백업 → 무결성 검사 → 확정, 최근 7개 보관."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pension_manager.core.domain.formatting import KST
from pension_manager.core.ports.clock import Clock

from .logging_setup import get_logger

KEEP = 7
_NAME = re.compile(r"^pension-(\d{8})\.db$")

log = get_logger("backup")


@dataclass
class BackupManager:
    db_path: Path
    backup_dir: Path
    clock: Clock
    keep: int = KEEP

    def _today(self) -> date:
        return self.clock.now().astimezone(KST).date()

    def backups(self) -> list[Path]:
        if not self.backup_dir.exists():
            return []
        return sorted(p for p in self.backup_dir.iterdir() if _NAME.match(p.name))

    def latest_backup_date(self) -> str | None:
        files = self.backups()
        if not files:
            return None
        d = _NAME.match(files[-1].name).group(1)
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"

    def run_daily(self) -> Path | None:
        """오늘 백업이 없으면 만들고 경로를 돌려줌.

        DB 가 없거나 오늘 백업이 이미 있으면 None. 실패해도 예외를 내지 않음 (시작은 계속).
        """
        if not self.db_path.exists():
            return None
        target = self.backup_dir / f"pension-{self._today():%Y%m%d}.db"
        if target.exists():
            return None
        tmp = target.with_suffix(".tmp")
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            src = sqlite3.connect(self.db_path)
            dst = sqlite3.connect(tmp)
            try:
                src.backup(dst)
                ok = dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            finally:
                dst.close()
                src.close()
            if not ok:
                raise sqlite3.DatabaseError("백업 파일 무결성 검사 실패")
            tmp.replace(target)
        except (OSError, sqlite3.Error) as exc:
            log.error("백업 실패: %s", exc)
            tmp.unlink(missing_ok=True)
            return None
        self._prune()
        log.info("백업 생성: %s", target.name)
        return target

    def _prune(self) -> None:
        files = self.backups()
        for old in files[: max(0, len(files) - self.keep)]:
            old.unlink(missing_ok=True)
