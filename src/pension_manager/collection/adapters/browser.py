"""수집용 브라우저 프로세스 (KLC-01) — 포트에 떠 있으면 붙고, 없으면 설치된 Edge 를 띄움 (KNP-01 · 02).

이 파일은 Playwright 를 쓰지 않는다 (표준 라이브러리로 프로세스 실행 · 포트 확인만).

- 원격 디버깅 포트는 127.0.0.1 에만 연다 (KNFR-SEC-04). 창이 열려 있는 동안 내 PC 의 다른 프로그램은
  그 포트로 붙을 수 있으므로 README 에서 "사용이 끝나면 창을 닫으세요" 라고 안내한다.
- 프로필 폴더 (`data/browser-profile/`) 는 브라우저만 읽고 쓴다. 앱은 폴더를 만들고 경로만 넘긴다 (KNP-09).
- 앱은 브라우저를 닫지 않는다 — 수집이 끝나도, 앱을 끝내도 창은 그대로 (사용자가 직접 닫음).
  다음 수집 · 다음 실행 때 떠 있으면 그 창에 붙어 다시 쓴다.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import urllib.request
from collections.abc import Callable
from pathlib import Path

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.ports.external import BrowserUnavailableError

DEBUG_HOST = "127.0.0.1"
START_WAIT_S = 20.0  # 띄운 뒤 포트가 응답할 때까지
POLL_S = 0.5
PROBE_TIMEOUT_S = 2.0

log = get_logger("collection.browser")


def default_browser_paths() -> list[Path]:
    """설치된 Edge → Chrome 기본 경로 (Windows)."""
    roots = [
        os.environ.get("PROGRAMFILES(X86)"),
        os.environ.get("PROGRAMFILES"),
        os.environ.get("LOCALAPPDATA"),
    ]
    tails = [Path("Microsoft/Edge/Application/msedge.exe"), Path("Google/Chrome/Application/chrome.exe")]
    return [Path(root) / tail for tail in tails for root in roots if root]


def find_browser(
    configured: str = "",
    candidates: list[Path] | None = None,
    exists: Callable[[Path], bool] = Path.exists,
) -> Path:
    """PM_BROWSER_PATH → Edge → Chrome. 없으면 NO_BROWSER (KNFR-USA-03)."""
    if configured.strip():
        path = Path(configured.strip())
        if exists(path):
            return path
        raise BrowserUnavailableError("NO_BROWSER", "PM_BROWSER_PATH 의 파일이 없습니다")
    for path in default_browser_paths() if candidates is None else candidates:
        if exists(path):
            return path
    raise BrowserUnavailableError("NO_BROWSER")


def build_launch_args(executable: Path, port: int, profile_dir: Path, start_url: str) -> list[str]:
    """Edge 실행 인자 (순수 함수, 테스트 대상). 자동화 표시 인자는 넣지 않음."""
    return [
        str(executable),
        f"--remote-debugging-port={port}",
        f"--remote-debugging-address={DEBUG_HOST}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        start_url,
    ]


def probe(port: int) -> bool:
    """포트에 브라우저 (디버깅 주소) 가 응답하는지."""
    try:
        with urllib.request.urlopen(f"http://{DEBUG_HOST}:{port}/json/version", timeout=PROBE_TIMEOUT_S):
            return True
    except Exception:
        return False


def _spawn(args: list[str]) -> subprocess.Popen:
    # 앱과 떨어진 프로세스: 앱을 끝내도 창은 남고, 다음 실행 때 붙어서 다시 씀 (Q1 A)
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return subprocess.Popen(args, creationflags=flags, close_fds=True)  # noqa: S603 — 인자는 설정 · 상수뿐


class BrowserLauncher:
    def __init__(
        self,
        *,
        port: int,
        profile_dir: Path,
        start_url: str,
        browser_path: str = "",
        probe_fn: Callable[[int], bool] = probe,
        spawn_fn: Callable[[list[str]], object] = _spawn,
        find_fn: Callable[[str], Path] = find_browser,
        start_wait_s: float = START_WAIT_S,
        poll_s: float = POLL_S,
    ) -> None:
        self.port = port
        # 절대 경로로 넘김: 상대 경로면 Edge 가 전용 프로필로 뜨지 않고 이미 떠 있는 기본 Edge 에 탭만 열어
        # 디버깅 포트가 열리지 않음 (2026-11-27 실제 확인)
        self.profile_dir = profile_dir.resolve()
        self.start_url = start_url
        self.browser_path = browser_path
        self._probe = probe_fn
        self._spawn = spawn_fn
        self._find = find_fn
        self._start_wait_s = start_wait_s
        self._poll_s = poll_s
        self.just_launched = False  # 바로 앞 ensure_running 이 새로 띄웠는지

    @property
    def endpoint(self) -> str:
        return f"http://{DEBUG_HOST}:{self.port}"

    async def _alive(self) -> bool:
        return await asyncio.to_thread(self._probe, self.port)

    async def ensure_running(self) -> str:
        """떠 있으면 그 브라우저의 주소, 없으면 띄운 뒤 주소. 오류: BrowserUnavailableError."""
        self.just_launched = False
        if await self._alive():
            return self.endpoint
        executable = self._find(self.browser_path)
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        args = build_launch_args(executable, self.port, self.profile_dir, self.start_url)
        try:
            self._spawn(args)
        except OSError as exc:
            raise BrowserUnavailableError("BROWSER_START_FAILED") from exc
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._start_wait_s
        while loop.time() < deadline:
            if await self._alive():
                self.just_launched = True
                log.info("수집용 브라우저를 열었습니다 (포트 %d)", self.port)
                return self.endpoint
            await asyncio.sleep(self._poll_s)
        raise BrowserUnavailableError("BROWSER_START_FAILED")
