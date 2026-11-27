"""매매 계획 서비스 (C12 · PLC-02) — 입력을 모아 계산기에 넘김. 저장 없음 (FD Q9 A).

U3 데이터는 서비스 2개로만 받음 (NFR Design Q1 A, PNP-14): 확정 포트폴리오 (`current()`) ·
종목 목록 (`snapshot()`). 가격 고침 입력은 여기서 검사 (PNP-09), 로그는 요약 1줄 (PNP-10).
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.domain.formatting import KST
from pension_manager.core.domain.models import TargetPortfolio
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.repositories import (
    AssetClassRepository,
    ClassificationRepository,
    SnapshotRepository,
)
from pension_manager.rebalance.domain.constants import PRICE_MAX, PRICE_MIN
from pension_manager.rebalance.domain.models import (
    Action,
    CatalogPrice,
    PlanInput,
    PlanUnavailable,
    RebalancePlan,
)
from pension_manager.rebalance.domain.planner import plan
from pension_manager.recommendation.domain.catalog import CatalogSnapshot, standard_code

log = get_logger("rebalance")

PRICE_ERROR = f"가격은 {PRICE_MIN} ~ {PRICE_MAX:,} 사이 정수로 입력하세요"


class TargetSource(Protocol):
    def current(self) -> TargetPortfolio | None: ...


class CatalogSource(Protocol):
    def snapshot(self) -> CatalogSnapshot: ...


@dataclass(frozen=True)
class PlanView:
    result: RebalancePlan | PlanUnavailable
    price_errors: Mapping[str, str] = field(default_factory=dict)
    price_inputs: Mapping[str, str] = field(default_factory=dict)  # 화면에 다시 보일 입력 원문


def parse_price(text: str) -> int | None:
    """BR-PRC-04: 앞뒤 공백 · 쉼표 제거 후 1 ~ 100,000,000 정수."""
    t = text.replace(",", "").strip()
    if not t.isdigit():
        return None
    value = int(t)
    return value if PRICE_MIN <= value <= PRICE_MAX else None


class PlanService:
    def __init__(
        self,
        snapshots: SnapshotRepository,
        classifications: ClassificationRepository,
        asset_classes: AssetClassRepository,
        targets: TargetSource,
        catalog: CatalogSource,
        clock: Clock,
    ) -> None:
        self.snapshots = snapshots
        self.classifications = classifications
        self.asset_classes = asset_classes
        self.targets = targets
        self.catalog = catalog
        self.clock = clock

    def compute(self, price_inputs: Mapping[str, str] | None = None) -> PlanView:
        """F1 · F3. price_inputs = {표준 코드: 입력 원문} (새로 살 종목만 쓰고 나머지는 무시)."""
        start = time.perf_counter()
        snapshot = self.snapshots.latest()
        target = self.targets.current()
        held = {standard_code(h.code) for h in snapshot.holdings} if snapshot else set()
        new_codes = {standard_code(ln.code) for ln in target.lines} - held if target else set()
        overrides: dict[str, int] = {}
        errors: dict[str, str] = {}
        kept: dict[str, str] = {}
        for code, text in (price_inputs or {}).items():
            code = standard_code(code)
            if code not in new_codes or not text.strip():
                continue
            kept[code] = text
            value = parse_price(text)
            if value is None:
                errors[code] = PRICE_ERROR
            else:
                overrides[code] = value
        cat = self.catalog.snapshot()
        catalog = {
            code: CatalogPrice(code, inst.name, inst.kind, inst.close_price, inst.price_date, inst.tradable)
            for code, inst in cat.instruments.items()
        }
        result = plan(
            PlanInput(
                snapshot=snapshot,
                target=target,
                saved=self.classifications.get_all(),
                asset_classes=tuple(self.asset_classes.list()),
                catalog=catalog,
                today=self.clock.now().astimezone(KST).date(),
                overrides=overrides,
            )
        )
        self._log(result, time.perf_counter() - start)
        return PlanView(result, errors, kept)

    @staticmethod
    def _log(result: RebalancePlan | PlanUnavailable, seconds: float) -> None:
        """PNP-10: 요약 1줄 — 금액 · 수량 · 종목코드 없음."""
        if isinstance(result, PlanUnavailable):
            log.info("계획 계산: 계획 없음 %s %.3f초", result.reason.value, seconds)
            return
        count = {a: sum(1 for ln in result.lines if ln.action is a) for a in Action}
        log.info(
            "계획 계산: 종목 %d 매도 %d 매수 %d 유지 %d 경고 [%s] %.3f초",
            len(result.lines),
            count[Action.SELL],
            count[Action.BUY],
            count[Action.HOLD] + count[Action.LOCKED] + count[Action.SKIP],
            ",".join(w.code.value for w in result.warnings),
            seconds,
        )
