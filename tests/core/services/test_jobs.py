"""작업 실행기 — BR-JOB-01 ~ 06 (NP-05)."""

from __future__ import annotations

import asyncio

import pytest

from pension_manager.core.domain.models import Job, JobKind, JobStatus
from pension_manager.core.services.jobs import JobConflictError, JobRunner
from tests.fakes.clock import FixedClock
from tests.fakes.memory_repos import MemoryJobRepository


@pytest.fixture
def runner():
    return JobRunner(MemoryJobRepository(), FixedClock())


async def test_done_with_stage_messages(runner):
    seen = []

    async def work(ctx):
        ctx.report("웹 검색 중")
        seen.append(runner.get(ctx.job_id).stage_message)
        return {"n": 1}

    job = await runner.start(JobKind.RECOMMEND, work, timeout_s=5)
    assert job.status is JobStatus.RUNNING
    done = await runner.wait(job.id)
    assert seen == ["웹 검색 중"]
    assert done.status is JobStatus.DONE and done.result == {"n": 1} and done.finished_at is not None


async def test_same_kind_returns_running_job(runner):
    """BR-JOB-01."""
    gate = asyncio.Event()

    async def work(ctx):
        await gate.wait()

    first = await runner.start(JobKind.RECOMMEND, work, timeout_s=5)
    second = await runner.start(JobKind.RECOMMEND, work, timeout_s=5)
    assert second.id == first.id
    gate.set()
    assert (await runner.wait(first.id)).status is JobStatus.DONE


async def test_collect_runs_alongside_other_kinds(runner):
    """BR-JOB-02 (U2 BR-CFAIL-04 로 고침): 브라우저 작업은 COLLECT 뿐 → 목록 갱신 · 추천과 동시에 실행."""
    gate = asyncio.Event()

    async def work(ctx):
        await gate.wait()

    collect = await runner.start(JobKind.COLLECT, work, timeout_s=5)
    catalog = await runner.start(JobKind.CATALOG, work, timeout_s=5)
    other = await runner.start(JobKind.RECOMMEND, work, timeout_s=5)
    assert len({collect.id, catalog.id, other.id}) == 3
    gate.set()
    for job in (collect, catalog, other):
        assert (await runner.wait(job.id)).status is JobStatus.DONE


async def test_browser_job_conflict(runner, monkeypatch):
    """브라우저 작업 종류가 둘 이상이면 서로 막음 (규칙 자체는 유지)."""
    from pension_manager.core.services import jobs as jobs_module

    monkeypatch.setattr(jobs_module, "BROWSER_JOB_KINDS", frozenset({JobKind.COLLECT, JobKind.CATALOG}))
    gate = asyncio.Event()

    async def work(ctx):
        await gate.wait()

    collect = await runner.start(JobKind.COLLECT, work, timeout_s=5)
    with pytest.raises(JobConflictError):
        await runner.start(JobKind.CATALOG, work, timeout_s=5)
    gate.set()
    await runner.wait(collect.id)


async def test_timeout(runner):
    """BR-JOB-03 · US-14-AC2 기반: 시간 초과 → FAILED (TIMEOUT)."""

    async def slow(ctx):
        await asyncio.sleep(5)

    job = await runner.start(JobKind.RECOMMEND, slow, timeout_s=0.05)
    done = await runner.wait(job.id)
    assert done.status is JobStatus.FAILED and done.error_code == "TIMEOUT"
    assert done.error_message == "응답 시간 초과"


async def test_exception_and_cancel(runner):
    class Boom(Exception):
        code = "LOGIN_TIMEOUT"

    async def fail(ctx):
        raise Boom("로그인이 완료되지 않음")

    job = await runner.start(JobKind.COLLECT, fail, timeout_s=5)
    done = await runner.wait(job.id)
    assert done.status is JobStatus.FAILED and done.error_code == "LOGIN_TIMEOUT"

    async def forever(ctx):
        await asyncio.sleep(10)

    job = await runner.start(JobKind.COLLECT, forever, timeout_s=30)
    await asyncio.sleep(0)
    await runner.cancel(job.id)
    assert runner.get(job.id).status is JobStatus.CANCELLED
    await runner.cancel("unknown")
    assert await runner.wait("unknown") is None


async def test_finished_job_not_changed(runner):
    """BR-JOB-05: 끝난 작업에 report · finish 해도 바뀌지 않음."""

    async def work(ctx):
        return None

    job = await runner.start(JobKind.RECOMMEND, work, timeout_s=5)
    done = await runner.wait(job.id)
    runner._update(job.id, stage_message="바뀜?")
    runner._finish(job.id, JobStatus.FAILED, "x")
    assert runner.get(job.id) == done and done.result == {}
    runner._update("missing", stage_message="x")


def test_cleanup_on_start(runner):
    """BR-JOB-04."""
    runner.repo.save(Job("r1", JobKind.COLLECT, JobStatus.RUNNING, "진행", FixedClock().now(), 10))
    assert runner.cleanup_on_start() == 1
    assert runner.get("r1").error_code == "APP_RESTART"


async def test_prune_keeps_20(runner):
    """BR-JOB-06."""

    async def work(ctx):
        return None

    for _ in range(23):
        runner.clock.advance(seconds=1)
        job = await runner.start(JobKind.RECOMMEND, work, timeout_s=5)
        await runner.wait(job.id)
    assert len(runner.repo.items) == 20
