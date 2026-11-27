"""종목 목록 (BR-CAT) · 위험 판정 (BR-RISK-U3) 테스트."""

from __future__ import annotations

import time
from datetime import timedelta

import pytest

from pension_manager.core.domain.models import Classification, Risk
from pension_manager.recommendation.domain.catalog import (
    CatalogSnapshot,
    ExclusionReason,
    InstrumentType,
    exclusion_message,
    exclusion_reason,
    is_gov_bond_name,
    make_instrument,
    search,
    standard_code,
)
from pension_manager.recommendation.domain.risk import guess_class_name, parse_llm_risk, program_class
from tests.fakes.data import T0, builtin_classes, class_id
from tests.fakes.instruments import catalog


@pytest.mark.parametrize(
    ("raw", "std"),
    [
        ("A069500", "069500"),
        (" a0033p0 ", "0033P0"),
        ("069500", "069500"),
        ("KR1035010A12", "KR1035010A12"),
        ("DEP001", "DEP001"),
        ("A12345", "A12345"),  # 7자리가 아니면 그대로
    ],
)
def test_br_cat_01_standard_code(raw, std):
    assert standard_code(raw) == std


@pytest.mark.parametrize(
    ("name", "ok"),
    [
        ("국고02750-2706(22-4)", True),
        ("국고01125-3109(21-2)물가", True),
        ("국민주택1종25-11", False),
        ("재정증권", False),
        ("서울도시철도", False),
    ],
)
def test_br_cat_03_gov_bond_only(name, ok):
    assert is_gov_bond_name(name) is ok
    inst = make_instrument(code="KR1", name=name, source_type="BOND", isin="KR1035000000")
    assert (inst is not None) is ok
    if inst:
        assert inst.type is InstrumentType.GOV_BOND and inst.code == "KR1035000000"


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("KODEX 레버리지", ExclusionReason.LEVERAGE),
        ("TIGER 미국나스닥100 2X", ExclusionReason.LEVERAGE),
        ("KODEX 인버스", ExclusionReason.INVERSE),
        ("KODEX 200선물인버스2X", ExclusionReason.INVERSE),
        ("TIGER 미국S&P500", None),
        ("KODEX 200", None),
    ],
)
def test_br_cat_04_leverage_inverse(name, reason):
    assert exclusion_reason(name) is reason
    inst = make_instrument(code="A111111", name=name, source_type="ETF")
    assert inst is not None and inst.tradable is (reason is None) and inst.exclusion_reason is reason


def test_br_cat_04_exclusion_message_us_12_ac2():
    """US-12-AC2: 레버리지 ETF 사유 문구."""
    inst = catalog().get("122630")
    assert exclusion_message(inst) == "레버리지 ETF KODEX 레버리지 (122630) 는 DC 매수 불가"


def test_br_cat_05_empty_and_stale():
    assert CatalogSnapshot().is_empty
    only_leverage = catalog([catalog().get("122630")])
    assert only_leverage.is_empty  # 매수 가능 목록이 비어 있음
    assert not catalog().is_empty and not catalog().is_stale
    stale = catalog(refreshed_days_ago=8)
    assert stale.is_stale and stale.age_days == 8
    assert not catalog(refreshed_days_ago=7).is_stale


def test_br_cat_07_price_and_counts():
    c = catalog()
    assert c.get("069500").close_price == 50_000 and c.price_date.isoformat() == "2026-11-26"
    assert c.etf_count == 6 and c.bond_count == 1  # 국민주택채권은 목록에 없음
    assert c.tradable_codes == {"069500", "360750", "148070", "132030", "KR1035010A12"}


def test_br_cat_08_search_order_and_tradable_only():
    """US-13-AC5: 매수 가능 종목만, 코드 완전 일치 → 이름 앞부분 → 그 밖."""
    c = catalog()
    assert [i.code for i in search(c, "069500")] == ["069500"]
    assert [i.code for i in search(c, "kodex")] == ["069500", "132030"]  # 레버리지 · 인버스 제외, 이름 순
    assert search(c, "레버리지") == []
    assert [i.code for i in search(c, "국고")] == ["KR1035010A12", "148070"]  # 이름 앞부분 일치가 먼저
    names = [i.name for i in search(c, "국고채")]
    assert names == ["KOSEF 국고채10년"]  # 이름 앞부분 일치 아님 → 포함
    assert search(c, "  ") == []


def test_br_cat_08_limit_20():
    items = [
        make_instrument(code=f"A{100000 + i:06d}", name=f"테스트 ETF {i:02d}", source_type="ETF")
        for i in range(30)
    ]
    assert len(search(catalog(items), "테스트")) == 20


def test_rnfr_perf_07_search_2000_under_300ms():
    items = [
        make_instrument(code=f"A{200000 + i:06d}", name=f"ETF 종목 {i}", source_type="ETF")
        for i in range(2000)
    ]
    c = catalog(items)
    start = time.perf_counter()
    search(c, "종목 19")
    assert time.perf_counter() - start < 0.3


@pytest.mark.parametrize(
    ("name", "index", "itype", "expected"),
    [
        ("국고02750-2706(22-4)", None, InstrumentType.GOV_BOND, "국채"),
        ("KOSEF 국고채10년", None, InstrumentType.ETF, "채권 ETF"),
        ("TIGER 미국채10년선물", None, InstrumentType.ETF, "채권 ETF"),
        ("KODEX CD금리액티브(합성)", None, InstrumentType.ETF, "채권 ETF"),
        ("KODEX 골드선물(H)", None, InstrumentType.ETF, "원자재 ETF"),
        ("TIGER 미국S&P500", None, InstrumentType.ETF, "해외주식 ETF"),
        ("ACE 인도Nifty50", None, InstrumentType.ETF, "해외주식 ETF"),
        ("KODEX 200", "코스피 200", InstrumentType.ETF, "국내주식 ETF"),
        ("RISE 글로벌자산배분", None, InstrumentType.ETF, "해외주식 ETF"),
        ("PLUS 머니마켓액티브", None, InstrumentType.ETF, "채권 ETF"),
    ],
)
def test_br_risk_u3_02_keywords(name, index, itype, expected):
    assert guess_class_name(itype, name, index) == expected


def test_br_risk_u3_01_saved_classification_first():
    classes = builtin_classes()
    saved = {"069500": Classification("069500", class_id("채권 ETF"), Risk.SAFE, T0)}
    pc = program_class("069500", InstrumentType.ETF, "KODEX 200", None, saved, classes)
    assert pc.asset_class.name == "채권 ETF" and pc.risk is Risk.SAFE and pc.from_saved
    pc2 = program_class("360750", InstrumentType.ETF, "TIGER 미국S&P500", None, saved, classes)
    assert pc2.asset_class.name == "해외주식 ETF" and pc2.risk is Risk.RISK and not pc2.from_saved


@pytest.mark.parametrize(
    ("text", "risk"),
    [("RISKY", Risk.RISK), ("safe", Risk.SAFE), ("위험", Risk.RISK), ("", None), ("?", None)],
)
def test_br_risk_u3_03_llm_risk(text, risk):
    assert parse_llm_risk(text) is risk


def test_catalog_age_uses_now():
    c = catalog(refreshed_days_ago=0)
    assert c.age_days == 0 and c.now - c.meta.listed_refreshed_at == timedelta(0)
