"""추천 서비스 (C9) — 가짜 LLM 으로 F2 · F3 · F4 · F8 · F10 (US-10 · 12 · 14), RNP-01 · 02 · 11 · 16."""

from __future__ import annotations

import asyncio
from decimal import Decimal

from pension_manager.core.domain.models import (
    Holding,
    JobStatus,
    Kind,
    Risk,
    SourceLink,
    WeightLine,
)
from pension_manager.core.ports.external import LlmUnavailableError
from pension_manager.recommendation.domain.draft import RecStatus
from tests.fakes.data import T0, etf, snapshot
from tests.fakes.llm import (
    FakeLlm,
    FakeTimer,
    auth_error,
    format_error,
    good_raw,
    leverage_raw,
    quota,
    server_error,
    target,
)
from tests.recommendation.conftest import FORM, build_u3

SRC = [SourceLink("시장 동향", "https://news.example/a")]


async def run(u3, form=FORM):
    started = await u3.rec.start_recommendation(form)
    assert started.job is not None, started.violations
    job = await u3.jobs.wait(started.job.id)
    record = u3.rec.record_by_job(job.id)
    return job, record


def make(script, **kw):
    timer = FakeTimer()
    llm = FakeLlm(
        script,
        timer=timer,
        **{k: v for k, v in kw.items() if k in ("provider", "model", "web", "call_seconds")},
    )
    return build_u3(llm, **{k: v for k, v in kw.items() if k in ("key_set", "catalog_items", "timeout_s")})


async def test_first_attempt_passes_us_12_ac1():
    u3 = make([good_raw()])
    job, record = await run(u3)
    assert job.status is JobStatus.DONE and job.result["record_id"] == record.id
    assert record.status is RecStatus.PASSED and record.final_attempt == 1 and len(record.attempts) == 1
    assert (
        record.usage.requests == 1 and record.usage.input_tokens == 40_000 and record.usage.cost_usd is None
    )
    assert record.provider == "gemini" and record.model == "gemini-4-hydrogen"
    assert record.price_date.isoformat() == "2026-11-26"
    assert u3.rec.today_requests() == 1


async def test_example3_retry_after_leverage_us_12_ac2():
    """1차 레버리지 (BR-W-05) → 재요청 (위반 메시지 + 초안 요약) → 2차 통과."""
    u3 = make([leverage_raw(), good_raw()])
    _, record = await run(u3)
    assert record.status is RecStatus.PASSED and record.final_attempt == 2
    first = record.attempts[0]
    assert [v.rule for v in first.violations] == ["BR-W-05"]
    feedback = u3.llm.sessions[0].feedbacks[1]
    assert "레버리지 ETF KODEX 레버리지 (122630) 는 DC 매수 불가" in feedback
    assert "069500 40.00%" in feedback and "현금 5.00%" in feedback
    assert first.feedback_sent == feedback
    assert len(u3.llm.sessions) == 1  # 추천 1회 = 대화 1개 (RNP-04)


async def test_br_prv_01_catalog_has_tradable_only_and_price_date():
    u3 = make([good_raw()])
    await run(u3)
    prompt = u3.llm.sessions[0].prompt
    assert "122630" not in prompt.catalog and "114800" not in prompt.catalog  # 레버리지 · 인버스 제외
    assert "069500|KODEX 200|50000|0.52|60000|코스피 200" in prompt.catalog
    assert "KR1035010A12|국고02750-2706(22-4)|9950|2.85|2027-06" in prompt.catalog
    assert "시세 기준일 2026-11-26" in prompt.catalog
    assert "목표 위험자산 비중: 60.00%" in prompt.task and "위험중립형" in prompt.task


async def test_us_10_ac3_no_holdings_or_account_sent():
    """BR-PRIV-01 · 02: 잔고 · 분류 · 확정 포트폴리오 정보가 보내는 글에 없음."""
    u3 = make([leverage_raw(), good_raw()])
    u3.snapshots.save(snapshot(etf("HOLD01", 4321, 98_765, name="비밀보유ETF"), cash=7_777_777))
    u3.targets.confirm(target([WeightLine("069500", "KODEX 200", Decimal(95), Risk.RISK, Kind.ETF)]), [])
    await run(u3)
    session = u3.llm.sessions[0]
    sent = "\n".join(
        [
            session.prompt.system,
            session.prompt.catalog,
            session.prompt.task,
            *[f for f in session.feedbacks if f],
        ]
    )
    for secret in ("HOLD01", "비밀보유ETF", "4321", "98765", "98,765", "7777777", "7,777,777", "95.00%"):
        assert secret not in sent


async def test_br_priv_04_account_like_blocks_before_request():
    u3 = make([good_raw()])
    started = await u3.rec.start_recommendation(FORM | {"free_text": "계좌 1234567890-28 운용"})
    assert started.job is None and [v.rule for v in started.violations] == ["BR-PRIV-04"]
    assert u3.llm.sessions == [] and u3.rec.today_requests() == 0


async def test_br_req_05_no_key_or_empty_catalog():
    no_key = make([good_raw()], key_set=False)
    started = await no_key.rec.start_recommendation(FORM)
    assert started.job is None and "Gemini API 키가 설정되지 않았습니다" in [
        v.message for v in started.violations
    ]
    empty = make([good_raw()], catalog_items=[])
    started = await empty.rec.start_recommendation(FORM)
    assert started.job is None and "먼저 종목 목록을 갱신하세요" in [v.message for v in started.violations]


async def test_br_req_08_condition_violation_no_job_us_10_ac2():
    u3 = make([good_raw()])
    started = await u3.rec.start_recommendation(FORM | {"target_risk_pct": "75"})
    assert started.job is None and [v.rule for v in started.violations] == ["BR-REQ-01"]


async def test_three_violations_us_12_ac5():
    u3 = make([leverage_raw(), leverage_raw(), leverage_raw()])
    job, record = await run(u3)
    assert job.status is JobStatus.DONE
    assert record.status is RecStatus.VIOLATIONS and record.final_attempt == 3
    assert record.display_attempt.has_block


async def test_all_format_errors_failed_format_br_rec_11():
    u3 = make([format_error(), format_error(), format_error()])
    job, record = await run(u3)
    assert job.status is JobStatus.FAILED and job.error_code == "FORMAT"
    assert record.status is RecStatus.FAILED and record.failure.reason == "FORMAT"
    assert job.result["record_id"] == record.id


async def test_format_error_then_pass_feedback():
    u3 = make([format_error(), good_raw()])
    _, record = await run(u3)
    assert record.status is RecStatus.PASSED and record.final_attempt == 2
    assert "정해진 형식 (JSON) 으로 다시 답하세요" in u3.llm.sessions[0].feedbacks[1]
    assert record.usage.input_tokens == 80_000


async def test_last_attempt_format_error_shows_previous():
    u3 = make([leverage_raw(), leverage_raw(), format_error()])
    _, record = await run(u3)
    assert (
        record.status is RecStatus.VIOLATIONS and record.final_attempt == 2 and record.last_was_format_error
    )


async def test_quota_waits_20s_once_then_passes_rnfr_rel_01():
    u3 = make([quota(), good_raw()])
    _, record = await run(u3)
    assert record.status is RecStatus.PASSED and u3.timer.sleeps == [20.0]
    assert record.usage.requests == 2 and u3.rec.today_requests() == 2


async def test_quota_twice_fails_quota_gemini_message():
    u3 = make([quota(), quota()])
    job, record = await run(u3)
    assert job.error_code == "QUOTA" and record.failure.reason == "QUOTA"
    assert "한국 시간 오후 5시" in record.failure.message


async def test_transient_retries_twice_then_api_rnfr_rel_02():
    u3 = make([server_error(), server_error(), server_error()])
    job, record = await run(u3)
    assert job.error_code == "API" and record.usage.requests == 3
    assert len(u3.timer.sleeps) == 2 and 1.6 <= u3.timer.sleeps[0] <= 2.4 and 4.8 <= u3.timer.sleeps[1] <= 7.2


async def test_auth_no_retry_rnfr_rel_03():
    u3 = make([auth_error(), good_raw()])
    job, record = await run(u3)
    assert job.error_code == "AUTH" and record.usage.requests == 1 and u3.timer.sleeps == []
    assert record.failure.message == "Gemini API 키가 올바르지 않습니다"


async def test_time_short_no_retry_us_14_ac2():
    """BR-REC-12: 재요청 전 남은 시간 < 30초 → '시간 부족으로 재요청 못 함', 앞 시도는 편집에 쓰지 않음."""
    u3 = make([leverage_raw(), leverage_raw(), good_raw()], call_seconds=80)
    job, record = await run(u3)
    assert job.status is JobStatus.FAILED and job.error_code == "TIMEOUT"
    assert record.failure.message == "시간 부족으로 재요청 못 함" and record.final_attempt is None
    assert len(record.attempts) == 2


async def test_wait_skipped_when_not_enough_time_rnfr_rel_04():
    u3 = make([quota(), good_raw()], call_seconds=140)
    job, record = await run(u3)
    assert job.error_code == "QUOTA" and u3.timer.sleeps == []


async def test_sdk_timeout_is_remaining_time_rnp_01():
    u3 = make([leverage_raw(), good_raw()], call_seconds=50)
    await run(u3)
    assert u3.llm.timeouts == [180.0, 130.0]


async def test_claude_web_sources_required_and_cost_us_10_ac5():
    u3 = make([good_raw(), good_raw(SRC)], provider="claude", model="claude-opus-5-5", web=True)
    job, record = await run(u3)
    assert record.status is RecStatus.PASSED and record.final_attempt == 2
    assert [v.rule for v in record.attempts[0].violations] == ["BR-REC-09"]
    assert record.usage.cost_usd is not None and record.usage.cost_usd > 0
    assert "sources 에 제목 · 주소로 1개 이상" in u3.llm.sessions[0].prompt.system


async def test_gemini_no_source_rule_us_10_ac5():
    u3 = make([good_raw()])
    _, record = await run(u3)
    assert record.status is RecStatus.PASSED and "sources 는 빈 목록" in u3.llm.sessions[0].prompt.system


async def test_cancel_records_cancelled_br_rec_13():
    u3 = make(["BLOCK"])
    started = await u3.rec.start_recommendation(FORM)
    await asyncio.sleep(0)
    await u3.jobs.cancel(started.job.id)
    record = u3.rec.record_by_job(started.job.id)
    assert u3.jobs.get(started.job.id).status is JobStatus.CANCELLED
    assert record.status is RecStatus.CANCELLED


async def test_running_job_reused_br_job_01():
    u3 = make(["BLOCK"])
    a = await u3.rec.start_recommendation(FORM)
    await asyncio.sleep(0)
    b = await u3.rec.start_recommendation(FORM)
    assert a.job.id == b.job.id and u3.rec.running_job().id == a.job.id
    await u3.jobs.cancel(a.job.id)


async def test_failure_keeps_confirmed_and_fallback_us_14_ac1():
    """RNFR-REL-10 · BR-FB-02: 실패해도 확정 포트폴리오는 그대로, 대체 안내 문구."""
    u3 = make([auth_error()])
    tp = u3.targets.confirm(
        target([WeightLine("069500", "KODEX 200", Decimal(95), Risk.RISK, Kind.ETF)], at=T0), []
    )
    _, record = await run(u3)
    view = u3.rec.outcome_view(record.id)
    assert view.failure_text == "Gemini API 키가 올바르지 않습니다"
    assert view.fallback_text == "2026-11-26 확정 포트폴리오를 계속 사용합니다"
    assert u3.targets.current() == tp and not view.can_edit


async def test_outcome_view_comparison_and_rows_us_11():
    u3 = make([good_raw()])
    u3.snapshots.save(
        snapshot(
            etf("A069500", 100, 50_000, name="KODEX 200"),
            Holding("KR1035010A12", "국채 B", Kind.BOND, 400, eval_amount_override=4_000_000),
            cash=1_000_000,
        )
    )
    _, record = await run(u3)
    view = u3.rec.outcome_view(record.id)
    assert view.can_edit and not view.has_block and view.evidence.endswith("(기준일 2026-11-26)")
    row = {r.line.code: r for r in view.rows}
    assert row["069500"].current_ratio == Decimal("0.5") and row["069500"].diff_ratio == Decimal("-0.1")
    assert row["360750"].current_ratio == 0
    assert view.comparison.cash_row.diff_ratio == Decimal("-0.05")
    assert view.today_requests == 1 and view.cost_text is None and not view.show_web_sources


async def test_outcome_view_missing_record():
    assert make([]).rec.outcome_view(999) is None


async def test_last_request_prefill_br_req_07():
    u3 = make([good_raw()])
    assert u3.rec.last_request() is None
    await run(u3, FORM | {"preferences": "배당"})
    assert u3.rec.last_request().preferences == "배당"


async def test_llm_status_and_check_connection_rnp_18():
    u3 = make([])
    status = u3.rec.llm_status()
    assert status.key_set and status.text == "LLM 사용 가능 (키 설정됨)" and status.cost_range is None
    result = await u3.rec.check_connection()
    assert result.ok and result.message.startswith("연결 확인됨") and u3.rec.today_requests() == 0
    u3.llm.check_error = LlmUnavailableError("AUTH")
    assert (await u3.rec.check_connection()).message == "Gemini API 키가 올바르지 않습니다"
    no_key = make([], key_set=False)
    assert not (await no_key.rec.check_connection()).ok and no_key.llm.checks == 0
    assert "GEMINI_API_KEY" in no_key.rec.llm_status().hint


async def test_claude_status_cost_range():
    u3 = make([], provider="claude", model="claude-opus-5-5", web=True)
    status = u3.rec.llm_status()
    assert status.provider_label == "Claude" and status.cost_range.startswith("1회 예상 비용 약 $0.")
    assert status.external_notice == "입력 내용은 외부 LLM (Claude) 으로 전송됩니다. 개인 정보를 적지 마세요"
