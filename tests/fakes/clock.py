"""고정 시계 (Clock 포트 가짜 구현)."""

from __future__ import annotations

from datetime import datetime, timedelta

from tests.fakes.data import T0


class FixedClock:
    def __init__(self, now: datetime = T0) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, **kwargs) -> None:
        self._now += timedelta(**kwargs)
