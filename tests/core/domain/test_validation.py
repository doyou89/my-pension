"""입력 검증 BR-IN-01 ~ 11 (US-04-AC3, US-05-AC3) · 비중 검증 BR-W-01 ~ 05."""

from decimal import Decimal

import pytest

from pension_manager.core.domain.models import Kind, Risk, WeightLine
from pension_manager.core.domain.validation import (
    RawHoldingRow,
    validate_request,
    validate_snapshot_input,
    validate_tradable,
    validate_weights,
)


def row(no, code="A111110", name="ETF", kind="ETF", qty="10", price="1000", **kw):
    return RawHoldingRow(row_no=no, code=code, name=name, kind=kind, quantity=qty, price=price, **kw)


def rules(result):
    return [v.rule for v in result.violations]


def test_valid_rows_produce_holdings():
    res = validate_snapshot_input(
        [
            row(1, code="a111110", qty="2,000", price="10,500", avg_price="11,250"),
            row(
                2,
                code="KR1035010A12",
                kind="채권",
                qty="20000000",
                price="",
                eval_amount="14110000",
                cost_amount="17000000",
            ),
            row(3, code="100001", kind="예금", qty="5000000", price="0", eval_amount="5100000"),
        ],
        "123,450",
    )
    assert res.ok, res.violations
    etf, bond, dep = res.holdings
    assert etf.code == "A111110" and etf.quantity == 2000 and etf.price == 10500 and etf.avg_price == 11250
    assert (
        bond.kind is Kind.BOND
        and bond.eval_amount_override == 14_110_000
        and bond.cost_override == 17_000_000
    )
    assert dep.price is None and dep.eval_amount == 5_100_000
    assert res.cash == 123_450


def test_us04_ac3_negative_qty_and_missing_price():
    """US-04-AC3: 수량 -5 행과 현재가 빈칸 행 → 둘 다 오류, 저장 대상 없음 (BR-IN-03 · 01 · 10)."""
    res = validate_snapshot_input([row(1, qty="-5"), row(2, code="B1", price="")], "0")
    assert not res.ok
    msgs = " ".join(v.message for v in res.violations)
    assert "1행: 수량은 0 이상" in msgs and "2행: 현재가는 필수" in msgs
    assert res.holdings == []


def test_us05_ac3_quantity_not_number():
    """US-05-AC3 · BR-IN-03: 수량 "abc" → "수량이 숫자가 아닙니다"."""
    res = validate_snapshot_input([row(1), row(2, code="B1", qty="abc"), row(3, code="C1")], "0")
    assert rules(res) == ["BR-IN-03"]
    assert "2행: 수량이 숫자가 아닙니다" in res.violations[0].message
    assert res.holdings == []


@pytest.mark.parametrize(
    ("kw", "rule"),
    [
        ({"code": ""}, "BR-IN-01"),
        ({"name": ""}, "BR-IN-01"),
        ({"kind": ""}, "BR-IN-01"),
        ({"qty": ""}, "BR-IN-01"),
        ({"code": "AB-12"}, "BR-IN-02"),
        ({"code": "CASH"}, "BR-IN-02"),
        ({"code": "A" * 13}, "BR-IN-02"),
        ({"price": "0"}, "BR-IN-04"),
        ({"price": "12.5"}, "BR-IN-04"),
        ({"avg_price": "-1"}, "BR-IN-04"),
        ({"kind": "펀드"}, "BR-IN-07"),
        ({"eval_amount": "1000"}, "BR-IN-11"),
        ({"cost_amount": "1000"}, "BR-IN-11"),
    ],
)
def test_row_rules(kw, rule):
    res = validate_snapshot_input([row(1, **kw)], "0")
    assert rule in rules(res)


def test_bond_needs_price_or_eval():
    """BR-IN-01: 채권은 현재가 · 평가금액 중 하나 이상."""
    res = validate_snapshot_input([row(1, kind="채권", price="")], "0")
    assert rules(res) == ["BR-IN-01"]
    ok = validate_snapshot_input([row(1, kind="채권", price="6730")], "0")
    assert ok.ok and ok.holdings[0].eval_amount == 7  # 10 × 6,730 ÷ 10,000 = 6.73 → 7 (원 단위 반올림)


def test_bond_eval_rounding():
    res = validate_snapshot_input([row(1, kind="채권", qty="20000000", price="6730")], "0")
    assert res.holdings[0].eval_amount == 13_460_000


def test_deposit_requires_eval():
    """BR-IN-01: 예금은 평가금액 필수."""
    res = validate_snapshot_input([row(1, code="100001", kind="예금", price="")], "0")
    assert rules(res) == ["BR-IN-01"]
    assert "예금은 평가금액이 필수" in res.violations[0].message


def test_eval_zero_rejected():
    """BR-IN-04: 평가금액은 1 이상."""
    res = validate_snapshot_input([row(1, kind="채권", eval_amount="0")], "0")
    assert "BR-IN-04" in rules(res)


def test_zero_quantity_excluded():
    """BR-IN-05: 수량 0 행은 오류가 아니라 제외."""
    res = validate_snapshot_input([row(1), row(2, code="B1", qty="0", price="")], "0")
    assert res.ok and res.excluded_rows == [2] and len(res.holdings) == 1


def test_duplicate_codes_flag_all_rows():
    """BR-IN-06."""
    res = validate_snapshot_input([row(2, code="069500"), row(5, code="069500")], "0")
    assert rules(res) == ["BR-IN-06"]
    assert res.violations[0].message.startswith("2행 · 5행: 종목코드 069500")


@pytest.mark.parametrize("cash", ["", "-1", "abc", None])
def test_cash_required_and_non_negative(cash):
    """BR-IN-08: 직접 입력은 예수금 필수, 0 이상 정수."""
    res = validate_snapshot_input([row(1)], cash)
    assert "BR-IN-08" in rules(res)


def test_cash_optional_for_csv_defaults_zero():
    res = validate_snapshot_input([row(1)], None, cash_required=False)
    assert res.ok and res.cash == 0


def test_empty_snapshot_rejected():
    """BR-IN-09."""
    res = validate_snapshot_input([RawHoldingRow(row_no=1)], "0")
    assert rules(res) == ["BR-IN-09"]
    assert validate_snapshot_input([], "100").ok


def test_all_or_nothing():
    """BR-IN-10: 위반이 하나라도 있으면 holdings 없음."""
    res = validate_snapshot_input([row(1), row(2, code="B1", price="")], "0")
    assert not res.ok and res.holdings == []


# ---------- BR-W ----------


def wl(code, pct, risk=Risk.RISK):
    return WeightLine(code=code, name=code, weight_pct=Decimal(pct), risk=risk)


def test_weights_ok():
    """US-13-AC2 예시: 40 + 20 + 35 + 현금 5 = 100, 위험 60."""
    lines = [wl("A", "40"), wl("C", "20"), wl("B", "35", Risk.SAFE)]
    assert validate_weights(lines, Decimal("5"), target_risk_pct=Decimal("60")) == []


def test_weights_sum_not_100():
    """BR-W-02 · US-13-AC3: 합계 99%."""
    lines = [wl("A", "40"), wl("C", "20"), wl("B", "35", Risk.SAFE)]
    v = validate_weights(lines, Decimal("4"))
    assert [x.rule for x in v] == ["BR-W-02"] and "99.00%" in v[0].message


def test_weights_risk_over_limit():
    """BR-W-03 · US-13-AC4: 위험 71% > 70%."""
    v = validate_weights([wl("A", "51"), wl("C", "20"), wl("B", "29", Risk.SAFE)], Decimal("0"))
    assert [x.rule for x in v] == ["BR-W-03"] and "71.00%" in v[0].message


def test_weights_risk_70_allowed_and_target():
    assert validate_weights([wl("A", "70"), wl("B", "30", Risk.SAFE)], Decimal("0")) == []
    v = validate_weights(
        [wl("A", "65"), wl("B", "35", Risk.SAFE)], Decimal("0"), target_risk_pct=Decimal("60")
    )
    assert v[0].rule == "BR-W-03"


@pytest.mark.parametrize("pct", ["-1", "100.01", "10.005"])
def test_weight_range_and_precision(pct):
    """BR-W-01."""
    assert "BR-W-01" in [x.rule for x in validate_weights([wl("A", pct)], Decimal("0"))]


def test_tradable():
    """BR-W-05 · US-12-AC6."""
    v = validate_tradable(["A", "999999", "L"], listed=["A", "L"], tradable=["A"])
    assert [x.target for x in v] == ["999999", "L"]
    assert "찾을 수 없음" in v[0].message and "매수할 수 없습니다" in v[1].message


@pytest.mark.parametrize(
    ("pct", "ok"), [("0", True), ("70", True), ("60.5", True), ("75", False), ("-1", False)]
)
def test_request_target_risk(pct, ok):
    """BR-W-04 · US-10-AC2."""
    assert (validate_request(Decimal(pct)) == []) is ok


def test_weights_severity_u3():
    """U3 BR-REC-05: 목표만 넘으면 CONDITION, 70% 를 넘으면 BLOCK (목표와 함께면 메시지 1개)."""
    from pension_manager.core.domain.models import Severity

    over_target = validate_weights(
        [wl("A", "65"), wl("B", "35", Risk.SAFE)], Decimal("0"), target_risk_pct=Decimal("60")
    )
    assert [x.severity for x in over_target] == [Severity.CONDITION]
    both = validate_weights(
        [wl("A", "75"), wl("B", "25", Risk.SAFE)], Decimal("0"), target_risk_pct=Decimal("60")
    )
    assert [(x.severity, x.message) for x in both] == [
        (Severity.BLOCK, "위험자산 75.00% 가 목표 60.00% · 한도 70% 초과")
    ]


def test_tradable_reason_message_u3():
    """U3 BR-REC-07: 매수 불가 사유 문구."""
    v = validate_tradable(
        ["L"], listed=["L"], tradable=[], reasons={"L": "레버리지 ETF L (L) 는 DC 매수 불가"}
    )
    assert v[0].message == "레버리지 ETF L (L) 는 DC 매수 불가"
