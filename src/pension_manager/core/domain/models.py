"""도메인 모델 (C1) — U1 core.

근거: aidlc-docs/construction/core/functional-design/domain-entities.md
- 금액 (Money) = 원 단위 int, 비율 = Decimal (0 ~ 1). 반올림은 표시 때만 (BR-CALC-09)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

Money = int

BOND_PRICE_UNIT = 10_000  # 채권 가격은 액면 10,000원당 (R2-1 · R4)
RISK_LIMIT_RATIO = Decimal("0.70")  # DC 위험자산 한도 (BR-RISK-03)


class Kind(StrEnum):
    """종목 종류 (R6 A) — 현금성자산은 종목이 아니라 예수금 (R5)."""

    ETF = "ETF"
    STOCK = "STOCK"
    BOND = "BOND"
    DEPOSIT = "DEPOSIT"


KIND_LABELS: dict[Kind, str] = {Kind.ETF: "ETF", Kind.STOCK: "주식", Kind.BOND: "채권", Kind.DEPOSIT: "예금"}
LABEL_TO_KIND: dict[str, Kind] = {v: k for k, v in KIND_LABELS.items()} | {k.value: k for k in Kind}

# 평가금액 · 매입금액 직접 입력을 허용하는 종류 (BR-IN-11)
OVERRIDE_KINDS = frozenset({Kind.BOND, Kind.DEPOSIT})


class Risk(StrEnum):
    RISK = "RISK"
    SAFE = "SAFE"


RISK_LABELS: dict[Risk, str] = {Risk.RISK: "위험", Risk.SAFE: "안전"}


class Source(StrEnum):
    AUTO = "AUTO"
    MANUAL = "MANUAL"
    CSV = "CSV"


def round_won(value: Decimal) -> Money:
    """원 단위 반올림 (0.5 올림)."""
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Holding:
    """보유 종목 (스냅샷의 일부). 파생 값은 BR-CALC-01 ~ 04."""

    code: str
    name: str
    kind: Kind
    quantity: int
    price: Money | None = None
    avg_price: Money | None = None
    eval_amount_override: Money | None = None
    cost_override: Money | None = None
    reported_eval_amount: Money | None = None
    reported_pnl: Money | None = None
    reported_return: Decimal | None = None

    @property
    def price_unit(self) -> int:
        return BOND_PRICE_UNIT if self.kind is Kind.BOND else 1

    @property
    def eval_amount(self) -> Money:
        """BR-CALC-01: 직접 입력값, 없으면 수량 × 현재가 ÷ 가격 기준 수량."""
        if self.eval_amount_override is not None:
            return self.eval_amount_override
        if self.price is None:
            raise ValueError(f"{self.code}: 평가금액을 계산할 수 없음 (현재가 · 평가금액 없음)")
        return round_won(Decimal(self.quantity) * Decimal(self.price) / Decimal(self.price_unit))

    @property
    def cost(self) -> Money | None:
        """BR-CALC-02: 직접 입력값, 없으면 수량 × 평균매입가 ÷ 가격 기준 수량."""
        if self.cost_override is not None:
            return self.cost_override
        if self.avg_price is None:
            return None
        return round_won(Decimal(self.quantity) * Decimal(self.avg_price) / Decimal(self.price_unit))

    @property
    def pnl(self) -> Money | None:
        """BR-CALC-03: 평가손익."""
        cost = self.cost
        return None if cost is None else self.eval_amount - cost

    @property
    def return_ratio(self) -> Decimal | None:
        """BR-CALC-03: 수익률 (매입금액 없음 · 0 이면 없음)."""
        cost = self.cost
        if not cost:
            return None
        return Decimal(self.eval_amount - cost) / Decimal(cost)

    @property
    def unit_value(self) -> Decimal:
        """BR-CALC-04: 1단위 원화 가치 (U4 수량 계산용)."""
        return Decimal(self.eval_amount) / Decimal(self.quantity)


@dataclass(frozen=True)
class Snapshot:
    taken_at: datetime
    source: Source
    holdings: tuple[Holding, ...]
    cash: Money
    id: int | None = None

    @property
    def total(self) -> Money:
        """BR-CALC-05: 총 적립금 = Σ 평가금액 + 예수금."""
        return sum(h.eval_amount for h in self.holdings) + self.cash


@dataclass(frozen=True)
class AssetClass:
    id: int
    name: str
    builtin: bool
    default_risk: Risk
    sort_order: int


@dataclass(frozen=True)
class Classification:
    """사용자가 저장한 종목 분류 (종목코드 기준, BR-CL-03)."""

    code: str
    asset_class_id: int
    risk: Risk
    updated_at: datetime


@dataclass(frozen=True)
class EffectiveClassification:
    """실제 적용되는 분류 — 저장값 또는 기본값 (BR-CL-01 · 02 · 04)."""

    code: str
    asset_class: AssetClass
    risk: Risk
    is_default: bool


class Severity(StrEnum):
    """위반 등급 (U3 domain-entities 4절). U1 의 위반은 모두 BLOCK."""

    BLOCK = "BLOCK"  # 확정 차단 · 추천 재요청 사유
    CONDITION = "CONDITION"  # 추천 조건 미충족 (추천 단계에서만 재요청 사유, 확정은 막지 않음)


@dataclass(frozen=True)
class Violation:
    rule: str
    target: str
    message: str
    severity: Severity = Severity.BLOCK


class JobKind(StrEnum):
    COLLECT = "COLLECT"
    RECOMMEND = "RECOMMEND"
    CATALOG = "CATALOG"


# 브라우저를 쓰는 작업 = 잔고 수집만 (BR-JOB-02 고침, U2 BR-CFAIL-04). 종목 목록 갱신은 API 호출
BROWSER_JOB_KINDS = frozenset({JobKind.COLLECT})


class JobStatus(StrEnum):
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

    @property
    def finished(self) -> bool:
        return self is not JobStatus.RUNNING


@dataclass(frozen=True)
class Job:
    id: str
    kind: JobKind
    status: JobStatus
    stage_message: str
    started_at: datetime
    timeout_s: int
    finished_at: datetime | None = None
    result: dict | None = None
    error_code: str | None = None
    error_message: str | None = None


# ---------- 화면 · 계산용 뷰 (저장하지 않음) ----------


@dataclass(frozen=True)
class HoldingRow:
    holding: Holding
    eval_amount: Money
    cost: Money | None
    pnl: Money | None
    return_ratio: Decimal | None
    weight_ratio: Decimal | None
    classification: EffectiveClassification


@dataclass(frozen=True)
class AssetClassRow:
    asset_class: AssetClass
    eval_amount: Money
    weight_ratio: Decimal | None


@dataclass(frozen=True)
class RiskSummary:
    risk_amount: Money
    risk_ratio: Decimal | None
    limit_ratio: Decimal
    exceeded: bool
    excess_ratio: Decimal | None


@dataclass(frozen=True)
class HoldingsView:
    snapshot: Snapshot
    rows: tuple[HoldingRow, ...]
    cash: Money
    cash_ratio: Decimal | None
    total: Money
    asset_class_rows: tuple[AssetClassRow, ...]
    risk: RiskSummary


@dataclass(frozen=True)
class WeightDiff:
    code: str
    current_ratio: Decimal
    target_ratio: Decimal

    @property
    def diff_ratio(self) -> Decimal:
        return self.target_ratio - self.current_ratio


# ---------- U3 · U4 가 쓰는 공통 타입 (상세는 해당 unit Functional Design) ----------


@dataclass(frozen=True)
class DcRules:
    """DC 규칙 (고정값, U3 domain-entities 3절)."""

    risk_limit_pct: Decimal = Decimal("70.00")
    allowed_types: tuple[str, ...] = ("국내 상장 ETF", "국채")
    excluded_types: tuple[str, ...] = ("레버리지 ETF", "인버스 ETF")
    risk_floor_gap_pct: Decimal = Decimal("5.00")  # 추천 위험자산 하한 = 목표 − 5%p (BR-REC-06)
    sum_tolerance_pct: Decimal = Decimal("0.10")  # 현금으로 맞추는 합계 오차 한도 (BR-REC-04)
    max_retries: int = 2  # 시도 최대 3회 (BR-REC-01)

    @property
    def max_attempts(self) -> int:
        return self.max_retries + 1


class Profile(StrEnum):
    """투자 성향 5단계 (BR-REQ-02)."""

    STABLE = "STABLE"
    STABLE_PLUS = "STABLE_PLUS"
    NEUTRAL = "NEUTRAL"
    ACTIVE = "ACTIVE"
    AGGRESSIVE = "AGGRESSIVE"


PROFILE_LABELS: dict[Profile, str] = {
    Profile.STABLE: "안정형",
    Profile.STABLE_PLUS: "안정추구형",
    Profile.NEUTRAL: "위험중립형",
    Profile.ACTIVE: "적극투자형",
    Profile.AGGRESSIVE: "공격투자형",
}


@dataclass(frozen=True)
class SourceLink:
    """웹 검색 출처 (Claude 일 때만, BR-REC-09)."""

    title: str
    url: str


@dataclass(frozen=True)
class WeightLine:
    """목표 비중 1줄. weight_pct = 백분율 (예: Decimal("40.00")). kind: ETF · BOND (국채)."""

    code: str
    name: str
    weight_pct: Decimal
    risk: Risk
    kind: Kind | None = None
    asset_class: str = ""
    reason: str = ""


@dataclass(frozen=True)
class RecommendationRequest:
    """추천 조건 (BR-REQ-01 ~ 04)."""

    target_risk_pct: Decimal
    profile: Profile = Profile.NEUTRAL
    preferences: str = ""
    exclusions: str = ""
    free_text: str = ""
    min_count: int = 3
    max_count: int = 8


class TargetOrigin(StrEnum):
    RECOMMEND = "RECOMMEND"
    MANUAL = "MANUAL"


@dataclass(frozen=True)
class TargetPortfolio:
    """확정 포트폴리오 (BR-TP-04 · 05). 고치거나 지우지 않음, 가장 늦게 확정한 것이 현재 기준."""

    lines: tuple[WeightLine, ...]
    cash_weight_pct: Decimal
    confirmed_at: datetime | None = None
    origin: TargetOrigin = TargetOrigin.MANUAL
    id: int | None = None
    recommendation_id: int | None = None
    strategy_summary: str = ""
    sources: tuple[SourceLink, ...] = field(default_factory=tuple)
    price_date: date | None = None
    target_risk_pct: Decimal | None = None
