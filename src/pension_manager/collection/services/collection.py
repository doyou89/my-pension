"""잔고 자동 수집 (C6, KLC-06) — US-01 · US-02. 흐름 F1 ~ F3 (business-logic-model.md).

순서 고정 (KNP-06): 브라우저 열기 → 로그인 대기 → 읽기 → 해석 → 변환 · 합계 확인 → U1 입력 검증 → 저장.
저장은 맨 끝 1번뿐이고, 그 앞에서 실패하면 아무것도 저장하지 않는다 (US-02-AC2).
다시 시도하지 않음 (KNP-04) — 사용자가 "잔고 수집" 을 다시 누르면 열려 있는 창으로 바로 다시 수집.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

from pension_manager.collection.domain.convert import to_snapshot
from pension_manager.collection.domain.models import (
    NOT_LOGGED_IN_MESSAGE,
    CollectFailure,
    ColumnNames,
)
from pension_manager.collection.domain.parser import parse_balance
from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.domain.models import Job, JobKind, JobStatus, Snapshot
from pension_manager.core.ports.external import (
    BrokerageCollectorPort,
    BrokerSession,
    BrowserUnavailableError,
    RawTables,
    ReadFailureError,
)
from pension_manager.core.services.jobs import JobContext, JobFailed, JobRunner
from pension_manager.core.services.snapshot_input import SnapshotInputService

from .login_signal import LoginSignals

# 진행 문구 (BR-CUI-02). 화면은 LOGIN_STAGES 로 "로그인 대기" 조각을 고름
STAGE_LOGIN = "브라우저에서 직접 로그인한 뒤 '로그인 완료' 를 누르세요"
STAGE_NOT_LOGGED_IN = NOT_LOGGED_IN_MESSAGE
STAGE_OPENING = "잔고 화면 여는 중"
STAGE_READING = "잔고 읽는 중"
STAGE_SAVING = "저장 중"
LOGIN_STAGES = frozenset({STAGE_LOGIN, STAGE_NOT_LOGGED_IN})

log = get_logger("collection")


class CollectionService:
    def __init__(
        self,
        collector: BrokerageCollectorPort,
        snapshot_input: SnapshotInputService,
        jobs: JobRunner,
        columns: ColumnNames,
        *,
        login_timeout_s: float,
        collect_timeout_s: int,
        signals: LoginSignals | None = None,
    ) -> None:
        self.collector = collector
        self.snapshot_input = snapshot_input
        self.jobs = jobs
        self.columns = columns
        self.login_timeout_s = login_timeout_s
        self.collect_timeout_s = collect_timeout_s
        self.signals = signals or LoginSignals()

    # ---------- F1 · F3 ----------

    async def start_collection(self) -> Job:
        """수집 작업 시작. 이미 수집 중이면 그 작업을 돌려줌 (BR-JOB-01, BR-CFAIL-04)."""
        return await self.jobs.start(
            JobKind.COLLECT, self._run, self.collect_timeout_s, first_message=STAGE_LOGIN
        )

    def confirm_login(self, job_id: str) -> bool:
        """사용자가 "로그인 완료" 를 누름 (BR-LOGIN-04). 대기 중인 작업이 아니면 무시."""
        return self.signals.confirm(job_id)

    def result_of(self, job_id: str) -> dict[str, Any] | None:
        """끝난 수집의 요약 (종목 수 · 예수금) — 현황 화면 알림용 (BR-CUI-03)."""
        job = self.jobs.get(job_id)
        if job is None or job.kind is not JobKind.COLLECT or job.status is not JobStatus.DONE:
            return None
        return job.result

    # ---------- F2 작업 본문 ----------

    async def _run(self, ctx: JobContext) -> dict[str, Any]:
        started = time.perf_counter()
        signal = self.signals.create(ctx.job_id)
        session: BrokerSession | None = None
        closed: asyncio.Task | None = None
        try:
            try:
                session = await self.collector.open_login()
            except BrowserUnavailableError as exc:
                raise CollectFailure(exc.reason) from exc
            closed = asyncio.ensure_future(session.wait_closed())
            await self._wait_login(ctx, session, signal, closed)
            ctx.report(STAGE_OPENING)
            tables = await self._read(ctx, session, closed)
            label = self._dc_account(tables)
            snapshot = to_snapshot(parse_balance(tables, self.columns, label), self.columns)
            ctx.report(STAGE_SAVING)
            saved = self.snapshot_input.save_collected(snapshot.holdings, snapshot.cash, snapshot.taken_at)
            if not isinstance(saved, Snapshot):
                first = saved.violations[0].message if saved.violations else ""
                raise CollectFailure("INVALID", detail=first)
        except CollectFailure as failure:
            self._log_failure(failure)
            raise JobFailed(failure.code, failure.message) from failure
        finally:
            if closed is not None:
                closed.cancel()
            if session is not None:
                with contextlib.suppress(Exception):
                    await session.close()  # 연결만 끊음 — 창은 열어 둠 (BR-LOGIN-06)
            self.signals.discard(ctx.job_id)
        counts = " ".join(f"{kind} {n}" for kind, n in sorted(snapshot.counts.items()))
        # BR-CLOG-03: 금액 없음
        log.info(
            "수집 완료: 상품 %d (%s) %.1f초",
            sum(snapshot.counts.values()),
            counts,
            time.perf_counter() - started,
        )
        return {"holdings": len(snapshot.holdings), "cash": snapshot.cash}

    async def _wait_login(
        self, ctx: JobContext, session: BrokerSession, signal: asyncio.Event, closed: asyncio.Future
    ) -> None:
        """신호 · 창 닫힘 · 마감 중 먼저 온 것 (KNP-05). 마감은 한 번 정하면 늘어나지 않음."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.login_timeout_s
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise CollectFailure("LOGIN_TIMEOUT")
            waiter = asyncio.ensure_future(signal.wait())
            try:
                done, _ = await asyncio.wait(
                    {waiter, closed}, timeout=remaining, return_when=asyncio.FIRST_COMPLETED
                )
            finally:
                waiter.cancel()
            if closed in done:
                raise CollectFailure("BROWSER_CLOSED")
            if not done:
                raise CollectFailure("LOGIN_TIMEOUT")
            if await self._guard(session.is_logged_in(), closed):
                return
            signal.clear()
            ctx.report(STAGE_NOT_LOGGED_IN)  # BR-LOGIN-04: 작업은 계속

    async def _read(self, ctx: JobContext, session: BrokerSession, closed: asyncio.Future) -> RawTables:
        try:
            return await self._guard(session.read_dc_balance(ctx.report), closed)
        except ReadFailureError as exc:
            raise CollectFailure(
                "READ_FAILED",
                field=exc.field,
                selector=exc.selector,
                found_headers=exc.found_headers,
                hint=exc.hint,
            ) from exc

    @staticmethod
    async def _guard(coro, closed: asyncio.Future):
        """화면 동작을 기다리는 동안 창이 닫히면 BROWSER_CLOSED."""
        task = asyncio.ensure_future(coro)
        try:
            done, _ = await asyncio.wait({task, closed}, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:
            task.cancel()
            raise
        if task in done:
            return task.result()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
        raise CollectFailure("BROWSER_CLOSED")

    def _dc_account(self, tables: RawTables) -> str:
        """BR-NAV-02: "퇴직연금(DC)" 계좌가 정확히 1개여야 함."""
        mark = self.columns.dc_account_mark
        found = [label for label in tables.account_labels if mark in label]
        if not found:
            raise CollectFailure("NO_DC_ACCOUNT")
        if len(found) > 1:
            raise CollectFailure("MULTIPLE_DC_ACCOUNTS")
        return found[0]

    @staticmethod
    def _log_failure(failure: CollectFailure) -> None:
        """BR-CLOG-01 · 02, KNP-12: 원인 · 항목 이름 · 선택자 · 찾은 열. 금액 · 상품명 · 계좌 글자 없음."""
        if failure.code == "READ_FAILED":
            headers = ", ".join(failure.found_headers) or "없음"
            log.warning(
                '수집 실패: 원인 READ_FAILED 항목 "%s" 선택자 "%s" 찾은 열 [%s]%s',
                failure.field,
                failure.selector,
                headers,
                f" 단서 {failure.hint}" if failure.hint else "",
            )
        elif failure.code == "UNKNOWN_PRODUCT":
            code = failure.product_code
            log.warning("수집 실패: 원인 UNKNOWN_PRODUCT 코드 모양 %s… (%d자)", code[:2], len(code))
        else:
            log.warning("수집 실패: 원인 %s", failure.code)
