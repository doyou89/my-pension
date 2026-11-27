"""종목 분류 규칙 — BR-CL-01 ~ 10 (US-07-AC1 · AC2)."""

from datetime import UTC, datetime

import pytest

from pension_manager.core.domain import classification as cl
from pension_manager.core.domain.models import AssetClass, Classification, Kind, Risk
from tests.fakes.data import builtin_classes, class_id


@pytest.mark.parametrize(
    ("kind", "class_name", "risk"),
    [
        (Kind.ETF, "국내주식 ETF", Risk.RISK),
        (Kind.STOCK, "기타", Risk.RISK),
        (Kind.BOND, "국채", Risk.SAFE),
        (Kind.DEPOSIT, "예금", Risk.SAFE),
    ],
)
def test_us07_ac1_defaults_by_kind(kind, class_name, risk):
    """US-07-AC1 · BR-CL-01 · 02: ETF = 위험, 국채 = 안전, 예금 = 안전 (자산군 기본값 경유)."""
    eff = cl.effective_classification("C1", kind, {}, builtin_classes())
    assert eff.asset_class.name == class_name
    assert eff.risk is risk
    assert eff.is_default


def test_builtin_classes_default_risk():
    """BR-CL-10: 기본 자산군 8개와 기본 위험 · 안전."""
    risks = {name: risk for name, risk, _ in cl.BUILTIN_ASSET_CLASSES}
    assert len(risks) == 8
    assert risks["채권 ETF"] is Risk.SAFE and risks["원자재 ETF"] is Risk.RISK and risks["현금"] is Risk.SAFE


def test_us07_ac2_saved_classification_applies():
    """US-07-AC2 · BR-CL-03: 저장된 분류 (채권 ETF · 안전) 가 기본값보다 우선."""
    saved = {"ETFC": Classification("ETFC", class_id("채권 ETF"), Risk.SAFE, datetime.now(UTC))}
    eff = cl.effective_classification("ETFC", Kind.ETF, saved, builtin_classes())
    assert eff.asset_class.name == "채권 ETF" and eff.risk is Risk.SAFE and not eff.is_default


def test_saved_with_unknown_class_falls_back_to_default():
    saved = {"X": Classification("X", 999, Risk.SAFE, datetime.now(UTC))}
    assert cl.effective_classification("X", Kind.ETF, saved, builtin_classes()).is_default


def test_risk_follows_class_default_unless_given():
    """BR-CL-10: 자산군을 바꾸면 위험 · 안전은 그 자산군 기본값, 따로 주면 그 값."""
    bond_etf = next(ac for ac in builtin_classes() if ac.name == "채권 ETF")
    assert cl.risk_for_class_change(bond_etf, None) is Risk.SAFE
    assert cl.risk_for_class_change(bond_etf, Risk.RISK) is Risk.RISK


def test_cash_class_not_assignable():
    """BR-CL-05."""
    cash = cl.cash_class(builtin_classes())
    assert cl.validate_assignable(cash)[0].rule == "BR-CL-05"
    assert cl.validate_assignable(None)
    assert cl.validate_assignable(builtin_classes()[0]) == []


@pytest.mark.parametrize("name", ["", "   ", "가" * 21, "국채", " 국내주식  ETF "])
def test_asset_class_name_rejected(name):
    """BR-CL-06: 1 ~ 20자, 중복 (공백 정리 후) 불가."""
    assert cl.validate_asset_class_name(name, builtin_classes())[0].rule == "BR-CL-06"


def test_asset_class_name_ok():
    assert cl.validate_asset_class_name("리츠", builtin_classes()) == []


def test_asset_class_delete_rules():
    """BR-CL-07: 기본 자산군 · 사용 중 삭제 불가."""
    user = AssetClass(id=9, name="리츠", builtin=False, default_risk=Risk.RISK, sort_order=9)
    assert cl.validate_asset_class_delete(builtin_classes()[0], 0)
    assert "2개 종목" in cl.validate_asset_class_delete(user, 2)[0].message
    assert cl.validate_asset_class_delete(None, 0)
    assert cl.validate_asset_class_delete(user, 0) == []
