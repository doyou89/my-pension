"""화면을 바꾸는 동작은 이 파일의 함수로만 (KLC-03, KNP-07) — 조회 전용 보장 (FR-1.6, US-01-AC6).

- `safe_click`: 누르기 허용 목록에 있는 항목만, 실제 요소 글자에 금지 글자가 없을 때만 누름
- `safe_select`: 계좌 선택 칸의 항목 고르기 1곳 (고를 항목 글자에 금지 글자 검사)
- `safe_goto`: 삼성증권 주소로만 이동, 이동 뒤 주소도 검사
- 확인 창 (alert · confirm · prompt) 은 항상 닫기 (취소)

이 파일 밖의 U2 코드는 `click` · `goto` · `select_option` 을 부르지 않고, 입력 (`fill` · `type` · `press`) ·
쿠키 · 저장소 함수는 U2 어디에도 없다 (tests/core/test_architecture.py 가 검사).
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from pension_manager.collection.domain.text_rules import clean, forbidden_word_in
from pension_manager.core.ports.external import ReadFailureError

from .selectors import Item, SelectorConfig


def host_allowed(url: str, allowed_host: str) -> bool:
    """주소의 호스트가 allowed_host 또는 그 하위인지 (https 만)."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (host == allowed_host or host.endswith("." + allowed_host))


def allowed_frames(page: Any, cfg: SelectorConfig) -> list[Any]:
    """삼성증권 주소의 frame 만 (보안 프로그램 등의 다른 frame 은 읽지 않음)."""
    return [frame for frame in page.frames if host_allowed(frame.url, cfg.allowed_host)]


def attach_dialog_dismiss(page: Any) -> None:
    """확인 창은 항상 닫기 (BR-NAV-04)."""

    async def on_dialog(dialog: Any) -> None:
        try:
            await dialog.dismiss()
        except Exception:  # 이미 닫힌 창
            return

    page.on("dialog", on_dialog)


async def safe_goto(page: Any, url: str, cfg: SelectorConfig, timeout_ms: int, item_name: str) -> None:
    """삼성증권 주소로만 이동. 이동 뒤 다른 곳에 있으면 읽지 않고 실패."""
    if not host_allowed(url, cfg.allowed_host):
        raise ReadFailureError(item_name, url)
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    except Exception as exc:
        raise ReadFailureError(item_name, url, hint=failure_hint(exc)) from exc
    if not host_allowed(page.url, cfg.allowed_host):
        raise ReadFailureError(item_name, url)


def failure_hint(exc: BaseException) -> str:
    """브라우저 오류를 정해진 낱말로만 줄임 — 오류 글에는 화면 글자가 섞일 수 있어 로그에 그대로 쓰지 않음."""
    text = str(exc)
    if "intercepts pointer events" in text:
        return "COVERED"  # 다른 요소 (안내 창 등) 가 덮고 있음
    if "detached" in text or "not attached" in text:
        return "DETACHED"  # 화면이 다시 그려져 요소가 사라짐
    if "not visible" in text or "not stable" in text or "not enabled" in text:
        return "NOT_READY"
    if "Timeout" in text or isinstance(exc, TimeoutError):
        return "TIMEOUT"
    if "closed" in text:
        return "CLOSED"
    return type(exc).__name__[:40]


def _check_item(item: Item, cfg: SelectorConfig) -> None:
    if item not in cfg.clickable or forbidden_word_in(item.name, cfg.forbidden_words):
        raise ReadFailureError(item.name, item.selector, hint="BLOCKED")


async def safe_click(frame: Any, item: Item, cfg: SelectorConfig, timeout_ms: int) -> None:
    """허용 목록 + 금지 글자 검사를 통과한 요소만 누름 (BR-NAV-03). 설정이 잘못돼도 막음."""
    _check_item(item, cfg)
    try:
        target = frame.locator(item.selector).first
        await target.wait_for(state="attached", timeout=timeout_ms)
        text = clean(await target.inner_text(timeout=timeout_ms))
        if forbidden_word_in(text, cfg.forbidden_words):
            raise ReadFailureError(item.name, item.selector, hint="BLOCKED")
        await target.click(timeout=timeout_ms)
    except ReadFailureError:
        raise
    except Exception as exc:
        raise ReadFailureError(item.name, item.selector, hint=failure_hint(exc)) from exc


async def safe_select(
    frame: Any, item: Item, index: int, option_text: str, cfg: SelectorConfig, timeout_ms: int
) -> None:
    """계좌 선택 칸에서 index 번째 항목을 고름. 대상은 cfg.account_select 뿐."""
    if item != cfg.account_select or forbidden_word_in(option_text, cfg.forbidden_words):
        raise ReadFailureError(item.name, item.selector)
    try:
        # 화면은 이 칸을 숨기고 꾸민 목록을 보여 주므로 force (보이지 않아도 값 변경 이벤트를 보냄)
        await frame.locator(item.selector).first.select_option(index=index, force=True, timeout=timeout_ms)
    except Exception as exc:
        raise ReadFailureError(item.name, item.selector, hint=failure_hint(exc)) from exc
