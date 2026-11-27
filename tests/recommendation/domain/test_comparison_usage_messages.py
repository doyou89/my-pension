"""비교 (BR-CMP, 예시 1 · 2) · 사용량 · 비용 (RNP-17) · 문구 표 (BR-FB · BR-MSG · BR-PRIV-05) 테스트."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from pension_manager.core.domain import formatting as fmt
from pension_manager.core.domain.models import Holding, Kind
from pension_manager.recommendation.domain import messages as msg
from pension_manager.recommendation.domain.comparison import operating_compare
from pension_manager.recommendation.domain.usage import (
    Usage,
    estimate_cost,
    format_usd,
    per_request_range,
)
from tests.fakes.data import etf, snapshot

BOND = Holding("B", "국채 B", Kind.BOND, 400, eval_amount_override=4_000_000)
TARGETS = [("A", "ETF A", Decimal(40)), ("C", "ETF C", Decimal(20)), ("B", "국채 B", Decimal(35))]


def test_example1_comparison_us_11_ac2():
    """ETF A 50 · 국채 B 40 · 현금 10 → 추천 40 · 20 · 35 · 5: 차이 -10 · +20 · -5 · -5 %p."""
    snap = snapshot(etf("A", 100, 50_000, name="ETF A"), BOND, cash=1_000_000)
    cmp = operating_compare(snap, TARGETS, Decimal(5))
    assert cmp.base_amount == 10_000_000 and cmp.excluded_deposit_amount == 0
    diffs = {r.code: fmt.format_pp(r.diff_ratio) for r in cmp.rows}
    assert diffs == {"A": "-10.00%p", "C": "+20.00%p", "B": "-5.00%p"}
    assert fmt.format_pp(cmp.cash_row.diff_ratio) == "-5.00%p"
    assert fmt.format_pct(cmp.row("A").current_ratio) == "50.00%"


def test_example2_deposit_excluded_br_cmp_01():
    deposit = Holding("DEP1", "정기예금", Kind.DEPOSIT, 1, eval_amount_override=2_000_000)
    snap = snapshot(etf("A", 100, 50_000), BOND, deposit, cash=1_000_000)
    cmp = operating_compare(snap, TARGETS, Decimal(5))
    assert cmp.base_amount == 10_000_000 and cmp.excluded_deposit_amount == 2_000_000
    assert fmt.format_pct(cmp.row("A").current_ratio) == "50.00%"
    assert cmp.row("DEP1") is None


def test_br_cmp_02_holding_only_and_standard_code():
    snap = snapshot(etf("A069500", 10, 10_000), etf("X", 10, 10_000), cash=0)
    cmp = operating_compare(snap, [("069500", "KODEX 200", Decimal(100))], Decimal(0))
    assert fmt.format_pct(cmp.row("069500").current_ratio) == "50.00%"  # A069500 → 069500
    assert cmp.row("X").target_ratio == 0


def test_br_cmp_03_no_snapshot():
    assert operating_compare(None, TARGETS, Decimal(5)) is None


def test_usage_add_and_cost():
    u = Usage().add(1000, 200, 1).add(500, 100).with_requests(3)
    assert (u.input_tokens, u.output_tokens, u.web_searches, u.requests) == (1500, 300, 1, 3)
    # Opus 5.5: 1,000,000 입력 $4 + 100,000 출력 $2 + 검색 5회 $0.05
    assert estimate_cost("claude-opus-5-5", 1_000_000, 100_000, 5) == Decimal("6.05")
    assert estimate_cost("claude-unknown", 1, 1) is None
    assert format_usd(None) == "비용 계산 불가 (가격표에 없는 모델)"
    assert format_usd(Decimal("0.3123")) == "$0.31"


def test_per_request_range_opus():
    low, high = per_request_range("claude-opus-5-5")
    assert Decimal("0.25") < low < Decimal("0.35") and Decimal("0.5") < high < Decimal("0.65")
    assert per_request_range("gemini-4-hydrogen") is None


@pytest.mark.parametrize("reason", msg.FAILURE_REASONS)
@pytest.mark.parametrize("provider", ["gemini", "claude"])
def test_br_fb_01_failure_texts(reason, provider):
    text = msg.failure_message(reason, provider)
    assert text and "{" not in text
    if reason in ("NO_KEY", "AUTH", "API"):
        assert msg.provider_label(provider) in text


def test_br_fb_01_quota_and_time_short():
    assert "오후 5시" in msg.failure_message("QUOTA", "gemini")
    assert msg.failure_message("QUOTA", "claude") == "사용 한도를 넘었습니다. 잠시 후 다시 시도하세요"
    assert msg.failure_message("TIMEOUT", "gemini", time_short=True) == "시간 부족으로 재요청 못 함"
    assert msg.failure_message("NO_KEY", "claude") == "Claude API 키가 설정되지 않았습니다"


def test_br_priv_05_external_notice_us_10_ac4():
    assert "Google 이 제품 개선에 사용할 수 있습니다" in msg.external_notice("gemini")
    assert (
        msg.external_notice("claude")
        == "입력 내용은 외부 LLM (Claude) 으로 전송됩니다. 개인 정보를 적지 마세요"
    )


def test_br_fb_03_status_and_hints():
    assert msg.llm_status_text("gemini", True) == "LLM 사용 가능 (키 설정됨)"
    assert msg.llm_status_text("gemini", False) == "Gemini API 키가 설정되지 않았습니다"
    assert "GEMINI_API_KEY" in msg.key_setup_hint("gemini")
    assert "ANTHROPIC_API_KEY" in msg.key_setup_hint("claude")


def test_br_msg_05_evidence_and_fallback():
    """BR-MSG-01 · 05, RNFR-USA-03 · 04 (NFR-8): 근거 문구 · 참고용 문구 · 대체 안내."""
    assert msg.evidence_text(date(2026, 11, 26)) == "근거 데이터: 공공데이터포털 (기준일 2026-11-26)"
    assert msg.fallback_text(date(2026, 11, 1)) == "2026-11-01 확정 포트폴리오를 계속 사용합니다"
    assert msg.fallback_text(None) is None
    assert msg.DISCLAIMER == "AI 추천은 참고용이며 투자 권유가 아닙니다"
