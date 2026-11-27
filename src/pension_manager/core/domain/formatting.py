"""표시 형식 (BR-FMT-01 ~ 06) — 화면 공통."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from .models import KIND_LABELS, RISK_LABELS, Kind, Risk, Source

KST = ZoneInfo("Asia/Seoul")
MISSING = "-"  # BR-FMT-05

SOURCE_LABELS: dict[Source, str] = {
    Source.AUTO: "자동 수집",
    Source.MANUAL: "직접 입력",
    Source.CSV: "CSV 업로드",
}


def format_won(amount: int | None) -> str:
    """BR-FMT-01: 10,000,000원."""
    return MISSING if amount is None else f"{amount:,}원"


def format_number(value: int | None) -> str:
    return MISSING if value is None else f"{value:,}"


def _pct(ratio: Decimal) -> Decimal:
    return (ratio * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def format_pct(ratio: Decimal | None) -> str:
    """BR-FMT-02: 비율 × 100, 소수 둘째 자리 반올림 (0.5 올림)."""
    if ratio is None:
        return MISSING
    value = _pct(ratio)
    return f"{value + 0:.2f}%"  # + 0 으로 -0.00 방지


def format_pp(diff_ratio: Decimal | None) -> str:
    """BR-FMT-03: +20.00%p · -10.00%p."""
    if diff_ratio is None:
        return MISSING
    value = _pct(diff_ratio) + 0
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.2f}%p"


def format_dt(value: datetime | None) -> str:
    """BR-FMT-04: 한국 시간 YYYY-MM-DD HH:mm (저장은 UTC)."""
    if value is None:
        return MISSING
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(KST).strftime("%Y-%m-%d %H:%M")


def format_source(source: Source | str) -> str:
    """BR-FMT-06."""
    return SOURCE_LABELS[Source(source)]


def format_kind(kind: Kind | str) -> str:
    return KIND_LABELS[Kind(kind)]


def format_risk(risk: Risk | str) -> str:
    return RISK_LABELS[Risk(risk)]
