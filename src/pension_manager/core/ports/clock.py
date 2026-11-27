"""시계 포트 — 테스트에서 고정 시각을 주입하기 위함 (NP-22)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime:
        """UTC 시각 (tz 포함)."""
        ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
