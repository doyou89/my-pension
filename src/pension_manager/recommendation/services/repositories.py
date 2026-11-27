"""U3 저장소 포트 (P4 의 U3 부분) — 서비스는 이 인터페이스만 안다.

구현: recommendation/adapters/repositories.py.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Protocol

from pension_manager.core.domain.models import Classification, TargetPortfolio
from pension_manager.recommendation.domain.catalog import CatalogMeta, Instrument, TradableSource
from pension_manager.recommendation.domain.draft import RecommendationRecord
from pension_manager.recommendation.domain.llm_models import LlmSelection


class InstrumentRepository(Protocol):
    def replace_all(self, instruments: Sequence[Instrument], meta: CatalogMeta) -> None:
        """목록 · 종가 · 기준일 · 갱신 시각을 트랜잭션 1개로 통째로 바꿈 (BR-CAT-02, RNP-06)."""
        ...

    def all(self) -> list[Instrument]: ...

    def meta(self) -> CatalogMeta | None: ...

    def set_tradable(self, codes: Iterable[str], at: datetime, source: TradableSource) -> None:
        """U2: 삼성증권 매수 가능 목록 반영 (매수 가능 = 상장 ∩ 목록)."""
        ...


class RecommendationRecordRepository(Protocol):
    def save(self, record: RecommendationRecord) -> RecommendationRecord:
        """저장 후 최근 20건만 남김."""
        ...

    def get(self, record_id: int) -> RecommendationRecord | None: ...

    def by_job(self, job_id: str) -> RecommendationRecord | None: ...

    def recent(self, limit: int = 20) -> list[RecommendationRecord]: ...


class TargetPortfolioRepository(Protocol):
    def confirm(
        self, portfolio: TargetPortfolio, classifications: Sequence[Classification]
    ) -> TargetPortfolio:
        """확정 저장 + U1 분류 저장을 트랜잭션 1개로 (BR-TP-04, BR-RISK-U3-04)."""
        ...

    def current(self) -> TargetPortfolio | None: ...

    def history(self, limit: int = 50) -> list[TargetPortfolio]: ...

    def get(self, portfolio_id: int) -> TargetPortfolio | None: ...


class RequestCounterRepository(Protocol):
    def increment(self, day: date, provider: str, keep_days: int = 30) -> int:
        """그 날짜 · 제공자의 요청 수를 1 올리고 새 값을 돌려줌. 30일 지난 줄은 지움 (RNP-16)."""
        ...

    def count(self, day: date, provider: str) -> int: ...


class LlmSelectionRepository(Protocol):
    """LLM 선택 (제공자 · 모델) 1건 — CR-1, RNP-23. API 키는 저장하지 않음."""

    def get(self) -> LlmSelection | None:
        """저장된 선택. 한 번도 저장하지 않았거나 두 값 중 하나라도 없으면 None."""
        ...

    def save(self, provider: str, model: str, at: datetime) -> LlmSelection:
        """두 값을 트랜잭션 1개로 저장 (덮어씀)."""
        ...
