"""추천 조건 (BR-REQ · BR-PRIV-04) · 응답 검증 (BR-REC) · 편집 검사 (BR-TP) — 검산 예시 3 ~ 6."""

from __future__ import annotations

import time
from decimal import Decimal

import pytest

from pension_manager.core.domain.models import (
    Classification,
    DcRules,
    Kind,
    Profile,
    RecommendationRequest,
    Risk,
    Severity,
    SourceLink,
    TargetOrigin,
    WeightLine,
)
from pension_manager.core.ports.external import RawLine, RawRecommendation
from pension_manager.recommendation.domain.catalog import make_instrument
from pension_manager.recommendation.domain.draft import (
    Attempt,
    EditLine,
    Failure,
    PortfolioDraft,
    RecStatus,
    check_portfolio_draft,
    check_recommendation,
    classification_changes,
    decide,
    fix_small_sum,
    format_error_violation,
    looks_like_account,
    normalize,
    parse_request,
)
from tests.fakes.data import T0, builtin_classes, class_id
from tests.fakes.instruments import catalog

RULES = DcRules()
BOND = "KR1035010A12"


def form(**kw) -> dict[str, str]:
    base = {"target_risk_pct": "60", "profile": "NEUTRAL", "min_count": "3", "max_count": "8"}
    return base | kw


def raw(*lines: tuple, cash="5", summary="분산 투자", sources=()) -> RawRecommendation:
    return RawRecommendation(
        lines=tuple(RawLine(c, n, w, r, "이유") for c, n, w, r in lines),
        cash_weight=cash,
        strategy_summary=summary,
        sources=tuple(sources),
    )


def req(target="60", lo=3, hi=8) -> RecommendationRequest:
    return RecommendationRequest(Decimal(target), min_count=lo, max_count=hi)


def run_check(r: RawRecommendation, request=None, *, require_sources=False, cat=None):
    cat = cat or catalog()
    draft, fmt = normalize(r, cat, {}, builtin_classes())
    draft = fix_small_sum(draft, RULES.sum_tolerance_pct)
    return draft, fmt + check_recommendation(
        draft, request or req(), cat, RULES, require_sources=require_sources
    )


# ---------- BR-REQ ----------


def test_br_req_parse_ok_defaults():
    request, v = parse_request(form(preferences="  배당 선호 ", free_text="연금 10,000,000원 운용"))
    assert v == [] and request.target_risk_pct == Decimal("60.00") and request.profile is Profile.NEUTRAL
    assert request.preferences == "배당 선호" and (request.min_count, request.max_count) == (3, 8)


@pytest.mark.parametrize("value", ["75", "-1", "abc", "", "60.123"])
def test_br_req_01_target_range_us_10_ac2(value):
    request, v = parse_request(form(target_risk_pct=value))
    assert request is None and [x.rule for x in v] == ["BR-REQ-01"]
    assert v[0].message == "0 ~ 70% 사이로 입력하세요"


def test_br_req_02_profile():
    assert [x.rule for x in parse_request(form(profile="YOLO"))[1]] == ["BR-REQ-02"]


def test_br_req_03_text_length():
    v = parse_request(form(preferences="가" * 201, free_text="나" * 1001))[1]
    assert [x.rule for x in v] == ["BR-REQ-03", "BR-REQ-03"]
    assert parse_request(form(exclusions="다" * 200))[1] == []


@pytest.mark.parametrize(("lo", "hi"), [("0", "8"), ("3", "16"), ("9", "8"), ("a", "8")])
def test_br_req_04_counts(lo, hi):
    assert [x.rule for x in parse_request(form(min_count=lo, max_count=hi))[1]] == ["BR-REQ-04"]


def test_br_req_08_all_violations_at_once():
    v = parse_request(form(target_risk_pct="80", profile="X", min_count="0"))[1]
    assert {x.rule for x in v} == {"BR-REQ-01", "BR-REQ-02", "BR-REQ-04"}


@pytest.mark.parametrize(
    ("text", "blocked"),
    [
        ("계좌 12345678 로 운용", True),
        ("1234-5678-90", True),
        ("1234567890-28", True),
        ("1234 5678", True),
        ("10,000,000원 투자", False),
        ("1천만원", False),
        ("2045년 은퇴", False),
        ("1234567", False),
    ],
)
def test_br_priv_04_account_like(text, blocked):
    assert looks_like_account(text) is blocked
    request, v = parse_request(form(free_text=text))
    assert ([x.rule for x in v] == ["BR-PRIV-04"]) is blocked


# ---------- BR-REC-02 · 03 정규화 · 형식 ----------


def test_br_rec_02_normalize_code_name_round_class():
    r = raw(("A069500", "아무 이름", "33.333", "SAFE"), (BOND, "국채", 66.667, "SAFE"), cash="0")
    draft, v = normalize(r, catalog(), {}, builtin_classes())
    assert v == []
    a, b = draft.lines
    assert (a.code, a.raw_code, a.name) == ("069500", "A069500", "KODEX 200")  # 목록 이름
    assert a.weight_pct == Decimal("33.33") and b.weight_pct == Decimal("66.67")
    assert a.risk is Risk.RISK and a.asset_class == "국내주식 ETF" and a.risk_mismatch  # AI: 안전
    assert b.kind is Kind.BOND and b.asset_class == "국채" and not b.risk_mismatch
    assert any("33.333 → 33.33" in x for x in draft.adjustments)


def test_br_rec_02_saved_classification_used():
    saved = {"069500": Classification("069500", class_id("채권 ETF"), Risk.SAFE, T0)}
    draft, _ = normalize(raw(("069500", "", "40", "SAFE")), catalog(), saved, builtin_classes())
    assert draft.lines[0].risk is Risk.SAFE and not draft.lines[0].risk_mismatch


def test_br_rec_03_format_and_duplicates():
    r = RawRecommendation(
        lines=(
            RawLine("069500", "A", "사십", "RISKY", "이유"),
            RawLine("069500", "A", "10", "RISKY", ""),
            RawLine("", "?", "10", "RISKY", "이유"),
        ),
        cash_weight="x",
        strategy_summary="",
    )
    _, v = normalize(r, catalog(), {}, builtin_classes())
    messages = [x.message for x in v]
    assert all(x.rule == "BR-REC-03" and x.severity is Severity.BLOCK for x in v)
    assert any("069500 의 비중이 0 ~ 100 사이 숫자가 아닙니다" in m for m in messages)
    assert any("추천 이유가 없습니다" in m for m in messages)
    assert any("종목코드가 없습니다" in m for m in messages)
    assert any("069500 이(가) 2번 나옵니다" in m for m in messages)
    assert any("현금 비중" in m for m in messages) and any("전략 요약" in m for m in messages)


def test_br_rec_03_unreadable_response_violation():
    assert format_error_violation("JSON 아님").rule == "BR-REC-03"


def test_sources_only_http():
    r = raw(
        ("069500", "", "95", "RISKY"),
        sources=[SourceLink("a", "https://x.kr"), SourceLink("b", "javascript:alert(1)")],
    )
    draft, _ = normalize(r, catalog(), {}, builtin_classes())
    assert [s.url for s in draft.sources] == ["https://x.kr"]


# ---------- 예시 4: BR-REC-04 합계 오차 ----------


def test_example4_small_sum_fixed_with_cash():
    """US-12-AC3 반대 경우: 33.33 × 3 = 99.99 → 현금 +0.01."""
    r = raw(("069500", "", "33.33", ""), ("360750", "", "33.33", ""), (BOND, "", "33.33", ""), cash="0")
    draft, v = run_check(r, req("70"))
    assert draft.cash_weight_pct == Decimal("0.01") and "합계 맞춤: 현금 +0.01%p" in draft.adjustments
    assert "BR-W-02" not in [x.rule for x in v]


def test_example4_sum_95_violates_us_12_ac3():
    r = raw(("069500", "", "40", ""), ("360750", "", "20", ""), (BOND, "", "30", ""), cash="5")
    _, v = run_check(r)
    assert any(x.rule == "BR-W-02" and "95.00%" in x.message and x.severity is Severity.BLOCK for x in v)


def test_example4_fix_would_make_cash_negative():
    r = raw(("069500", "", "60.03", ""), ("360750", "", "0", ""), (BOND, "", "40", ""), cash="0.02")
    draft, v = run_check(r)
    assert draft.cash_weight_pct == Decimal("0.02") and any(x.rule == "BR-W-02" for x in v)


# ---------- 예시 5: BR-REC-05 · 06 목표 범위 ----------


def lines_with_risk(risk: str) -> RawRecommendation:
    safe = Decimal(100) - Decimal(risk)
    return raw(("069500", "", risk, ""), (BOND, "", str(safe), ""), ("148070", "", "0", ""), cash="0")


@pytest.mark.parametrize(
    ("target", "risk", "rule", "severity"),
    [
        ("60", "60", None, None),
        ("60", "55", None, None),
        ("60", "50", "BR-REC-06", Severity.CONDITION),
        ("60", "65", "BR-W-03", Severity.CONDITION),
        ("60", "75", "BR-W-03", Severity.BLOCK),
        ("3", "0", None, None),
    ],
)
def test_example5_target_range(target, risk, rule, severity):
    _, v = run_check(lines_with_risk(risk), req(target))
    found = [x for x in v if x.rule in ("BR-W-03", "BR-REC-06")]
    if rule is None:
        assert found == []
    else:
        assert [(x.rule, x.severity) for x in found] == [(rule, severity)]


def test_br_rec_05_combined_message_us_12_ac4():
    _, v = run_check(lines_with_risk("75"), req("60"))
    assert [x.message for x in v if x.rule == "BR-W-03"] == ["위험자산 75.00% 가 목표 60.00% · 한도 70% 초과"]


def test_br_rec_06_message():
    _, v = run_check(lines_with_risk("50"), req("60"))
    assert "위험자산 50.00% 가 목표 60.00% 보다 5%p 넘게 낮습니다" in [x.message for x in v]


# ---------- 예시 3: BR-REC-07 매수 가능 ----------


def test_example3_leverage_blocked_us_12_ac2():
    r = raw(("069500", "", "40", ""), ("122630", "", "20", ""), (BOND, "", "35", ""))
    _, v = run_check(r)
    assert [(x.rule, x.message, x.severity) for x in v] == [
        ("BR-W-05", "레버리지 ETF KODEX 레버리지 (122630) 는 DC 매수 불가", Severity.BLOCK)
    ]


def test_example3_second_attempt_passes_us_12_ac1():
    r = raw(("069500", "", "40", ""), ("360750", "", "20", ""), (BOND, "", "35", ""))
    _, v = run_check(r)
    assert v == []


def test_br_rec_07_unknown_code_us_12_ac6():
    r = raw(("069500", "", "40", ""), ("999999", "없는 종목", "20", ""), (BOND, "", "35", ""))
    _, v = run_check(r)
    assert any(x.message == "종목코드 999999 를 찾을 수 없음" for x in v)


# ---------- BR-REC-08 · 09 ----------


def test_br_rec_08_count():
    r = raw(("069500", "", "60", ""), (BOND, "", "35", ""))
    _, v = run_check(r, req("60", lo=3, hi=8))
    assert [(x.rule, x.message) for x in v] == [("BR-REC-08", "종목 수 2개가 조건 3 ~ 8개를 벗어납니다")]


def test_br_rec_09_sources_only_when_required():
    r = raw(("069500", "", "40", ""), ("360750", "", "20", ""), (BOND, "", "35", ""))
    assert run_check(r, require_sources=False)[1] == []
    v = run_check(r, require_sources=True)[1]
    assert [(x.rule, x.severity) for x in v] == [("BR-REC-09", Severity.CONDITION)]
    with_src = raw(
        ("069500", "", "40", ""),
        ("360750", "", "20", ""),
        (BOND, "", "35", ""),
        sources=[SourceLink("기사", "https://news.example/a")],
    )
    assert run_check(with_src, require_sources=True)[1] == []


# ---------- BR-REC-11 · 12 결과 판정 ----------


def _attempt(n, ok=True, formed=True):
    draft, _ = normalize(raw(("069500", "", "95", "")), catalog(), {}, builtin_classes())
    v = () if ok else (format_error_violation("x"),)
    return Attempt(n, draft if formed else None, v, None if formed else "x")


def test_br_rec_11_decide():
    assert decide([_attempt(1, ok=False), _attempt(2)], None)[:2] == (RecStatus.PASSED, 2)
    assert decide([_attempt(1, ok=False), _attempt(2, ok=False), _attempt(3, ok=False, formed=False)], None)[
        :2
    ] == (RecStatus.VIOLATIONS, 2)
    status, final, failure = decide([_attempt(n, ok=False, formed=False) for n in (1, 2, 3)], None)
    assert (status, final, failure.reason) == (RecStatus.FAILED, None, "FORMAT")


def test_br_rec_12_failure_and_cancel():
    assert decide([_attempt(1)], Failure("TIMEOUT", "응답 시간 초과"))[:2] == (RecStatus.FAILED, None)
    assert decide([], Failure("CANCELLED", "취소"))[0] is RecStatus.CANCELLED


def test_rnfr_perf_06_validation_2000_instruments_under_1s():
    items = [
        make_instrument(code=f"A{300000 + i:06d}", name=f"ETF {i}", source_type="ETF") for i in range(2000)
    ]
    cat = catalog(items)
    lines = tuple((f"{300000 + i:06d}", "", "6.25", "") for i in range(15))
    r = raw(*lines, cash="6.25")
    start = time.perf_counter()
    draft, fmt = normalize(r, cat, {}, builtin_classes())
    check_recommendation(draft, req("70", 1, 15), cat, RULES, require_sources=False)
    assert time.perf_counter() - start < 1.0


# ---------- 예시 6: BR-TP-03 · 04 편집 · 확정 검사 ----------


def edit(code, weight, kind=Kind.ETF, risk=Risk.RISK, ac="국내주식 ETF") -> EditLine:
    return EditLine(code, code, kind, weight, class_id(ac), risk)


def draft_of(*lines: EditLine, cash="5") -> PortfolioDraft:
    return PortfolioDraft(TargetOrigin.MANUAL, tuple(lines), cash)


def test_example6_confirm_ok_us_13_ac2():
    d = draft_of(edit("069500", "40"), edit("360750", "20"), edit(BOND, "35", Kind.BOND, Risk.SAFE, "국채"))
    check = check_portfolio_draft(d, catalog(), builtin_classes())
    assert check.can_confirm and check.total_pct == Decimal(100) and check.risk_pct == Decimal(60)


def test_example6_sum_99_us_13_ac3():
    d = draft_of(
        edit("069500", "40"), edit("360750", "20"), edit(BOND, "35", Kind.BOND, Risk.SAFE, "국채"), cash="4"
    )
    check = check_portfolio_draft(d, catalog(), builtin_classes())
    assert [v.message for v in check.violations] == ["비중 합계 99.00% ≠ 100%"]


def test_example6_risk_71_us_13_ac4():
    d = draft_of(
        edit("069500", "51"), edit("360750", "20"), edit(BOND, "29", Kind.BOND, Risk.SAFE, "국채"), cash="0"
    )
    check = check_portfolio_draft(d, catalog(), builtin_classes())
    assert [v.message for v in check.violations] == ["위험자산 71.00% > 70%"]


def test_br_tp_03_no_floor_or_target_check_and_duplicates():
    """확정 단계: 목표 하한 · 목표 초과 검사 없음, 같은 종목 2줄은 위반, 모두 BLOCK."""
    d = draft_of(edit("069500", "30"), edit("069500", "20"), edit(BOND, "45", Kind.BOND, Risk.SAFE, "국채"))
    check = check_portfolio_draft(d, catalog(), builtin_classes())
    assert [v.rule for v in check.violations] == ["BR-TP-03"]
    assert all(v.severity is Severity.BLOCK for v in check.violations)


def test_br_tp_03_bad_weight_tradable_and_cash_class():
    d = draft_of(edit("069500", "abc"), edit("122630", "50"), edit("360750", "45", ac="현금"), cash="5")
    check = check_portfolio_draft(d, catalog(), builtin_classes())
    rules = [v.rule for v in check.violations]
    assert "BR-W-01" in rules and "BR-W-05" in rules and "BR-CL-05" in rules and check.total_pct is None


def test_br_tp_07_cash_only_and_br_cat_05_empty_catalog():
    assert check_portfolio_draft(draft_of(cash="100"), catalog(), builtin_classes()).can_confirm
    empty = check_portfolio_draft(draft_of(cash="100"), catalog([]), builtin_classes())
    assert [v.rule for v in empty.violations] == ["BR-CAT-05"]


def test_br_risk_u3_04_only_changed_classifications():
    lines = [
        WeightLine("069500", "KODEX 200", Decimal(40), Risk.RISK, Kind.ETF, "국내주식 ETF"),  # 기본값과 같음
        WeightLine("148070", "KOSEF 국고채10년", Decimal(30), Risk.SAFE, Kind.ETF, "채권 ETF"),  # 다름
        WeightLine(BOND, "국고", Decimal(30), Risk.SAFE, Kind.BOND, "국채"),  # 기본값과 같음
    ]
    assert classification_changes(lines, {}, builtin_classes()) == [
        ("148070", class_id("채권 ETF"), Risk.SAFE)
    ]
