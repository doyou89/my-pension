"""실제 Edge (화면 없이) 로 견본 화면을 읽는 검사 — `uv run pytest -m browser` 로만 실행.

삼성증권에 접속하지 않는다: 삼성증권 주소로 가는 요청을 가로채 견본 HTML 을 돌려준다 (값은 지어낸 것).
어댑터의 이동 · 계좌 고르기 · "조회" · 탭 확인 · 표 읽기가 실제 브라우저에서 도메인 해석까지 이어지는지 본다.
기본 `pytest` 는 브라우저 없이 통과해야 하므로 (KNFR-REL-05) 여기는 표시 (marker) 로 뺀다.
"""

from __future__ import annotations

import pytest

from pension_manager.collection.adapters.samsung import PlaywrightBrokerSession
from pension_manager.collection.adapters.selectors import SELECTORS
from pension_manager.collection.domain.convert import to_snapshot
from pension_manager.collection.domain.parser import parse_balance
from pension_manager.core.ports.external import ReadFailureError
from tests.collection.helpers import COLS, DC_LABEL, NORMAL_TOTAL, build_page, tables_from_html
from tests.fakes.clock import FixedClock

pytestmark = pytest.mark.browser


async def _session(html: str):
    from playwright.async_api import async_playwright

    pw = await async_playwright().start()
    browser = await pw.chromium.launch(channel="msedge", headless=True)
    page = await browser.new_page()

    async def fulfill(route):
        await route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)

    await page.route("**/*", fulfill)
    return browser, PlaywrightBrokerSession(pw, browser, page, SELECTORS, FixedClock())


async def test_reads_fixture_like_the_html_parser_helper():
    html = build_page(accounts=("…-02 [종합] 홍길동", "…-01 [퇴직연금(DC)] 홍길동"))
    browser, session = await _session(html)
    stages: list[str] = []
    try:
        tables = await session.read_dc_balance(stages.append)
        assert await session.is_logged_in() is True
    finally:
        await browser.close()
        await session.close()
    expected = tables_from_html(html)
    assert tables.account_labels == ("종합", DC_LABEL)
    assert (tables.products, tables.summary, tables.cash) == (
        expected.products,
        expected.summary,
        expected.cash,
    )
    assert stages == ["잔고 읽는 중"]
    snap = to_snapshot(parse_balance(tables, COLS, DC_LABEL), COLS)
    assert len(snap.holdings) == 6 and sum(h.eval_amount for h in snap.holdings) + snap.cash == NORMAL_TOTAL


async def test_no_dc_account_returns_labels_only_and_missing_table_fails():
    browser, session = await _session(build_page(accounts=("…-02 [종합] 홍길동",)))
    try:
        tables = await session.read_dc_balance(lambda s: None)
    finally:
        await browser.close()
        await session.close()
    assert tables.account_labels == ("종합",) and tables.products.rows == ()

    browser, session = await _session("<html><body><p>점검 중</p></body></html>")
    try:
        with pytest.raises(ReadFailureError) as exc:
            await session.read_dc_balance(lambda s: None)
        assert await session.is_logged_in() is False
    finally:
        await browser.close()
        await session.close()
    assert exc.value.field == "계좌 선택"
