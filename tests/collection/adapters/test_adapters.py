"""U2 어댑터 — 선택자 형식 (KNP-11), 브라우저 실행 · 붙기 (KNP-01 · 02), 누르기 · 이동 검사 (KNP-07).

실제 브라우저 · 인터넷 없이 가짜 요소로 검사한다. 실제 Edge 로 견본을 읽는 검사는 test_browser_fixture.py.
"""

from __future__ import annotations

from dataclasses import fields, replace
from pathlib import Path

import pytest

from pension_manager.collection.adapters import samsung
from pension_manager.collection.adapters.browser import (
    BrowserLauncher,
    build_launch_args,
    default_browser_paths,
    find_browser,
)
from pension_manager.collection.adapters.safe_actions import (
    allowed_frames,
    attach_dialog_dismiss,
    failure_hint,
    host_allowed,
    safe_click,
    safe_goto,
    safe_select,
)
from pension_manager.collection.adapters.selectors import SELECTORS, Item
from pension_manager.collection.domain.text_rules import forbidden_word_in
from pension_manager.collection.services import collection as service_module
from pension_manager.core.ports.external import BrowserUnavailableError, ReadFailureError

CFG = SELECTORS

# ---------- 선택자 모듈 형식 (KNFR-MNT-02, US-03-AC2) ----------


def test_selector_items_are_filled_and_unique():
    items = CFG.items()
    for item in items:
        assert item.name.strip() and item.selector.strip() and item.description.strip()
    assert len({i.name for i in items}) == len(items)
    assert len({i.selector for i in items}) == len(items)
    for f in fields(CFG.columns):
        value = getattr(CFG.columns, f.name)
        assert value and (all(value) if isinstance(value, tuple) else value.strip()), f.name


def test_clickable_list_is_only_search_and_tab_without_forbidden_words():
    """BR-NAV-03: 누르는 것은 탭 · "조회" 뿐. 로그인 표시 (로그아웃 링크) 는 허용 목록에 없음."""
    assert set(CFG.clickable) == {CFG.search_button, CFG.pension_tab}
    assert CFG.login_mark not in CFG.clickable
    for item in CFG.clickable:
        assert forbidden_word_in(item.name, CFG.forbidden_words) is None
    assert set(CFG.forbidden_words) >= {
        "주문",
        "매수",
        "매도",
        "매매",
        "이체",
        "신청",
        "변경",
        "해지",
        "로그아웃",
    }


def test_urls_stay_on_allowed_host():
    for url in (CFG.start_url, CFG.balance_url):
        assert host_allowed(url, CFG.allowed_host)
    assert samsung.STAGE_READING == service_module.STAGE_READING


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://www.samsungpop.com/?MENU_CODE=M1", True),
        ("https://samsungpop.com/", True),
        ("http://www.samsungpop.com/", False),
        ("https://samsungpop.com.evil.example/", False),
        ("https://evil-samsungpop.com/", False),
        ("about:blank", False),
        ("javascript:void(0)", False),
        ("https://127.0.0.1:14440/", False),
    ],
)
def test_host_allowed(url, ok):
    assert host_allowed(url, CFG.allowed_host) is ok


# ---------- 브라우저 실행 · 붙기 ----------


def test_launch_args_bind_debug_port_to_loopback_and_app_profile():
    """KNFR-SEC-04."""
    args = build_launch_args(Path("C:/x/msedge.exe"), 9334, Path("data/browser-profile"), CFG.start_url)
    assert args[0].endswith("msedge.exe") and args[-1] == CFG.start_url
    assert "--remote-debugging-port=9334" in args
    assert "--remote-debugging-address=127.0.0.1" in args
    assert f"--user-data-dir={Path('data/browser-profile')}" in args
    assert not [a for a in args if "automation" in a.lower() or "0.0.0.0" in a]


def test_find_browser_order_and_missing():
    edge, chrome = Path("edge.exe"), Path("chrome.exe")
    assert find_browser("", [edge, chrome], exists=lambda p: True) == edge
    assert find_browser("", [edge, chrome], exists=lambda p: p == chrome) == chrome
    assert find_browser(" custom.exe ", [edge], exists=lambda p: True) == Path("custom.exe")
    for configured in ("", "missing.exe"):
        with pytest.raises(BrowserUnavailableError) as exc:
            find_browser(configured, [edge, chrome], exists=lambda p: False)
        assert exc.value.reason == "NO_BROWSER"
    assert all(p.name in ("msedge.exe", "chrome.exe") for p in default_browser_paths())


def _launcher(tmp_path, alive, **kwargs):
    spawned: list[list[str]] = []
    state = iter(alive)
    launcher = BrowserLauncher(
        port=9334,
        profile_dir=tmp_path / "data" / "browser-profile",
        start_url=CFG.start_url,
        probe_fn=lambda port: next(state, True),
        spawn_fn=spawned.append,
        find_fn=kwargs.pop("find_fn", lambda configured: Path("edge.exe")),
        start_wait_s=kwargs.pop("start_wait_s", 1.0),
        poll_s=0.01,
    )
    return launcher, spawned


async def test_attach_to_running_browser_without_spawning(tmp_path):
    """Q1 A: 떠 있으면 그대로 붙음 (누가 띄웠는지 묻지 않음)."""
    launcher, spawned = _launcher(tmp_path, [True])
    assert await launcher.ensure_running() == "http://127.0.0.1:9334"
    assert spawned == [] and launcher.just_launched is False


async def test_spawn_when_not_running(tmp_path):
    launcher, spawned = _launcher(tmp_path, [False, False, True])
    await launcher.ensure_running()
    assert len(spawned) == 1 and "--remote-debugging-address=127.0.0.1" in spawned[0]
    assert launcher.just_launched
    assert (tmp_path / "data" / "browser-profile").is_dir()
    await launcher.ensure_running()  # 이제 떠 있음 → 다시 띄우지 않음
    assert len(spawned) == 1 and launcher.just_launched is False


async def test_profile_path_is_absolute_even_if_data_dir_is_relative(tmp_path, monkeypatch):
    """PM_DATA_DIR 이 상대 경로 (기본 data) 여도 Edge 에는 절대 경로 — 아니면 전용 프로필 · 포트가 안 열림."""
    monkeypatch.chdir(tmp_path)
    spawned: list[list[str]] = []
    state = iter([False, True])
    launcher = BrowserLauncher(
        port=9334,
        profile_dir=Path("data") / "browser-profile",
        start_url=CFG.start_url,
        probe_fn=lambda port: next(state, True),
        spawn_fn=spawned.append,
        find_fn=lambda configured: Path("edge.exe"),
        poll_s=0.01,
    )
    await launcher.ensure_running()
    (arg,) = [a for a in spawned[0] if a.startswith("--user-data-dir=")]
    value = Path(arg.split("=", 1)[1])
    assert value.is_absolute() and value == (tmp_path / "data" / "browser-profile").resolve()


async def test_spawn_failures(tmp_path):
    launcher, _ = _launcher(tmp_path, [False] * 500, start_wait_s=0.05)
    with pytest.raises(BrowserUnavailableError) as exc:
        await launcher.ensure_running()
    assert exc.value.reason == "BROWSER_START_FAILED" and launcher.just_launched is False

    def no_browser(configured):
        raise BrowserUnavailableError("NO_BROWSER")

    launcher, spawned = _launcher(tmp_path, [False], find_fn=no_browser)
    with pytest.raises(BrowserUnavailableError) as exc:
        await launcher.ensure_running()
    assert exc.value.reason == "NO_BROWSER" and spawned == []


def test_launcher_never_closes_the_browser():
    """변경 (2026-11-27): 앱은 수집용 브라우저를 닫지 않음 — 닫는 기능 자체가 없음."""
    names = {name for name in dir(BrowserLauncher) if not name.startswith("__")}
    assert not [n for n in names if "close" in n or "kill" in n or "terminate" in n]


# ---------- 탭 고르기 (KNP-03) ----------


class FakeContext:
    def __init__(self, pages):
        self.pages = pages
        self.opened = 0

    async def new_cdp_session(self, page):
        raise RuntimeError("가짜 브라우저 — 탭 식별자 없음")

    async def new_page(self):
        self.opened += 1
        page = FakePage()
        self.pages.append(page)
        return page


def _collector(tmp_path):
    launcher, _ = _launcher(tmp_path, [True])
    return samsung.PlaywrightCollector(launcher, CFG, clock=None)


async def test_reuses_open_samsung_tab_instead_of_opening_new_one(tmp_path):
    """앱을 다시 시작해 기억해 둔 탭이 없어도, 로그인된 삼성증권 탭이 있으면 새 탭 · 창을 열지 않음."""
    other, logged_in = FakePage(), FakePage()
    other.url, logged_in.url = "edge://newtab/", "https://www.samsungpop.com/?MENU_CODE=M1"
    context = FakeContext([other, logged_in])
    page = await _collector(tmp_path)._own_page(context)
    assert page is logged_in and context.opened == 0
    assert logged_in.visited == []  # 이미 삼성증권 화면이면 이동하지 않음 (로그인 상태 유지)
    assert "dialog" in logged_in.handlers


async def test_opens_new_tab_only_when_no_samsung_tab(tmp_path):
    other = FakePage()
    other.url = "edge://newtab/"
    context = FakeContext([other])
    page = await _collector(tmp_path)._own_page(context)
    assert context.opened == 1 and page is not other
    assert page.visited == [CFG.start_url] and other.visited == []


# ---------- 누르기 · 이동 검사 (가짜 요소) ----------


class FakeLocator:
    def __init__(self, text="조회", missing=False):
        self.text, self.missing = text, missing
        self.clicked = 0
        self.selected: list[int] = []
        self.first = self

    async def wait_for(self, **kwargs):
        if self.missing:
            raise TimeoutError("없음")

    async def inner_text(self, **kwargs):
        return self.text

    async def click(self, **kwargs):
        self.clicked += 1

    async def select_option(self, *, index, force, timeout):
        assert force is True
        self.selected.append(index)


class FakeFrame:
    def __init__(self, locator, url="https://www.samsungpop.com/x"):
        self._locator, self.url = locator, url
        self.asked: list[str] = []

    def locator(self, selector):
        self.asked.append(selector)
        return self._locator


async def test_safe_click_presses_allowed_item():
    locator = FakeLocator("조회")
    frame = FakeFrame(locator)
    await safe_click(frame, CFG.search_button, CFG, 100)
    assert locator.clicked == 1 and frame.asked == [CFG.search_button.selector]


@pytest.mark.parametrize("text", ["매수", "주문 조회", "이체", "로그 아웃", "비밀번호 변경", "해지 신청"])
async def test_safe_click_blocks_forbidden_text_even_if_selector_is_allowed(text):
    """US-01-AC6: 설정이 잘못돼 조회 버튼 선택자가 다른 버튼을 가리켜도 누르지 않음."""
    locator = FakeLocator(text)
    with pytest.raises(ReadFailureError) as exc:
        await safe_click(FakeFrame(locator), CFG.search_button, CFG, 100)
    assert locator.clicked == 0 and exc.value.field == "조회 버튼" and exc.value.hint == "BLOCKED"


async def test_safe_click_blocks_items_outside_allow_list():
    for item in (
        CFG.login_mark,
        CFG.account_select,
        Item("주문 버튼", "#order", "x"),
        Item("기타", "#etc", "x"),
    ):
        locator = FakeLocator("조회")
        with pytest.raises(ReadFailureError):
            await safe_click(FakeFrame(locator), item, CFG, 100)
        assert locator.clicked == 0
    renamed = Item("매수 버튼", "#doSearch", "x")  # 허용 목록에 넣어도 이름에 금지 글자가 있으면 막음
    locator = FakeLocator("조회")
    with pytest.raises(ReadFailureError):
        await safe_click(FakeFrame(locator), renamed, replace(CFG, clickable=(renamed,)), 100)
    assert locator.clicked == 0


async def test_safe_click_missing_element_is_read_failure():
    with pytest.raises(ReadFailureError) as exc:
        await safe_click(FakeFrame(FakeLocator(missing=True)), CFG.pension_tab, CFG, 100)
    assert (exc.value.field, exc.value.selector) == ("퇴직연금 탭", CFG.pension_tab.selector)
    assert exc.value.hint == "TIMEOUT"


def test_failure_hint_uses_fixed_words_only():
    """오류 글에 화면 글자가 섞여 있어도 로그에 남는 단서는 정해진 낱말뿐."""
    cases = {
        "<div>홍길동님 안내</div> intercepts pointer events": "COVERED",
        "Element is not attached to the DOM": "DETACHED",
        "element is not visible": "NOT_READY",
        "Timeout 10000ms exceeded.": "TIMEOUT",
        "Target page, context or browser has been closed": "CLOSED",
        "알 수 없는 오류 1234567890-28": "RuntimeError",
    }
    for text, hint in cases.items():
        assert failure_hint(RuntimeError(text)) == hint


async def test_safe_select_only_account_select():
    locator = FakeLocator()
    await safe_select(FakeFrame(locator), CFG.account_select, 1, "퇴직연금(DC)", CFG, 100)
    assert locator.selected == [1]
    for item, text in ((CFG.search_button, "퇴직연금(DC)"), (CFG.account_select, "계좌 해지")):
        with pytest.raises(ReadFailureError):
            await safe_select(FakeFrame(locator), item, 0, text, CFG, 100)
    assert locator.selected == [1]


class FakePage:
    def __init__(self, lands_on=None, fail=False):
        self.url = "about:blank"
        self.lands_on, self.fail = lands_on, fail
        self.visited: list[str] = []
        self.handlers: dict[str, object] = {}
        self.frames: list[FakeFrame] = []

    async def goto(self, url, **kwargs):
        if self.fail:
            raise TimeoutError("느림")
        self.visited.append(url)
        self.url = self.lands_on or url

    def on(self, event, handler):
        self.handlers[event] = handler

    async def bring_to_front(self):
        return None


async def test_safe_goto_stays_on_allowed_host():
    """BR-NAV-04."""
    page = FakePage()
    await safe_goto(page, CFG.balance_url, CFG, 100, "계좌잔고 화면")
    assert page.visited == [CFG.balance_url]
    with pytest.raises(ReadFailureError):
        await safe_goto(page, "https://example.com/", CFG, 100, "x")
    assert page.visited == [CFG.balance_url]  # 이동하지 않음
    with pytest.raises(ReadFailureError):  # 이동 뒤 다른 곳으로 넘어가 있음
        await safe_goto(FakePage(lands_on="https://example.com/login"), CFG.balance_url, CFG, 100, "x")
    with pytest.raises(ReadFailureError) as exc:
        await safe_goto(FakePage(fail=True), CFG.balance_url, CFG, 100, "계좌잔고 화면")
    assert exc.value.field == "계좌잔고 화면"


async def test_dialogs_are_dismissed_and_foreign_frames_skipped():
    page = FakePage()
    attach_dialog_dismiss(page)

    class Dialog:
        dismissed = accepted = 0

        async def dismiss(self):
            Dialog.dismissed += 1

        async def accept(self):
            Dialog.accepted += 1

    await page.handlers["dialog"](Dialog())
    assert (Dialog.dismissed, Dialog.accepted) == (1, 0)

    ours, security = FakeFrame(None), FakeFrame(None, url="https://127.0.0.1:14440/")
    page.frames = [ours, security, FakeFrame(None, url="about:blank")]
    assert allowed_frames(page, CFG) == [ours]
