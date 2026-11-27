"""사용량 합산 · Claude 예상 비용 (RNP-17, BR-MSG-05) — 모델별 가격표는 이 파일 한 곳에만 (RNFR-MNT-07)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

PRICE_TABLE_DATE = date(2026, 11, 27)
MILLION = Decimal(1_000_000)
# 100만 토큰당 (입력, 출력) 달러 — Anthropic 가격표 기준 (PRICE_TABLE_DATE)
CLAUDE_PRICES: dict[str, tuple[Decimal, Decimal]] = {
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    "claude-sonnet-5-5": (Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}
WEB_SEARCH_USD = Decimal("10") / Decimal(1000)  # 웹 검색 1회 단가

# 요청 버튼 아래 1회 예상 범위의 가정 (종목 표 약 5만 토큰, 재요청이 있으면 두 배, 웹 검색 5회)
RANGE_LOW = (50_000, 3_000, 5)
RANGE_HIGH = (100_000, 6_000, 5)


@dataclass(frozen=True)
class Usage:
    """추천 1회의 사용량 합계 (시도 · 재시도 합산)."""

    input_tokens: int = 0
    output_tokens: int = 0
    requests: int = 0
    web_searches: int = 0
    cost_usd: Decimal | None = None  # Claude 만, 가격표에 없는 모델이면 None

    def add(self, input_tokens: int, output_tokens: int, web_searches: int = 0) -> Usage:
        return Usage(
            self.input_tokens + input_tokens,
            self.output_tokens + output_tokens,
            self.requests,
            self.web_searches + web_searches,
            self.cost_usd,
        )

    def with_requests(self, requests: int) -> Usage:
        return Usage(self.input_tokens, self.output_tokens, requests, self.web_searches, self.cost_usd)

    def with_cost(self, cost: Decimal | None) -> Usage:
        return Usage(self.input_tokens, self.output_tokens, self.requests, self.web_searches, cost)


def estimate_cost(model: str, input_tokens: int, output_tokens: int, web_searches: int = 0) -> Decimal | None:
    """Claude 예상 비용 (달러). 캐시 할인은 계산하지 않아 실제보다 조금 클 수 있음. 가격표에 없으면 None."""
    prices = CLAUDE_PRICES.get(model)
    if prices is None:
        return None
    unit_in, unit_out = prices
    return (
        unit_in * input_tokens / MILLION + unit_out * output_tokens / MILLION + WEB_SEARCH_USD * web_searches
    )


def per_request_range(model: str) -> tuple[Decimal, Decimal] | None:
    """요청 버튼 아래 표시할 1회 예상 범위 (달러)."""
    low = estimate_cost(model, *RANGE_LOW)
    high = estimate_cost(model, *RANGE_HIGH)
    return None if low is None or high is None else (low, high)


def format_usd(value: Decimal | None) -> str:
    if value is None:
        return "비용 계산 불가 (가격표에 없는 모델)"
    if value < Decimal("0.01"):
        return f"${value:.4f}"
    return f"${value:.2f}"
