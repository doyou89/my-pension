"""현황 조회 · 종목 분류 (C8) — US-06, US-07, US-08. 흐름 F3 · F4 · F5."""

from __future__ import annotations

from dataclasses import dataclass

from pension_manager.core.domain import classification as cl
from pension_manager.core.domain.analyzer import analyze
from pension_manager.core.domain.models import (
    AssetClass,
    Classification,
    EffectiveClassification,
    HoldingsView,
    Kind,
    Risk,
    Snapshot,
    Violation,
)
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.repositories import (
    AssetClassRepository,
    ClassificationRepository,
    SnapshotRepository,
)


@dataclass(frozen=True)
class SnapshotSummary:
    id: int
    taken_at: object
    source: object
    total: int


@dataclass(frozen=True)
class ClassificationRow:
    code: str
    name: str
    kind: Kind
    effective: EffectiveClassification
    held_now: bool


class HoldingsQueryService:
    def __init__(
        self,
        snapshots: SnapshotRepository,
        classifications: ClassificationRepository,
        asset_classes: AssetClassRepository,
        clock: Clock,
    ) -> None:
        self.snapshots = snapshots
        self.classifications = classifications
        self.asset_classes = asset_classes
        self.clock = clock

    # ---------- 현황 (F3) ----------

    def current_view(self) -> HoldingsView | None:
        """US-06-AC4: 스냅샷이 없으면 None."""
        snap = self.snapshots.latest()
        if snap is None:
            return None
        return self.view_of(snap)

    def view_of(self, snap: Snapshot) -> HoldingsView:
        return analyze(snap, self.classifications.get_all(), self.asset_classes.list())

    def snapshot_history(self, limit: int = 20) -> list[SnapshotSummary]:
        """BR-HIST-03: 이전 스냅샷 목록 (시각 · 출처 · 총 적립금)."""
        return [SnapshotSummary(s.id, s.taken_at, s.source, s.total) for s in self.snapshots.history(limit)]

    # ---------- 분류 (F4) ----------

    def list_asset_classes(self) -> list[AssetClass]:
        return self.asset_classes.list()

    def list_classifications(self) -> list[ClassificationRow]:
        """BR-CL-09: 최근 스냅샷 보유 종목 + 저장된 분류가 있는 종목."""
        classes = self.asset_classes.list()
        saved = self.classifications.get_all()
        latest = self.snapshots.latest()
        rows: list[ClassificationRow] = []
        seen: set[str] = set()
        for h in latest.holdings if latest else ():
            rows.append(
                ClassificationRow(
                    h.code,
                    h.name,
                    h.kind,
                    cl.effective_classification(h.code, h.kind, saved, classes),
                    held_now=True,
                )
            )
            seen.add(h.code)
        for code in sorted(set(saved) - seen):
            past = self.snapshots.latest_holding(code)
            if past is None:
                continue
            rows.append(
                ClassificationRow(
                    code,
                    past.name,
                    past.kind,
                    cl.effective_classification(code, past.kind, saved, classes),
                    held_now=False,
                )
            )
        return rows

    def classification_row(self, code: str) -> ClassificationRow | None:
        return next((r for r in self.list_classifications() if r.code == code), None)

    def update_classification(self, code: str, asset_class_id: int, risk: Risk | None) -> list[Violation]:
        """US-07-AC2 · BR-CL-03 · 05 · 10: 자산군 지정, 위험 · 안전 미지정이면 자산군 기본값."""
        ac = self.asset_classes.get(asset_class_id)
        violations = cl.validate_assignable(ac)
        if violations:
            return violations
        if self.snapshots.latest_holding(code) is None:
            return [Violation("BR-CL-09", code, "보유한 적 없는 종목입니다")]
        self.classifications.upsert(
            Classification(
                code=code,
                asset_class_id=ac.id,
                risk=cl.risk_for_class_change(ac, risk),
                updated_at=self.clock.now(),
            )
        )
        return []

    def reset_classification(self, code: str) -> None:
        """BR-CL-08: 저장된 분류 삭제 → 기본값."""
        self.classifications.delete(code)

    # ---------- 자산군 (F5) ----------

    def add_asset_class(self, name: str, default_risk: Risk) -> AssetClass | list[Violation]:
        """BR-CL-06 · 10."""
        violations = cl.validate_asset_class_name(name, self.asset_classes.list())
        if violations:
            return violations
        return self.asset_classes.add(cl.normalize_class_name(name), default_risk)

    def delete_asset_class(self, asset_class_id: int) -> list[Violation]:
        """BR-CL-07."""
        ac = self.asset_classes.get(asset_class_id)
        violations = cl.validate_asset_class_delete(ac, self.classifications.count_using(asset_class_id))
        if violations:
            return violations
        self.asset_classes.delete(asset_class_id)
        return []
