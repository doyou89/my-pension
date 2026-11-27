"""U4 도메인 모델 (domain-entities.md) — 계획은 저장하지 않는 계산 결과."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pension_manager.core.domain.models import (
    AssetClass,
    Classification,
    Kind,
    Risk,
    Snapshot,
    TargetPortfolio,
)


class Action(StrEnum):
    SELL = "SELL"
    BUY = "BUY"
    HOLD = "HOLD"  # 유지 (수량 0)
    LOCKED = "LOCKED"  # 매매 불가 · 유지 (정기예금)
    SKIP = "SKIP"  # 계산 못 함 (가격 없음 · 매수 불가)


class Unit(StrEnum):
    SHARE = "SHARE"  # 주
    FACE_WON = "FACE_WON"  # 액면 원


class PriceSource(StrEnum):
    SNAPSHOT = "SNAPSHOT"
    UNIT_VALUE = "UNIT_VALUE"
    CATALOG = "CATALOG"
    MANUAL = "MANUAL"


class WarningCode(StrEnum):
    STALE_SNAPSHOT = "STALE_SNAPSHOT"
    SNAPSHOT_BEFORE_TARGET = "SNAPSHOT_BEFORE_TARGET"
    CASH_SHORT = "CASH_SHORT"
    LIMIT_ADJUSTED = "LIMIT_ADJUSTED"
    NOT_TRADABLE = "NOT_TRADABLE"
    PRICE_NEEDED = "PRICE_NEEDED"


class UnavailableReason(StrEnum):
    NO_TARGET = "NO_TARGET"
    NO_SNAPSHOT = "NO_SNAPSHOT"
    NO_OPERATING_ASSETS = "NO_OPERATING_ASSETS"
    RISK_LIMIT = "RISK_LIMIT"


@dataclass(frozen=True)
class CatalogPrice:
    """종목 목록의 공개 정보 (U3 에서 받음): 종가 (ETF 1주당 · 국채 액면 10,000원당) · 기준일 · 매수 가능."""

    code: str
    name: str
    kind: Kind
    close_price: int | None
    price_date: date | None
    tradable: bool


@dataclass(frozen=True)
class PlanInput:
    snapshot: Snapshot | None
    target: TargetPortfolio | None
    saved: Mapping[str, Classification]
    asset_classes: tuple[AssetClass, ...]
    catalog: Mapping[str, CatalogPrice]
    today: date
    overrides: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanWarning:
    code: WarningCode
    message: str


@dataclass(frozen=True)
class PlanLine:
    code: str
    name: str
    kind: Kind
    action: Action
    risk: Risk
    unit: Unit
    price: Decimal | None
    price_source: PriceSource | None
    price_date: date | None
    current_qty: int
    current_value: int
    target_weight: Decimal  # %
    target_value: Decimal
    quantity: int  # 매도 · 매수 수량 (주 또는 액면 원)
    amount: int  # 예상 금액 (원)
    now_qty: int = 0  # 매수 중 지금 현금으로
    later_qty: int = 0  # 매수 중 매도 결제 후
    post_value: Decimal = Decimal(0)
    post_ratio: Decimal | None = None  # 운용 기준 (0 ~ 1)
    now_amount: int = 0
    later_amount: int = 0
    notes: tuple[str, ...] = ()
    needs_price: bool = False  # 새로 살 종목 (화면에서 가격을 고칠 수 있음)


@dataclass(frozen=True)
class RebalancePlan:
    lines: tuple[PlanLine, ...]
    snapshot_taken_at: datetime
    target_confirmed_at: datetime | None
    operating_base: int
    deposit_total: int
    cash_now: int
    sell_total: int
    buy_total: int
    cash_after: int
    cash_target_weight: Decimal  # %
    cash_post_ratio: Decimal | None
    risk_post_operating: Decimal | None  # 0 ~ 1
    risk_post_account: Decimal | None  # 0 ~ 1, 판정 기준
    warnings: tuple[PlanWarning, ...] = ()

    def step(self, n: int) -> list[PlanLine]:
        """실행 순서: 1 매도 · 2 지금 매수 · 3 결제 후 매수."""
        if n == 1:
            return [ln for ln in self.lines if ln.action is Action.SELL]
        if n == 2:
            return [ln for ln in self.lines if ln.action is Action.BUY and ln.now_qty > 0]
        return [ln for ln in self.lines if ln.action is Action.BUY and ln.later_qty > 0]

    @property
    def others(self) -> list[PlanLine]:
        return [ln for ln in self.lines if ln.action in (Action.HOLD, Action.LOCKED, Action.SKIP)]

    def has(self, code: WarningCode) -> bool:
        return any(w.code is code for w in self.warnings)


@dataclass(frozen=True)
class PlanUnavailable:
    reason: UnavailableReason
    message: str
    risk_post_account: Decimal | None = None
