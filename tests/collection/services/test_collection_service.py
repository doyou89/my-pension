"""수집 서비스 (C6) — 흐름 F1 ~ F3, 실패 원인마다 저장 0건 (KNFR-REL-01), 로그 (BR-CLOG)."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace

import pytest

from pension_manager.collection.domain.models import FAILURE_MESSAGES
from pension_manager.collection.services.collection import (
    STAGE_LOGIN,
    STAGE_NOT_LOGGED_IN,
    CollectionService,
)
from pension_manager.core.domain.models import JobStatus, Source
from pension_manager.core.ports.external import ReadFailureError
from pension_manager.core.services.jobs import JobRunner
from pension_manager.core.services.snapshot_input import SnapshotInputService
from tests.collection.helpers import COLS, NORMAL_TOTAL, build_page, load, tables_from_html
from tests.fakes.broker import FakeBrokerSession, FakeCollector
from tests.fakes.clock import FixedClock
from tests.fakes.data import T0
from tests.fakes.memory_repos import MemoryJobRepository, MemorySnapshotRepository


class Rig:
    def __init__(self, session=None, *, error=None, login_timeout_s=5.0, collect_timeout_s=10):
        clock = FixedClock()
        self.snapshots = MemorySnapshotRepository()
        self.jobs = JobRunner(MemoryJobRepository(), clock)
        self.session = session
        self.collector = FakeCollector(session, error=error)
        self.service = CollectionService(
            self.collector,
            SnapshotInputService(self.snapshots, clock),
            self.jobs,
            COLS,
            login_timeout_s=login_timeout_s,
            collect_timeout_s=collect_timeout_s,
        )

    async def start(self):
        job = await self.service.start_collection()
        await asyncio.sleep(0.01)  # 작업이 로그인 대기에 들어가도록
        return job

    async def run(self, confirm=True):
        job = await self.start()
        if confirm:
            assert self.service.confirm_login(job.id)
        return await self.jobs.wait(job.id)


def _failed(job, code):
    assert (job.status, job.error_code) == (JobStatus.FAILED, code), (job.status, job.error_code)
    return job.error_message


# ---------- 성공 (US-01) ----------


async def test_success_saves_one_auto_snapshot(caplog):
    rig = Rig(FakeBrokerSession(load("normal.html")))
    with caplog.at_level(logging.INFO, logger="pension_manager"):
        job = await rig.start()
        assert rig.jobs.get(job.id).stage_message == STAGE_LOGIN  # US-01-AC1
        assert rig.snapshots.items == []  # 로그인 전에는 아무것도 읽지 않음
        rig.service.confirm_login(job.id)
        done = await rig.jobs.wait(job.id)
    assert done.status is JobStatus.DONE and done.result == {"holdings": 6, "cash": 300_000}
    (snap,) = rig.snapshots.items  # US-01-AC4: 스냅샷 1건
    assert snap.source is Source.AUTO and snap.taken_at == T0 and snap.total == NORMAL_TOTAL
    assert rig.service.result_of(job.id) == {"holdings": 6, "cash": 300_000}
    assert rig.session.close_calls == 1  # 연결만 끊음
    assert not rig.service.signals.waiting(job.id)
    line = next(r.getMessage() for r in caplog.records if "수집 완료" in r.getMessage())
    assert "상품 7" in line and "ETF 3" in line  # BR-CLOG-03
    _assert_no_private_text(caplog)


async def test_start_twice_returns_same_job():
    """BR-JOB-01 · BR-CFAIL-04: 수집은 한 번에 하나."""
    rig = Rig(FakeBrokerSession(load("normal.html")))
    first = await rig.start()
    second = await rig.service.start_collection()
    assert second.id == first.id and rig.collector.open_calls == 1
    rig.service.confirm_login(first.id)
    await rig.jobs.wait(first.id)


async def test_login_not_confirmed_then_retry_in_same_job():
    """BR-LOGIN-04: 로그인 표시가 없으면 안내하고 다시 기다림 (작업은 계속)."""
    rig = Rig(FakeBrokerSession(load("normal.html"), logged_in=[False, True]))
    job = await rig.start()
    rig.service.confirm_login(job.id)
    await asyncio.sleep(0.02)
    waiting = rig.jobs.get(job.id)
    assert waiting.status is JobStatus.RUNNING and waiting.stage_message == STAGE_NOT_LOGGED_IN
    assert rig.session.read_calls == 0
    rig.service.confirm_login(job.id)
    done = await rig.jobs.wait(job.id)
    assert done.status is JobStatus.DONE and rig.session.login_checks == 2


def test_confirm_login_ignores_unknown_job():
    assert Rig(FakeBrokerSession()).service.confirm_login("no-such-job") is False


# ---------- 실패 · 취소: 어떤 원인이든 저장하지 않음 (US-02) ----------


async def test_login_timeout():
    """US-02-AC4."""
    rig = Rig(FakeBrokerSession(load("normal.html")), login_timeout_s=0.05)
    message = _failed(await rig.run(confirm=False), "LOGIN_TIMEOUT")
    assert message == "로그인이 완료되지 않아 수집을 취소했습니다"
    assert rig.snapshots.items == [] and rig.session.read_calls == 0 and rig.session.close_calls == 1


async def test_login_deadline_is_not_extended_by_failed_confirm():
    rig = Rig(FakeBrokerSession(load("normal.html"), logged_in=[False]), login_timeout_s=0.1)
    job = await rig.start()
    rig.service.confirm_login(job.id)
    _failed(await rig.jobs.wait(job.id), "LOGIN_TIMEOUT")


async def test_window_closed_while_waiting_login():
    rig = Rig(FakeBrokerSession(load("normal.html")))
    job = await rig.start()
    rig.session.user_closes_window()
    assert _failed(await rig.jobs.wait(job.id), "BROWSER_CLOSED") == FAILURE_MESSAGES["BROWSER_CLOSED"]
    assert rig.snapshots.items == []


async def test_window_closed_while_reading():
    rig = Rig(FakeBrokerSession(load("normal.html"), read_delay_s=5))
    job = await rig.start()
    rig.service.confirm_login(job.id)
    await asyncio.sleep(0.02)
    rig.session.user_closes_window()
    _failed(await rig.jobs.wait(job.id), "BROWSER_CLOSED")
    assert rig.snapshots.items == []


async def test_cancel_and_overall_timeout():
    """BR-LOGIN-05 · BR-CFAIL-03: 취소 = CANCELLED, 전체 시간 초과 = TIMEOUT. 둘 다 저장 없음 · 연결 정리."""
    rig = Rig(FakeBrokerSession(load("normal.html")))
    job = await rig.start()
    await rig.jobs.cancel(job.id)
    assert rig.jobs.get(job.id).status is JobStatus.CANCELLED
    assert rig.snapshots.items == [] and rig.session.close_calls == 1
    assert not rig.service.signals.waiting(job.id)

    rig = Rig(FakeBrokerSession(load("normal.html"), read_delay_s=5), collect_timeout_s=0.1)
    _failed(await rig.run(), "TIMEOUT")
    assert rig.snapshots.items == [] and rig.session.close_calls == 1


@pytest.mark.parametrize("reason", ["NO_BROWSER", "BROWSER_START_FAILED"])
async def test_browser_unavailable(reason):
    """KNFR-USA-03."""
    rig = Rig(error=reason)
    assert _failed(await rig.run(confirm=False), reason) == FAILURE_MESSAGES[reason]
    assert rig.snapshots.items == []


@pytest.mark.parametrize(
    ("accounts", "code"),
    [
        (("…-02 [종합] 홍길동",), "NO_DC_ACCOUNT"),
        (("…-01 [퇴직연금(DC)] 홍길동", "…-03 [퇴직연금(DC)] 홍길동"), "MULTIPLE_DC_ACCOUNTS"),
    ],
)
async def test_dc_account_count(accounts, code):
    """BR-NAV-02."""
    rig = Rig(FakeBrokerSession(tables_from_html(build_page(accounts=accounts))))
    assert _failed(await rig.run(), code) == FAILURE_MESSAGES[code]
    assert rig.snapshots.items == []


@pytest.mark.parametrize(
    ("fixture", "code", "message"),
    [
        ("column_renamed.html", "READ_FAILED", "매입원금 항목을 읽지 못했습니다"),
        ("second_row_missing.html", "READ_FAILED", "평가손익 항목을 읽지 못했습니다"),
        ("unknown_product.html", "UNKNOWN_PRODUCT", "알 수 없는 상품 종류: 견본 글로벌펀드 (K55101B1234)"),
    ],
)
async def test_screen_changes_fail_without_saving(fixture, code, message):
    """US-02-AC1 · AC2: 원인 문구 + 이전 스냅샷 유지."""
    rig = Rig(FakeBrokerSession(load(fixture)))
    before = await _seed_previous(rig)
    assert _failed(await rig.run(), code) == message
    assert rig.snapshots.items == before


async def test_total_mismatch_and_invalid():
    rig = Rig(FakeBrokerSession(tables_from_html(build_page(total=1))))
    _failed(await rig.run(), "TOTAL_MISMATCH")
    assert rig.snapshots.items == []
    # 보유 0개 + 현금 0원 → U1 입력 검증 BR-IN-09 (빈 스냅샷) 에 걸림 → INVALID
    rig = Rig(FakeBrokerSession(tables_from_html(build_page(products=()))))
    message = _failed(await rig.run(), "INVALID")
    assert "보유 종목이나 예수금이 하나도 없습니다" in message and rig.snapshots.items == []


async def test_adapter_read_failure_is_logged_with_field_selector_and_headers(caplog):
    """US-03-AC3 · KNP-12: 실패 로그 = 항목 이름 · 선택자 · 찾은 열. 금액 · 상품명 · 계좌 글자 없음."""
    error = ReadFailureError("조회 버튼", "#doSearch", ("상품명", "수량"), hint="COVERED")
    rig = Rig(FakeBrokerSession(read_error=error))
    with caplog.at_level(logging.INFO, logger="pension_manager"):
        assert _failed(await rig.run(), "READ_FAILED") == "조회 버튼 항목을 읽지 못했습니다"
    line = next(r for r in caplog.records if "수집 실패" in r.getMessage())
    assert line.levelno == logging.WARNING
    assert '항목 "조회 버튼" 선택자 "#doSearch" 찾은 열 [상품명, 수량] 단서 COVERED' in line.getMessage()
    assert rig.snapshots.items == []


async def test_parse_failure_log_has_found_headers_but_no_values(caplog):
    rig = Rig(FakeBrokerSession(load("column_renamed.html")))
    with caplog.at_level(logging.INFO, logger="pension_manager"):
        await rig.run()
    line = next(r.getMessage() for r in caplog.records if "수집 실패" in r.getMessage())
    assert '항목 "매입원금"' in line and "매입금액(원)" in line
    _assert_no_private_text(caplog)


async def test_unknown_product_log_has_no_name_or_full_code(caplog):
    rig = Rig(FakeBrokerSession(load("unknown_product.html")))
    with caplog.at_level(logging.INFO, logger="pension_manager"):
        await rig.run()
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "UNKNOWN_PRODUCT" in text and "글로벌펀드" not in text and "K55101B1234" not in text


async def test_account_number_never_leaves_adapter_shape(caplog):
    """KNFR-SEC-06: 계좌유형만 받으므로 결과 · 오류 문구 · 로그에 계좌번호 모양이 없음."""
    tables = load("normal.html")
    assert tables.account_labels == ("퇴직연금(DC)", "종합")
    rig = Rig(FakeBrokerSession(replace(tables, account_labels=("종합",))))
    with caplog.at_level(logging.INFO, logger="pension_manager"):
        job = await rig.run()
    assert "홍길동" not in (job.error_message or "")
    _assert_no_private_text(caplog)


async def _seed_previous(rig):
    seed = Rig(FakeBrokerSession(load("normal.html")))
    await seed.run()
    rig.snapshots.items.extend(seed.snapshots.items)
    return list(rig.snapshots.items)


def _assert_no_private_text(caplog):
    text = "\n".join(r.getMessage() for r in caplog.records)
    for word in ("홍길동", "견본 미국주식ETF", "21,000,000", "21000000", "54690000", "300000", "A111110"):
        assert word not in text, word
