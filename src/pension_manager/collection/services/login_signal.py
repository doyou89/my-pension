"""로그인 완료 신호 (KLC-07, KNP-05) — 작업 ID → asyncio.Event.

화면의 "로그인 완료" 버튼이 신호를 켜고, 수집 작업이 그 신호를 기다린다. 메모리에만 둠:
앱이 다시 시작되면 U1 이 RUNNING 작업을 정리하므로 (BR-JOB-04) 남겨 둘 필요가 없다.
"""

from __future__ import annotations

import asyncio


class LoginSignals:
    def __init__(self) -> None:
        self._events: dict[str, asyncio.Event] = {}

    def create(self, job_id: str) -> asyncio.Event:
        event = asyncio.Event()
        self._events[job_id] = event
        return event

    def confirm(self, job_id: str) -> bool:
        """신호를 켬. 기다리는 작업이 없으면 (없는 작업 · 끝난 작업) 아무 일도 하지 않음."""
        event = self._events.get(job_id)
        if event is None:
            return False
        event.set()
        return True

    def discard(self, job_id: str) -> None:
        self._events.pop(job_id, None)

    def waiting(self, job_id: str) -> bool:
        return job_id in self._events
