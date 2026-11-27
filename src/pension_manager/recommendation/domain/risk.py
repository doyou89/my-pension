"""위험 · 안전 구분 (BR-RISK-U3-01 ~ 05) — 프로그램 판정.

순서: ① 저장된 분류 (U1 Classification) ② 키워드 규칙 (종목명 + 기초지수명).
키워드는 이 파일 한 곳에만 둠 (RNP-21).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from pension_manager.core.domain.models import AssetClass, Classification, Risk

from .catalog import InstrumentType

# BR-RISK-U3-02 ② ~ ④ (대문자로 비교)
BOND_KEYWORDS = ("채권", "국채", "국고채", "단기채", "금리", "머니마켓", "CD", "KOFR", "회사채", "크레딧")
COMMODITY_KEYWORDS = ("골드", "금현물", "금선물", "원유", "원자재", "구리", "농산물", "은선물")
FOREIGN_KEYWORDS = (
    "미국",
    "S&P",
    "나스닥",
    "NASDAQ",
    "글로벌",
    "선진국",
    "신흥국",
    "중국",
    "차이나",
    "일본",
    "인도",
    "베트남",
    "유럽",
    "다우",
)

GOV_BOND_CLASS = "국채"
BOND_ETF_CLASS = "채권 ETF"
COMMODITY_CLASS = "원자재 ETF"
FOREIGN_CLASS = "해외주식 ETF"
DOMESTIC_CLASS = "국내주식 ETF"


def guess_class_name(itype: InstrumentType, name: str, underlying_index: str | None = None) -> str:
    """BR-RISK-U3-02: 위에서부터 먼저 맞는 규칙의 자산군 이름."""
    if itype is InstrumentType.GOV_BOND:
        return GOV_BOND_CLASS
    text = f"{name} {underlying_index or ''}".upper()
    for keywords, class_name in (
        (BOND_KEYWORDS, BOND_ETF_CLASS),
        (COMMODITY_KEYWORDS, COMMODITY_CLASS),
        (FOREIGN_KEYWORDS, FOREIGN_CLASS),
    ):
        if any(k.upper() in text for k in keywords):
            return class_name
    return DOMESTIC_CLASS


@dataclass(frozen=True)
class ProgramClass:
    """프로그램 판정 결과 — 검증 (BR-W-03) 에 쓰는 값."""

    asset_class: AssetClass
    risk: Risk
    from_saved: bool


def program_class(
    code: str,
    itype: InstrumentType,
    name: str,
    underlying_index: str | None,
    saved: Mapping[str, Classification],
    asset_classes: Iterable[AssetClass],
) -> ProgramClass:
    """BR-RISK-U3-01: 저장된 분류가 있으면 그것, 없으면 키워드 규칙 → 자산군의 기본 위험 · 안전."""
    classes = list(asset_classes)
    stored = saved.get(code)
    if stored is not None:
        ac = next((c for c in classes if c.id == stored.asset_class_id), None)
        if ac is not None:
            return ProgramClass(ac, stored.risk, True)
    by_name = {c.name: c for c in classes}
    ac = by_name[guess_class_name(itype, name, underlying_index)]
    return ProgramClass(ac, ac.default_risk, False)


def parse_llm_risk(text: str | None) -> Risk | None:
    """LLM 이 낸 위험 · 안전 (참고용, BR-RISK-U3-03). RISKY · RISK · 위험 → 위험, SAFE · 안전 → 안전."""
    if not text:
        return None
    t = text.strip().upper()
    if t in ("RISKY", "RISK", "위험"):
        return Risk.RISK
    if t in ("SAFE", "안전"):
        return Risk.SAFE
    return None
