"""P1 가짜 구현 (KNP-13) — 정해 둔 화면 글자 · 실패 · 지연 · 창 닫힘을 돌려준다."""

from __future__ import annotations

import asyncio

from pension_manager.core.ports.external import BrowserUnavailableError, RawTables, ReadFailureError


class FakeBrokerSession:
    def __init__(
        self,
        tables: RawTables | None = None,
        *,
        logged_in: list[bool] | None = None,
        read_error: ReadFailureError | None = None,
        read_delay_s: float = 0,
    ) -> None:
        self.tables = tables
        self.logged_in = list(logged_in or [True])  # is_logged_in 을 부를 때마다 앞에서 하나씩
        self.read_error = read_error
        self.read_delay_s = read_delay_s
        self.closed_event = asyncio.Event()
        self.close_calls = 0
        self.read_calls = 0
        self.login_checks = 0

    async def is_logged_in(self) -> bool:
        self.login_checks += 1
        return self.logged_in.pop(0) if len(self.logged_in) > 1 else self.logged_in[0]

    async def wait_closed(self) -> None:
        await self.closed_event.wait()

    def user_closes_window(self) -> None:
        self.closed_event.set()

    async def read_dc_balance(self, progress) -> RawTables:
        self.read_calls += 1
        if self.read_delay_s:
            await asyncio.sleep(self.read_delay_s)
        progress("잔고 읽는 중")
        if self.read_error is not None:
            raise self.read_error
        assert self.tables is not None
        return self.tables

    async def close(self) -> None:
        self.close_calls += 1


class FakeCollector:
    def __init__(self, session: FakeBrokerSession | None = None, *, error: str | None = None) -> None:
        self.session = session
        self.error = error
        self.open_calls = 0

    async def open_login(self) -> FakeBrokerSession:
        self.open_calls += 1
        if self.error:
            raise BrowserUnavailableError(self.error)
        assert self.session is not None
        return self.session
