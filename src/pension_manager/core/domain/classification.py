"""종목 분류 규칙 (BR-CL-01 ~ 10).

근거: aidlc-docs/construction/core/functional-design/business-rules.md §3
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from .models import (
    AssetClass,
    Classification,
    EffectiveClassification,
    Kind,
    Risk,
    Violation,
)

CASH_CLASS_NAME = "현금"

# BR-CL-10: 기본 자산군 (이름, 기본 위험 · 안전, 표시 순서). DB 초기값 (core_v1.sql) 과 같아야 함
BUILTIN_ASSET_CLASSES: tuple[tuple[str, Risk, int], ...] = (
    ("국내주식 ETF", Risk.RISK, 1),
    ("해외주식 ETF", Risk.RISK, 2),
    ("채권 ETF", Risk.SAFE, 3),
    ("원자재 ETF", Risk.RISK, 4),
    ("국채", Risk.SAFE, 5),
    ("예금", Risk.SAFE, 6),
    ("기타", Risk.RISK, 7),
    (CASH_CLASS_NAME, Risk.SAFE, 8),
)

# BR-CL-02: 종류 → 기본 자산군 이름
DEFAULT_CLASS_BY_KIND: dict[Kind, str] = {
    Kind.ETF: "국내주식 ETF",
    Kind.STOCK: "기타",
    Kind.BOND: "국채",
    Kind.DEPOSIT: "예금",
}

MAX_CLASS_NAME = 20


def _by_name(asset_classes: Iterable[AssetClass]) -> dict[str, AssetClass]:
    return {ac.name: ac for ac in asset_classes}


def default_classification(
    code: str, kind: Kind, asset_classes: Iterable[AssetClass]
) -> EffectiveClassification:
    """BR-CL-01 · 02 · 04: 종류 → 기본 자산군 → 자산군의 기본 위험 · 안전."""
    ac = _by_name(asset_classes)[DEFAULT_CLASS_BY_KIND[kind]]
    return EffectiveClassification(code=code, asset_class=ac, risk=ac.default_risk, is_default=True)


def effective_classification(
    code: str,
    kind: Kind,
    saved: Mapping[str, Classification],
    asset_classes: Iterable[AssetClass],
) -> EffectiveClassification:
    """BR-CL-03 · 04: 저장된 분류가 있으면 그것, 없으면 기본값."""
    classes = list(asset_classes)
    stored = saved.get(code)
    if stored is not None:
        by_id = {ac.id: ac for ac in classes}
        ac = by_id.get(stored.asset_class_id)
        if ac is not None:
            return EffectiveClassification(code=code, asset_class=ac, risk=stored.risk, is_default=False)
    return default_classification(code, kind, classes)


def cash_class(asset_classes: Iterable[AssetClass]) -> AssetClass:
    """BR-CL-05: 예수금 전용 자산군."""
    return _by_name(asset_classes)[CASH_CLASS_NAME]


def risk_for_class_change(asset_class: AssetClass, risk: Risk | None) -> Risk:
    """BR-CL-10: 위험 · 안전을 따로 주지 않으면 자산군의 기본값."""
    return asset_class.default_risk if risk is None else risk


def validate_assignable(asset_class: AssetClass | None) -> list[Violation]:
    """BR-CL-05: 현금 자산군은 종목에 지정할 수 없음."""
    if asset_class is None:
        return [Violation("BR-CL-05", "asset_class", "존재하지 않는 자산군입니다")]
    if asset_class.name == CASH_CLASS_NAME:
        return [
            Violation("BR-CL-05", "asset_class", "현금 자산군은 예수금 전용이라 종목에 지정할 수 없습니다")
        ]
    return []


def normalize_class_name(name: str) -> str:
    return " ".join(name.split())


def validate_asset_class_name(name: str, existing: Iterable[AssetClass]) -> list[Violation]:
    """BR-CL-06: 이름 1 ~ 20자, 공백 정리 후 중복 불가."""
    cleaned = normalize_class_name(name)
    if not cleaned or len(cleaned) > MAX_CLASS_NAME:
        return [Violation("BR-CL-06", "name", f"자산군 이름은 1 ~ {MAX_CLASS_NAME}자입니다")]
    if any(normalize_class_name(ac.name).casefold() == cleaned.casefold() for ac in existing):
        return [Violation("BR-CL-06", "name", f"이미 있는 자산군 이름입니다: {cleaned}")]
    return []


def validate_asset_class_delete(asset_class: AssetClass | None, used_count: int) -> list[Violation]:
    """BR-CL-07: 기본 자산군 삭제 불가, 사용 중이면 삭제 불가."""
    if asset_class is None:
        return [Violation("BR-CL-07", "asset_class", "존재하지 않는 자산군입니다")]
    if asset_class.builtin:
        return [Violation("BR-CL-07", "asset_class", "기본 자산군은 삭제할 수 없습니다")]
    if used_count > 0:
        return [Violation("BR-CL-07", "asset_class", f"{used_count}개 종목이 사용 중입니다")]
    return []
