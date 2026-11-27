"""마감 시각 · 재시도 실행기 (RLC-06, RNP-01 · RNP-02) — 재시도는 이 한 곳에서만 (SDK 자동 재시도는 끔).

| 원인 | 재시도 | 대기 |
| QUOTA (429) | 1번 | 20초 |
| 일시 오류 (5xx · 연결) | 2번 | 2초 → 6초 (± 20%) |
| AUTH · NO_KEY · 일시 아닌 API · TIMEOUT | 0번 | — |

대기 전 남은 시간이 (대기 + 30초) 보다 짧으면 기다리지 않고 끝냄 (RNFR-REL-04).
"""

from __future__ import annotations

import asyncio
import math
import random
import time
from collections.abc import Awaitable, Callable
from typing import Protocol

from pension_manager.core.ports.external import LlmUnavailableError, ProgressFn

QUOTA_WAIT_S = 20.0
QUOTA_RETRIES = 1
TRANSIENT_WAITS_S = (2.0, 6.0)
MIN_REMAINING_S = 30.0  # 재요청 · 대기 뒤에 남아야 하는 시간 (BR-REC-12)
JITTER = (0.8, 1.2)


class Timer(Protocol):
    def monotonic(self) -> float: ...

    async def sleep(self, seconds: float) -> None: ...


class SystemTimer:
    def monotonic(self) -> float:
        return time.monotonic()

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


class Deadline:
    """작업 시작 때 마감 시각을 한 번 정함 (RNP-01)."""

    def __init__(self, timer: Timer, total_s: float) -> None:
        self.timer = timer
        self.total_s = total_s
        self.ends_at = timer.monotonic() + total_s

    def remaining(self) -> float:
        return max(0.0, self.ends_at - self.timer.monotonic())

    def elapsed(self) -> float:
        return self.total_s - (self.ends_at - self.timer.monotonic())


async def call_with_retry[T](
    call: Callable[[float], Awaitable[T]],
    *,
    deadline: Deadline,
    timer: Timer,
    progress: ProgressFn,
    on_request: Callable[[], None],
    jitter: Callable[[float, float], float] = random.uniform,
) -> T:
    """call(남은 시간 초) 를 원인별 규칙으로 다시 시도.

    on_request = 요청을 보내기 직전에 부름 (요청 수 집계, RNP-16).
    """
    quota_retries = 0
    transient_retries = 0
    while True:
        remaining = deadline.remaining()
        if remaining <= 0:
            raise LlmUnavailableError("TIMEOUT", "응답 시간 초과")
        on_request()
        try:
            return await call(remaining)
        except LlmUnavailableError as exc:
            if exc.reason == "QUOTA" and quota_retries < QUOTA_RETRIES:
                wait = QUOTA_WAIT_S
                quota_retries += 1
            elif (
                exc.transient
                and exc.reason in ("NETWORK", "API")
                and transient_retries < len(TRANSIENT_WAITS_S)
            ):
                wait = TRANSIENT_WAITS_S[transient_retries] * jitter(*JITTER)
                transient_retries += 1
            else:
                raise
            if deadline.remaining() < wait + MIN_REMAINING_S:
                raise
            progress(f"잠시 후 다시 시도 ({math.ceil(wait)}초)")
            await timer.sleep(wait)
