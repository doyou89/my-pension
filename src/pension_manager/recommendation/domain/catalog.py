"""종목 목록 규칙 (BR-CAT-01 ~ 08) — 순수 함수 (NFR-9).

근거: aidlc-docs/construction/recommendation/functional-design/business-rules.md §3
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from pension_manager.core.domain.models import Kind


class InstrumentType(StrEnum):
    ETF = "ETF"
    GOV_BOND = "GOV_BOND"  # 국채 (BR-CAT-03)

    @property
    def kind(self) -> Kind:
        """U1 종류 (가격 기준 수량 · 기본 자산군)."""
        return Kind.ETF if self is InstrumentType.ETF else Kind.BOND

    @property
    def label(self) -> str:
        return "ETF" if self is InstrumentType.ETF else "국채"


class ExclusionReason(StrEnum):
    LEVERAGE = "LEVERAGE"
    INVERSE = "INVERSE"


EXCLUSION_LABELS = {ExclusionReason.LEVERAGE: "레버리지 ETF", ExclusionReason.INVERSE: "인버스 ETF"}


class TradableSource(StrEnum):
    RULE = "RULE"  # 규칙 추정 (U3)
    BROKER = "BROKER"  # 삼성증권 화면 (U2 이후)


# BR-CAT-04: 레버리지 · 인버스 판별 키워드 (한 곳에 모아 둠, RNP-21). 대문자로 비교
LEVERAGE_KEYWORDS = ("레버리지", "2X", "3X")
INVERSE_KEYWORDS = ("인버스", "-1X", "-2X", "-3X")
GOV_BOND_PREFIX = "국고"  # BR-CAT-03
STALE_DAYS = 7  # BR-CAT-05
SEARCH_LIMIT = 20  # BR-CAT-08
_ETF_A_CODE = re.compile(r"^A[0-9A-Z]{6}$")


def standard_code(code: str) -> str:
    """BR-CAT-01: 대문자 · 공백 제거, 7자리이고 A 로 시작하면 A 를 뗌. ISIN · 그 밖은 그대로."""
    cleaned = code.strip().upper()
    if _ETF_A_CODE.fullmatch(cleaned):
        return cleaned[1:]
    return cleaned


def is_gov_bond_name(name: str) -> bool:
    """BR-CAT-03: 종목명이 '국고' 로 시작하는 국고채권 (물가연동국고채 포함)."""
    return name.strip().startswith(GOV_BOND_PREFIX)


def exclusion_reason(name: str, underlying_index: str | None = None) -> ExclusionReason | None:
    """BR-CAT-04: 종목명 · 기초지수명에 인버스 · 레버리지 키워드가 있으면 매수 불가 (인버스 우선)."""
    text = f"{name} {underlying_index or ''}".upper()
    if any(k in text for k in INVERSE_KEYWORDS):
        return ExclusionReason.INVERSE
    if any(k in text for k in LEVERAGE_KEYWORDS):
        return ExclusionReason.LEVERAGE
    return None


@dataclass(frozen=True)
class Instrument:
    """종목 목록의 한 줄 (domain-entities 2절). 시세 부가 정보는 LLM 전달 · 화면 표시용 공개 정보."""

    code: str
    name: str
    type: InstrumentType
    isin: str | None = None
    underlying_index: str | None = None
    tradable: bool = True
    exclusion_reason: ExclusionReason | None = None
    close_price: int | None = None
    price_date: date | None = None
    change_rate: Decimal | None = None
    net_assets: int | None = None
    yield_rate: Decimal | None = None
    maturity: str | None = None

    @property
    def kind(self) -> Kind:
        return self.type.kind


def make_instrument(
    *,
    code: str,
    name: str,
    source_type: str,
    isin: str | None = None,
    underlying_index: str | None = None,
    close_price: int | None = None,
    price_date: date | None = None,
    change_rate: Decimal | None = None,
    net_assets: int | None = None,
    yield_rate: Decimal | None = None,
    maturity: str | None = None,
) -> Instrument | None:
    """출처의 1줄 → Instrument (BR-CAT-01 · 03 · 04 · 07). 목록에 넣지 않는 종목이면 None.

    source_type: "ETF" · "BOND". 채권은 이름이 '국고' 로 시작할 때만 국채로 넣음.
    """
    name = name.strip()
    if source_type == "ETF":
        itype = InstrumentType.ETF
        std = standard_code(code)
    elif source_type == "BOND" and is_gov_bond_name(name):
        itype = InstrumentType.GOV_BOND
        std = standard_code(isin or code)  # 국채 = 12자리 ISIN
    else:
        return None
    if not std or not name:
        return None
    reason = exclusion_reason(name, underlying_index) if itype is InstrumentType.ETF else None
    return Instrument(
        code=std,
        name=name,
        type=itype,
        isin=isin,
        underlying_index=underlying_index or None,
        tradable=reason is None,
        exclusion_reason=reason,
        close_price=close_price,
        price_date=price_date,
        change_rate=change_rate,
        net_assets=net_assets,
        yield_rate=yield_rate,
        maturity=maturity,
    )


def exclusion_message(inst: Instrument) -> str:
    """BR-REC-07: "레버리지 ETF KODEX 레버리지 (122630) 는 DC 매수 불가"."""
    label = EXCLUSION_LABELS.get(inst.exclusion_reason) if inst.exclusion_reason else "매수 불가 종목"
    return f"{label} {inst.name} ({inst.code}) 는 DC 매수 불가"


@dataclass(frozen=True)
class CatalogMeta:
    listed_refreshed_at: datetime | None = None
    tradable_refreshed_at: datetime | None = None
    tradable_source: TradableSource = TradableSource.RULE
    price_date: date | None = None


@dataclass(frozen=True)
class CatalogSnapshot:
    """검증 · 검색용 묶음 (파생). instruments: 표준 코드 → Instrument."""

    instruments: Mapping[str, Instrument] = field(default_factory=dict)
    meta: CatalogMeta = field(default_factory=CatalogMeta)
    now: datetime | None = None

    @property
    def tradable(self) -> list[Instrument]:
        return [i for i in self.instruments.values() if i.tradable]

    @property
    def listed_codes(self) -> set[str]:
        return set(self.instruments)

    @property
    def tradable_codes(self) -> set[str]:
        return {i.code for i in self.tradable}

    @property
    def is_empty(self) -> bool:
        """BR-CAT-05: 상장 목록이나 매수 가능 목록이 비어 있음 → 추천 · 확정 · 종목 추가 막음."""
        return not self.instruments or not self.tradable

    @property
    def age_days(self) -> int | None:
        if self.meta.listed_refreshed_at is None or self.now is None:
            return None
        return (self.now - self.meta.listed_refreshed_at) // timedelta(days=1)

    @property
    def is_stale(self) -> bool:
        """BR-CAT-05: 마지막 갱신이 7일보다 오래됨 → 경고만."""
        days = self.age_days
        return days is not None and days > STALE_DAYS

    @property
    def price_date(self) -> date | None:
        return self.meta.price_date

    @property
    def etf_count(self) -> int:
        return sum(1 for i in self.instruments.values() if i.type is InstrumentType.ETF)

    @property
    def bond_count(self) -> int:
        return sum(1 for i in self.instruments.values() if i.type is InstrumentType.GOV_BOND)

    def get(self, code: str) -> Instrument | None:
        return self.instruments.get(standard_code(code))

    def exclusion_messages(self) -> dict[str, str]:
        return {i.code: exclusion_message(i) for i in self.instruments.values() if not i.tradable}


def latest_price_date(instruments: Iterable[Instrument]) -> date | None:
    dates = [i.price_date for i in instruments if i.price_date is not None]
    return max(dates) if dates else None


def _squash(text: str) -> str:
    return "".join(text.split()).casefold()


def search(catalog: CatalogSnapshot, query: str, limit: int = SEARCH_LIMIT) -> list[Instrument]:
    """BR-CAT-08: 매수 가능 종목만. 코드 앞부분 일치 또는 종목명 포함 (대소문자 · 공백 무시).

    정렬: 코드 완전 일치 → 종목명 앞부분 일치 → 그 밖 (종목명 순). 최대 20개.
    """
    q = query.strip()
    if not q:
        return []
    q_code = standard_code(q)
    q_name = _squash(q)
    hits: list[tuple[int, str, Instrument]] = []
    for inst in catalog.tradable:
        name = _squash(inst.name)
        if inst.code == q_code:
            rank = 0
        elif inst.code.startswith(q_code) or q_name in name:
            rank = 1 if name.startswith(q_name) else 2
        else:
            continue
        hits.append((rank, inst.name, inst))
    hits.sort(key=lambda h: (h[0], h[1]))
    return [h[2] for h in hits[:limit]]
