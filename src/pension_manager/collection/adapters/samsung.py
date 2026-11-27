"""삼성증권 화면 세션 (C14, KLC-02) — P1 구현. Playwright 로 떠 있는 Edge 에 붙어 화면 글자만 읽는다.

- 로그인은 사용자가 브라우저에서 직접 한다. 이 코드는 입력 칸에 값을 넣지 않고 쿠키 · 저장소를 읽지 않는다.
- 화면을 바꾸는 동작은 safe_actions 의 함수로만 (이동 · 탭 · 계좌 고르기 · "조회").
- 돌려주는 것은 표 3개의 글자와 계좌유형 목록뿐 — 계좌번호는 이 파일 밖으로 나가지 않는다 (KNP-08).
- 주소 · 선택자는 selectors.py 에만 있다.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from playwright.async_api import async_playwright

from pension_manager.collection.domain.text_rules import account_type_of
from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.external import (
    BrowserUnavailableError,
    ProgressFn,
    RawTable,
    RawTables,
    ReadFailureError,
)

from .browser import BrowserLauncher
from .safe_actions import (
    allowed_frames,
    attach_dialog_dismiss,
    failure_hint,
    host_allowed,
    safe_click,
    safe_goto,
    safe_select,
)
from .selectors import Item, SelectorConfig

# 단계별 시간 제한 (KNFR-PERF-02, KNP-04). 넘으면 그 항목 READ_FAILED — 다시 시도하지 않음
NAV_TIMEOUT_MS = 15_000
TABLE_TIMEOUT_MS = 15_000
ELEMENT_TIMEOUT_MS = 10_000
LOGIN_MARK_TIMEOUT_MS = 3_000
POLL_S = 0.3
SETTLE_S = 0.5
STABLE_POLLS = 20  # 줄 수가 0.3초 간격으로 2번 같으면 다 불러온 것으로 봄 (최대 6초)
STAGE_READING = "잔고 읽는 중"

# 화면 안에서 표 1개의 글자를 한 번에 꺼냄 (읽기만, 칸마다 왕복하지 않음 — KNP-10)
JS_READ_TABLE = r"""
(table) => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const cells = r => [...r.cells].map(c => clean(c.innerText || c.textContent));
  const lines = part => part ? [...part.rows].map(cells) : [];
  const body = [...table.tBodies].flatMap(lines);
  return { headers: lines(table.tHead), rows: body };
}
"""
JS_READ_OPTIONS = r"""
(select) => ({
  selected: select.selectedIndex,
  texts: [...select.options].map(o => (o.text || '').replace(/\s+/g, ' ').trim()),
})
"""

log = get_logger("collection.samsung")


class PlaywrightCollector:
    """P1 `BrokerageCollectorPort`. 탭 1개만 다루고, 다음 수집 때 그 탭을 다시 쓴다 (KNP-03).

    수집용 브라우저는 앱 전용 프로필이라, 기억해 둔 탭이 없으면 열려 있는 삼성증권 탭을 그대로 쓴다.
    """

    def __init__(self, launcher: BrowserLauncher, cfg: SelectorConfig, clock: Clock) -> None:
        self.launcher = launcher
        self.cfg = cfg
        self.clock = clock
        self._tab_id: str | None = None  # 앱이 연 탭 (브라우저 쪽 식별자)

    async def open_login(self) -> PlaywrightBrokerSession:
        endpoint = await self.launcher.ensure_running()
        pw = await async_playwright().start()
        try:
            browser = await pw.chromium.connect_over_cdp(endpoint)
            context = browser.contexts[0] if browser.contexts else await browser.new_context()
            page = await self._own_page(context)
        except Exception as exc:
            with contextlib.suppress(Exception):
                await pw.stop()
            if isinstance(exc, ReadFailureError):
                raise
            raise BrowserUnavailableError("BROWSER_START_FAILED") from exc
        return PlaywrightBrokerSession(pw, browser, page, self.cfg, self.clock)

    async def _own_page(self, context: Any) -> Any:
        page = None
        for candidate in context.pages:
            if self._tab_id and await _target_id(context, candidate) == self._tab_id:
                page = candidate
                break
        if page is None:
            # 기억해 둔 탭이 없으면 (앱을 다시 시작했거나 방금 띄운 브라우저) 이미 열려 있는 삼성증권 탭을 씀
            # — 로그인된 창이 있는데 탭 · 창을 새로 열지 않음. 삼성증권 탭이 하나도 없을 때만 새 탭
            tabs = [p for p in context.pages if host_allowed(p.url, self.cfg.allowed_host)]
            page = tabs[-1] if tabs else None
        fresh = page is None
        if page is None:
            page = await context.new_page()
        self._tab_id = await _target_id(context, page)
        attach_dialog_dismiss(page)
        if fresh or not host_allowed(page.url, self.cfg.allowed_host):
            await safe_goto(page, self.cfg.start_url, self.cfg, NAV_TIMEOUT_MS, "시작 화면")
        with contextlib.suppress(Exception):
            await page.bring_to_front()
        return page


async def _target_id(context: Any, page: Any) -> str | None:
    try:
        session = await context.new_cdp_session(page)
        info = await session.send("Target.getTargetInfo")
        await session.detach()
        return info["targetInfo"]["targetId"]
    except Exception:
        return None


class PlaywrightBrokerSession:
    """P1 `BrokerSession`."""

    def __init__(self, pw: Any, browser: Any, page: Any, cfg: SelectorConfig, clock: Clock) -> None:
        self._pw = pw
        self._browser = browser
        self._page = page
        self.cfg = cfg
        self.clock = clock
        self._closed: asyncio.Future = asyncio.get_running_loop().create_future()
        browser.on("disconnected", self._mark_closed)
        page.on("close", self._mark_closed)

    def _mark_closed(self, *_: Any) -> None:
        if not self._closed.done():
            self._closed.set_result(None)

    async def wait_closed(self) -> None:
        await asyncio.shield(self._closed)

    async def close(self) -> None:
        """연결만 끊음 — 브라우저 창은 그대로 (BR-LOGIN-06)."""
        with contextlib.suppress(Exception):
            await self._pw.stop()

    async def is_logged_in(self) -> bool:
        """로그인 표시 (로그아웃 링크) 가 삼성증권 frame 어딘가에 있는지. 누르지 않음."""
        return await self._find_frame(self.cfg.login_mark, LOGIN_MARK_TIMEOUT_MS, required=False) is not None

    async def read_dc_balance(self, progress: ProgressFn) -> RawTables:
        cfg = self.cfg
        await safe_goto(self._page, cfg.balance_url, cfg, NAV_TIMEOUT_MS, "계좌잔고 화면")
        frame = await self._find_frame(cfg.account_select, NAV_TIMEOUT_MS)
        options = await self._evaluate(frame, cfg.account_select, JS_READ_OPTIONS)
        # 계좌번호는 여기서 버림 — 계좌유형만 남김 (KNP-08)
        labels = tuple(account_type_of(text) for text in options["texts"])
        dc = [i for i, label in enumerate(labels) if cfg.columns.dc_account_mark in label]
        if len(dc) != 1:
            return RawTables(account_labels=labels, read_at=self.clock.now())  # 서비스가 0개 · 2개 이상 판단
        if options["selected"] != dc[0]:
            # 다른 계좌가 골라져 있을 때만 화면을 바꿈: DC 계좌 고르기 → "조회"
            await self._settle(frame)
            await safe_select(frame, cfg.account_select, dc[0], labels[dc[0]], cfg, ELEMENT_TIMEOUT_MS)
            await safe_click(frame, cfg.search_button, cfg, ELEMENT_TIMEOUT_MS)
        # DC 계좌가 이미 골라져 있으면 누르지 않음 — 화면이 열리면서 그 계좌를 스스로 조회함
        # (2026-11-27 실제 화면: 열린 지 5 ~ 6초 뒤 표가 채워짐. 불러오는 중에 "조회" 를 누르면 실패했음)
        progress(STAGE_READING)
        await self._open_pension_tab(frame)
        await self._wait_rows(frame, cfg.product_table)
        return RawTables(
            account_labels=labels,
            read_at=self.clock.now(),
            products=await self._read_table(frame, cfg.product_table),
            summary=await self._read_table(frame, cfg.summary_table),
            cash=await self._read_table(frame, cfg.cash_table),
        )

    # ---------- 내부 ----------

    async def _find_frame(self, item: Item, timeout_ms: int, *, required: bool = True) -> Any:
        """항목이 있는 삼성증권 frame 을 시간 제한 안에서 찾음."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_ms / 1000
        while True:
            for frame in allowed_frames(self._page, self.cfg):
                with contextlib.suppress(Exception):
                    if await frame.locator(item.selector).count():
                        return frame
            if loop.time() >= deadline:
                if required:
                    raise ReadFailureError(item.name, item.selector, hint="TIMEOUT")
                return None
            await asyncio.sleep(POLL_S)

    async def _evaluate(self, frame: Any, item: Item, script: str) -> Any:
        try:
            target = frame.locator(item.selector).first
            await target.wait_for(state="attached", timeout=ELEMENT_TIMEOUT_MS)
            return await target.evaluate(script, timeout=ELEMENT_TIMEOUT_MS)
        except Exception as exc:
            raise ReadFailureError(item.name, item.selector, hint=failure_hint(exc)) from exc

    async def _open_pension_tab(self, frame: Any) -> None:
        cfg = self.cfg
        try:
            tab = frame.locator(cfg.pension_tab.selector).first
            await tab.wait_for(state="attached", timeout=TABLE_TIMEOUT_MS)
            holder_class = await tab.locator("xpath=..").get_attribute("class", timeout=ELEMENT_TIMEOUT_MS)
        except Exception as exc:
            raise ReadFailureError(
                cfg.pension_tab.name, cfg.pension_tab.selector, hint=failure_hint(exc)
            ) from exc
        if cfg.pension_tab_on_class not in (holder_class or "").split():
            await safe_click(frame, cfg.pension_tab, cfg, ELEMENT_TIMEOUT_MS)

    async def _settle(self, frame: Any) -> None:
        """화면을 바꾸기 전에 불러오기가 끝나기를 기다림 (끝나지 않아도 시간 제한 뒤 진행)."""
        with contextlib.suppress(Exception):
            await frame.wait_for_load_state("load", timeout=ELEMENT_TIMEOUT_MS)
        await asyncio.sleep(SETTLE_S)

    async def _wait_rows(self, frame: Any, item: Item) -> None:
        """표 본문에 줄이 나타나고 줄 수가 더 변하지 않을 때까지 (빈 계좌도 안내 줄 1개가 생김)."""
        rows = frame.locator(f"{item.selector} tbody tr")
        try:
            await rows.first.wait_for(state="attached", timeout=TABLE_TIMEOUT_MS)
            previous = -1
            for _ in range(STABLE_POLLS):
                await asyncio.sleep(POLL_S)
                count = await rows.count()
                if count and count == previous:
                    return
                previous = count
        except Exception as exc:
            raise ReadFailureError(item.name, item.selector, hint=failure_hint(exc)) from exc
        raise ReadFailureError(item.name, item.selector, hint="NOT_STABLE")

    async def _read_table(self, frame: Any, item: Item) -> RawTable:
        data = await self._evaluate(frame, item, JS_READ_TABLE)
        return RawTable(
            headers=tuple(tuple(line) for line in data["headers"]),
            rows=tuple(tuple(line) for line in data["rows"]),
        )
