"""가짜 P2 (LlmRecommenderPort) · 가짜 타이머 · U3 메모리 저장소 — 서비스 테스트용 (RNP-20)."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

from pension_manager.core.domain.models import Classification, SourceLink, TargetPortfolio
from pension_manager.core.ports.external import (
    LlmFormatError,
    LlmPrompt,
    LlmUnavailableError,
    LlmUsage,
    RawLine,
    RawRecommendation,
)
from pension_manager.recommendation.domain.catalog import CatalogMeta, Instrument, TradableSource
from pension_manager.recommendation.domain.draft import RecommendationRecord

BOND = "KR1035010A12"


def good_raw(sources: Sequence[SourceLink] = (), usage: LlmUsage | None = None) -> RawRecommendation:
    """예시 3 의 2차 안 (규칙 통과, 목표 60): 069500 40 · 360750 20 · 국채 35 · 현금 5."""
    return RawRecommendation(
        lines=(
            RawLine("069500", "KODEX 200", "40", "RISKY", "국내 대표 지수"),
            RawLine("360750", "TIGER 미국S&P500", "20", "RISKY", "해외 분산"),
            RawLine(BOND, "국고채", "35", "SAFE", "안정 수익"),
        ),
        cash_weight="5",
        strategy_summary="국내 · 해외 주식과 국채로 분산",
        sources=tuple(sources),
        usage=usage or LlmUsage(40_000, 1_000),
    )


def leverage_raw() -> RawRecommendation:
    """예시 3 의 1차 안: 레버리지 포함 → BR-W-05."""
    return RawRecommendation(
        lines=(
            RawLine("069500", "KODEX 200", "40", "RISKY", "국내 대표 지수"),
            RawLine("122630", "KODEX 레버리지", "20", "RISKY", "수익 강화"),
            RawLine(BOND, "국고채", "35", "SAFE", "안정 수익"),
        ),
        cash_weight="5",
        strategy_summary="공격적 분산",
        usage=LlmUsage(40_000, 900),
    )


class FakeTimer:
    """monotonic 시계 + sleep 은 기다리지 않고 시간만 넘김."""

    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


class FakeSession:
    def __init__(self, llm: FakeLlm, prompt: LlmPrompt) -> None:
        self.llm = llm
        self.prompt = prompt
        self.feedbacks: list[str | None] = []

    async def attempt(self, feedback, timeout_s, progress):
        self.feedbacks.append(feedback)
        self.llm.timeouts.append(timeout_s)
        if self.llm.supports_web_search and feedback is None:
            progress("웹 검색 중")
        if self.llm.timer is not None:
            self.llm.timer.t += self.llm.call_seconds
        if not self.llm.script:
            raise AssertionError("가짜 LLM 응답이 더 없습니다")
        item = self.llm.script.pop(0)
        if item == "BLOCK":  # 취소 테스트: 끝나지 않는 요청
            await asyncio.Event().wait()
        if isinstance(item, BaseException):
            raise item
        return item


class FakeLlm:
    """script = 요청마다 돌려줄 응답 · 예외 순서."""

    def __init__(
        self,
        script: Iterable[object] = (),
        *,
        provider: str = "gemini",
        model: str = "gemini-4-hydrogen",
        web: bool = False,
        timer: FakeTimer | None = None,
        call_seconds: float = 10.0,
        check_error: LlmUnavailableError | None = None,
    ) -> None:
        self.script = list(script)
        self.provider = provider
        self.model = model
        self.supports_web_search = web
        self.timer = timer
        self.call_seconds = call_seconds
        self.check_error = check_error
        self.sessions: list[FakeSession] = []
        self.timeouts: list[float] = []
        self.checks = 0

    def open_session(self, prompt: LlmPrompt) -> FakeSession:
        session = FakeSession(self, prompt)
        self.sessions.append(session)
        return session

    async def check(self, timeout_s: float) -> None:
        self.checks += 1
        if self.check_error:
            raise self.check_error


def quota() -> LlmUnavailableError:
    return LlmUnavailableError("QUOTA", "429")


def server_error() -> LlmUnavailableError:
    return LlmUnavailableError("API", "503", transient=True)


def auth_error() -> LlmUnavailableError:
    return LlmUnavailableError("AUTH", "401")


def format_error() -> LlmFormatError:
    return LlmFormatError("JSON 이 아닙니다", LlmUsage(40_000, 50))


# ---------- U3 메모리 저장소 ----------


class MemoryInstrumentRepository:
    def __init__(self, items: Iterable[Instrument] = (), meta: CatalogMeta | None = None) -> None:
        self.items = {i.code: i for i in items}
        self._meta = meta
        self.replaced = 0

    def replace_all(self, instruments, meta):
        self.items = {i.code: i for i in instruments}
        self._meta = meta
        self.replaced += 1

    def all(self):
        return list(self.items.values())

    def meta(self):
        return self._meta

    def set_tradable(self, codes, at, source: TradableSource):
        codes = set(codes)
        self.items = {c: replace(i, tradable=c in codes and i.tradable) for c, i in self.items.items()}
        self._meta = replace(self._meta or CatalogMeta(), tradable_refreshed_at=at, tradable_source=source)


class MemoryRecordRepository:
    def __init__(self) -> None:
        self.items: list[RecommendationRecord] = []

    def save(self, record):
        saved = replace(record, id=len(self.items) + 1 if record.id is None else record.id)
        self.items.append(saved)
        self.items = self.items[-20:]
        return saved

    def get(self, record_id):
        return next((r for r in self.items if r.id == record_id), None)

    def by_job(self, job_id):
        return next((r for r in self.items if r.job_id == job_id), None)

    def recent(self, limit=20):
        return list(reversed(self.items))[:limit]


class MemoryTargetRepository:
    def __init__(self, classifications=None) -> None:
        self.items: list[TargetPortfolio] = []
        self.classifications = classifications  # MemoryClassificationRepository

    def confirm(self, portfolio, classifications: Sequence[Classification]):
        saved = replace(portfolio, id=len(self.items) + 1)
        self.items.append(saved)
        if self.classifications is not None:
            for c in classifications:
                self.classifications.upsert(c)
        return saved

    def current(self):
        return max(self.items, key=lambda p: (p.confirmed_at, p.id), default=None)

    def history(self, limit=50):
        return sorted(self.items, key=lambda p: (p.confirmed_at, p.id), reverse=True)[:limit]

    def get(self, portfolio_id):
        return next((p for p in self.items if p.id == portfolio_id), None)


class MemoryCounterRepository:
    def __init__(self) -> None:
        self.items: dict[tuple[date, str], int] = {}

    def increment(self, day, provider, keep_days=30):
        self.items[(day, provider)] = self.items.get((day, provider), 0) + 1
        return self.items[(day, provider)]

    def count(self, day, provider):
        return self.items.get((day, provider), 0)


def target(lines, cash="5", at: datetime | None = None) -> TargetPortfolio:
    return TargetPortfolio(lines=tuple(lines), cash_weight_pct=Decimal(cash), confirmed_at=at)
