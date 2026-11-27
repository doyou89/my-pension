"""백그라운드 작업 실행기 (C5 · LC-07, NP-05) — BR-JOB-01 ~ 07.

같은 프로세스의 asyncio 작업. 상태 변화마다 DB (JobRepository) 에 기록하고, 화면은 DB 를 조회한다.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.domain.models import BROWSER_JOB_KINDS, Job, JobKind, JobStatus
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.repositories import JobRepository

KEEP_PER_KIND = 20  # BR-JOB-06
POLL_INTERVAL_S = 1.5  # BR-JOB-07 (화면 조회 간격)

log = get_logger("jobs")


class JobConflictError(Exception):
    """BR-JOB-02: 다른 브라우저 작업이 진행 중."""


class JobFailed(Exception):
    """작업 함수가 알려진 원인으로 실패를 알릴 때 (스택 없이 기록, result 도 남김 — U3 추천 · 목록 갱신)."""

    def __init__(self, code: str, message: str, result: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.result = result


class JobContext:
    """작업 함수가 받는 컨텍스트 — 단계 메시지 갱신."""

    def __init__(self, runner: JobRunner, job_id: str) -> None:
        self._runner = runner
        self.job_id = job_id

    def report(self, stage_message: str) -> None:
        self._runner._update(self.job_id, stage_message=stage_message)


JobFn = Callable[[JobContext], Awaitable[dict[str, Any] | None]]


class JobRunner:
    def __init__(self, repo: JobRepository, clock: Clock) -> None:
        self.repo = repo
        self.clock = clock
        self._lock = asyncio.Lock()
        self._tasks: dict[str, asyncio.Task] = {}

    def cleanup_on_start(self) -> int:
        """BR-JOB-04: 앱 시작 때 RUNNING 으로 남은 작업 정리."""
        return self.repo.fail_running("APP_RESTART", "앱 재시작으로 중단됨")

    async def start(self, kind: JobKind, fn: JobFn, timeout_s: int, first_message: str = "시작") -> Job:
        """BR-JOB-01: 같은 종류가 실행 중이면 그 작업을 돌려줌. BR-JOB-02: 브라우저 작업 상호 배제."""
        async with self._lock:
            same = self.repo.running(frozenset({kind}))
            if same:
                return same[0]
            if kind in BROWSER_JOB_KINDS and self.repo.running(BROWSER_JOB_KINDS - {kind}):
                raise JobConflictError("다른 브라우저 작업이 진행 중입니다")
            job = Job(
                id=uuid.uuid4().hex,
                kind=kind,
                status=JobStatus.RUNNING,
                stage_message=first_message,
                started_at=self.clock.now(),
                timeout_s=timeout_s,
            )
            self.repo.save(job)
            self._tasks[job.id] = asyncio.create_task(self._run(job, fn))
            log.info("작업 시작: %s %s", kind.value, job.id)
            return job

    def get(self, job_id: str) -> Job | None:
        return self.repo.get(job_id)

    async def cancel(self, job_id: str) -> None:
        task = self._tasks.get(job_id)
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def wait(self, job_id: str) -> Job | None:
        """테스트 · 내부용: 작업 끝까지 기다림."""
        task = self._tasks.get(job_id)
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)
        return self.get(job_id)

    async def _run(self, job: Job, fn: JobFn) -> None:
        ctx = JobContext(self, job.id)
        try:
            result = await asyncio.wait_for(fn(ctx), timeout=job.timeout_s)
        except TimeoutError:
            self._finish(job.id, JobStatus.FAILED, "응답 시간 초과", error=("TIMEOUT", "응답 시간 초과"))
        except asyncio.CancelledError:
            self._finish(job.id, JobStatus.CANCELLED, "취소됨", error=("CANCELLED", "작업이 취소되었습니다"))
        except JobFailed as exc:
            log.info("작업 실패: %s %s %s", job.kind.value, job.id, exc.code)
            self._finish(job.id, JobStatus.FAILED, "실패", result=exc.result, error=(exc.code, exc.message))
        except Exception as exc:  # 작업 함수 예외는 모두 FAILED 로 기록, 서버는 계속 (NP-05)
            code = getattr(exc, "code", None) or type(exc).__name__
            log.exception("작업 실패: %s %s", job.kind.value, job.id)
            self._finish(job.id, JobStatus.FAILED, "실패", error=(str(code), str(exc) or "작업 실패"))
        else:
            self._finish(job.id, JobStatus.DONE, "완료", result=result or {})
        finally:
            self._tasks.pop(job.id, None)
            self.repo.prune(job.kind, KEEP_PER_KIND)

    def _update(self, job_id: str, **changes: Any) -> None:
        current = self.repo.get(job_id)
        if current is None or current.status.finished:  # BR-JOB-05: 끝난 작업은 바뀌지 않음
            return
        self.repo.save(replace(current, **changes))

    def _finish(
        self,
        job_id: str,
        status: JobStatus,
        message: str,
        *,
        result: dict | None = None,
        error: tuple[str, str] | None = None,
    ) -> None:
        current = self.repo.get(job_id)
        if current is None or current.status.finished:
            return
        self.repo.save(
            replace(
                current,
                status=status,
                stage_message=message,
                finished_at=self.clock.now(),
                result=result,
                error_code=error[0] if error else None,
                error_message=error[1] if error else None,
            )
        )
        log.info("작업 종료: %s %s %s", current.kind.value, job_id, status.value)
