"""U2 도메인 — 표 해석 · 종류 판정 · 변환 · 합계 확인 (BR-READ · BR-SAVE-01). 값은 모두 지어낸 견본."""

from __future__ import annotations

import re
import time
from dataclasses import replace
from decimal import Decimal

import pytest

from pension_manager.collection.domain.convert import classify, to_snapshot
from pension_manager.collection.domain.models import CollectFailure, ProductType, RawProduct
from pension_manager.collection.domain.parser import (
    header_key,
    parse_amount,
    parse_balance,
    parse_cash_balance,
    parse_rate,
    parse_summary_value,
)
from pension_manager.core.domain.models import Kind
from pension_manager.core.ports.external import RawTable
from tests.collection.helpers import (
    COLS,
    DC_LABEL,
    FIXTURES,
    NORMAL_TOTAL,
    VARIANTS,
    build_page,
    load,
    many_products,
    tables_from_html,
)


def _balance(name: str = "normal.html"):
    return parse_balance(load(name), COLS, DC_LABEL)


# ---------- 정상 견본 (US-01-AC3 · AC4, BR-READ-01 ~ 06) ----------


def test_normal_page_parses_seven_products():
    balance = _balance()
    assert [p.code for p in balance.products] == [
        "100001",
        "100002",
        "KR1035010A12",
        "A111110",
        "A222220",
        "A0033P0",
        "A00001",
    ]
    etf = balance.products[3]
    assert (etf.name, etf.quantity, etf.cost, etf.eval_amount) == (
        "견본 미국주식ETF",
        1_000,
        20_000_000,
        21_000_000,
    )
    assert etf.return_rate == Decimal("0.05") and etf.pnl == 1_000_000
    assert balance.products[2].pnl == -500_000 and balance.products[2].return_rate == Decimal("-0.0556")
    assert balance.products[0].name == "가나은행 퇴직플랜정기예금(1년_DC)"  # 이름 안의 괄호는 이름
    assert balance.total_eval == NORMAL_TOTAL == 54_690_000
    assert balance.cash_equivalent_total == 300_000 and balance.cash_balance == 0
    assert balance.account_label == DC_LABEL


def test_convert_follows_u1_rules():
    """BR-READ-05 · 06: ETF 는 단가 계산 (0.5 올림), 채권 · 예금은 화면 금액 그대로, 현금성은 예수금."""
    snap = to_snapshot(_balance(), COLS)
    by_code = {h.code: h for h in snap.holdings}
    assert len(snap.holdings) == 6 and "A00001" not in by_code
    assert snap.cash == 300_000
    etf = by_code["A111110"]
    assert (etf.kind, etf.price, etf.avg_price, etf.eval_amount) == (Kind.ETF, 21_000, 20_000, 21_000_000)
    gold = by_code["A222220"]  # 7,000,100 ÷ 300 = 23,333.67 → 23,334
    assert gold.avg_price == 23_334 and gold.price == 21_000
    assert gold.reported_eval_amount == 6_300_000 and gold.reported_pnl == -700_100
    bond = by_code["KR1035010A12"]
    assert (bond.kind, bond.eval_amount, bond.cost, bond.price) == (Kind.BOND, 8_500_000, 9_000_000, None)
    deposit = by_code["100002"]
    assert (deposit.kind, deposit.eval_amount, deposit.cost) == (Kind.DEPOSIT, 8_240_000, 8_000_000)
    assert snap.counts == {"DEPOSIT": 2, "BOND": 1, "ETF": 3, "CASH_EQUIVALENT": 1}
    assert sum(h.eval_amount for h in snap.holdings) + snap.cash == NORMAL_TOTAL


def test_column_order_does_not_matter():
    """US-03-AC2 · BR-READ-01: 열 순서가 바뀌어도 머리 글자로 찾음."""
    assert _balance("column_reordered.html").products == _balance().products


def test_holdings_zero_is_ok():
    """BR-READ-07: 현금성만 있는 계좌."""
    snap = to_snapshot(_balance("holdings_zero.html"), COLS)
    assert snap.holdings == () and snap.cash == 300_000


def test_empty_product_table():
    tables = tables_from_html(build_page(products=()))
    balance = parse_balance(tables, COLS, DC_LABEL)
    assert balance.products == () and balance.total_eval == 0


# ---------- 실패 경로 (US-02-AC1, 변형 견본) ----------


def test_renamed_column_names_the_field_and_found_headers():
    with pytest.raises(CollectFailure) as exc:
        _balance("column_renamed.html")
    failure = exc.value
    assert failure.code == "READ_FAILED" and failure.field == "매입원금"
    assert failure.message == "매입원금 항목을 읽지 못했습니다"
    assert "매입금액(원)" in failure.found_headers and "상품명" in failure.found_headers


def test_missing_second_row():
    with pytest.raises(CollectFailure) as exc:
        _balance("second_row_missing.html")
    assert (exc.value.code, exc.value.field) == ("READ_FAILED", "평가손익")


def test_unknown_product():
    with pytest.raises(CollectFailure) as exc:
        to_snapshot(_balance("unknown_product.html"), COLS)
    assert exc.value.code == "UNKNOWN_PRODUCT"
    assert exc.value.message == "알 수 없는 상품 종류: 견본 글로벌펀드 (K55101B1234)"


@pytest.mark.parametrize("kwargs", [{"total": 54_000_000}, {"cash_equivalent": 1}])
def test_total_mismatch(kwargs):
    """BR-SAVE-01 ① ②."""
    balance = parse_balance(tables_from_html(build_page(**kwargs)), COLS, DC_LABEL)
    with pytest.raises(CollectFailure) as exc:
        to_snapshot(balance, COLS)
    assert exc.value.code == "TOTAL_MISMATCH"
    assert exc.value.message == "총 평가금액이 상품 합계와 맞지 않습니다"


def test_bad_number_and_bad_name():
    tables = load("normal.html")
    rows = list(tables.products.rows)
    rows[0] = (*rows[0][:2], "많음", *rows[0][3:])
    with pytest.raises(CollectFailure) as exc:
        parse_balance(replace(tables, products=replace(tables.products, rows=tuple(rows))), COLS, DC_LABEL)
    assert exc.value.field == "수량"
    rows = list(tables.products.rows)
    rows[0] = (rows[0][0], "코드 없는 상품", *rows[0][2:])
    with pytest.raises(CollectFailure) as exc:
        parse_balance(replace(tables, products=replace(tables.products, rows=tuple(rows))), COLS, DC_LABEL)
    assert exc.value.field == "상품명"


def test_missing_tables():
    tables = load("normal.html")
    for change, field in (
        ({"products": RawTable()}, "상품명"),
        ({"summary": RawTable()}, "현금성자산"),
        ({"cash": RawTable()}, "현금잔고"),
    ):
        with pytest.raises(CollectFailure) as exc:
            parse_balance(replace(tables, **change), COLS, DC_LABEL)
        assert (exc.value.code, exc.value.field) == ("READ_FAILED", field)


def test_zero_quantity_is_not_silently_dropped():
    balance = _balance()
    broken = replace(balance, products=(replace(balance.products[3], quantity=0), *balance.products[4:]))
    with pytest.raises(CollectFailure) as exc:
        to_snapshot(broken, COLS)
    assert exc.value.field == "수량"


# ---------- 작은 규칙 ----------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("22,500,000", 22_500_000),
        ("123,450원", 123_450),
        (" -1,500,000 ", -1_500_000),
        ("0원", 0),
        ("2,000.00", 2_000),
        ("", None),
        ("1.5", None),
        ("조회할 내용이 없습니다.", None),
    ],
)
def test_parse_amount(text, expected):
    """BR-READ-03."""
    assert parse_amount(text) == expected


def test_parse_rate_and_header_key():
    assert parse_rate("-6.67%") == Decimal("-0.0667")
    assert parse_rate("") is None and parse_rate("높음%") is None and parse_rate("5") is None
    assert header_key("매입원금(원)") == header_key("매입 원금") == "매입원금"
    assert header_key("상품명(상품코드)") == "상품명"


@pytest.mark.parametrize(
    ("code", "name", "expected"),
    [
        ("A111110", "x", ProductType.ETF),
        ("A0033P0", "x", ProductType.ETF),
        ("KR1035010A12", "x", ProductType.BOND),
        ("100001", "x", ProductType.DEPOSIT),
        ("A00001", "x", ProductType.CASH_EQUIVALENT),
        ("999999", "현금성자산(어디)", ProductType.CASH_EQUIVALENT),
    ],
)
def test_classify(code, name, expected):
    """domain-entities 3절."""
    assert classify(RawProduct(name, code, 1, 1, 1, None, 0), COLS) is expected


@pytest.mark.parametrize("code", ["K55101B1234", "A12345", "KR12345", "12345", "005930X"])
def test_classify_unknown(code):
    with pytest.raises(CollectFailure):
        classify(RawProduct("x", code, 1, 1, 1, None, 0), COLS)


def test_cash_table_rows():
    """BR-READ-02: 원화 줄의 현금잔고. 줄은 있는데 원화가 없으면 조용히 0 으로 두지 않음."""
    head = (("통화", "현금잔고", "증거금"),)
    assert parse_cash_balance(RawTable(head, (("원화", "12,345", "0"), ("USD", "9", "0"))), COLS) == 12_345
    assert parse_cash_balance(RawTable(head, (("조회할 내용이 없습니다.",),)), COLS) == 0
    assert parse_cash_balance(RawTable(head, ()), COLS) == 0
    with pytest.raises(CollectFailure) as exc:
        parse_cash_balance(RawTable(head, (("USD", "9", "0"),)), COLS)
    assert exc.value.field == "현금잔고"
    with pytest.raises(CollectFailure):
        parse_cash_balance(RawTable((("현금잔고",),), ()), COLS)


def test_summary_value_not_number():
    with pytest.raises(CollectFailure) as exc:
        parse_summary_value(RawTable(rows=(("총 평가금액", "확인 중"),)), "총 평가금액")
    assert exc.value.found_headers == ("총 평가금액",)


# ---------- 성능 · 견본 검사 ----------


def test_fifty_products_under_one_second():
    """KNFR-PERF-01: 견본 50개 파싱 · 변환 · 검증 1초 이내."""
    html = build_page(products=many_products(50))
    start = time.perf_counter()
    snap = to_snapshot(parse_balance(tables_from_html(html), COLS, DC_LABEL), COLS)
    assert time.perf_counter() - start < 1.0
    assert len(snap.holdings) == 49


def test_fixtures_are_current_and_have_no_personal_data():
    """KNFR-REL-04: 견본은 만든 그대로이고, 계좌번호 모양 · 탐색 도구 가림 단어가 없음."""
    account = re.compile(r"\d{8,}-\d{2}")
    mask_file = FIXTURES.parents[2] / ".lab" / "screen-explorer" / "mask.txt"
    terms = []
    if mask_file.exists():
        terms = [
            t.strip()
            for t in mask_file.read_text("utf-8").splitlines()
            if t.strip() and not t.startswith("#")
        ]
    assert sorted(p.name for p in FIXTURES.glob("*.html")) == sorted(VARIANTS)
    for name, options in VARIANTS.items():
        text = (FIXTURES / name).read_text("utf-8")
        assert text == build_page(**options)
        assert not account.search(text)
        assert not [t for t in terms if t in text]
