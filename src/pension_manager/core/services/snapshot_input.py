"""잔고 직접 입력 · CSV (C7) — US-04, US-05. 흐름 F1 · F2 (business-logic-model.md)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.domain.models import KIND_LABELS, Holding, Snapshot, Source, Violation
from pension_manager.core.domain.validation import RawHoldingRow, SnapshotInputResult, validate_snapshot_input
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.repositories import SnapshotRepository

from .csv_parser import parse_csv_bytes, template_bytes

log = get_logger("snapshot_input")


def _text(value: int | None) -> str:
    return "" if value is None else str(value)


def holding_to_raw(row_no: int, h: Holding) -> RawHoldingRow:
    return RawHoldingRow(
        row_no=row_no,
        code=h.code,
        name=h.name,
        kind=KIND_LABELS[h.kind],
        quantity=str(h.quantity),
        avg_price=_text(h.avg_price),
        price=_text(h.price),
        eval_amount=_text(h.eval_amount_override),
        cost_amount=_text(h.cost_override),
    )


@dataclass
class ManualForm:
    rows: list[RawHoldingRow]
    cash: str


@dataclass
class CsvPreview:
    preview_id: str
    rows: list[RawHoldingRow]
    cash_text: str | None
    validation: SnapshotInputResult
    violations: list[Violation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations


class SnapshotInputService:
    def __init__(self, snapshots: SnapshotRepository, clock: Clock) -> None:
        self.snapshots = snapshots
        self.clock = clock
        self._preview: CsvPreview | None = None  # 최근 1개만 (NP-09)

    def prefill(self) -> ManualForm:
        """BR-HIST-04 · US-04-AC1: 최근 스냅샷으로 미리 채움, 없으면 빈 행 1개."""
        latest = self.snapshots.latest()
        if latest is None:
            return ManualForm(rows=[RawHoldingRow(row_no=1)], cash="")
        rows = [holding_to_raw(i, h) for i, h in enumerate(latest.holdings, start=1)] or [
            RawHoldingRow(row_no=1)
        ]
        return ManualForm(rows=rows, cash=str(latest.cash))

    def _save(
        self, holdings: Sequence[Holding], cash: int, source: Source, taken_at: datetime | None = None
    ) -> Snapshot:
        snap = self.snapshots.save(
            Snapshot(
                taken_at=taken_at or self.clock.now(), source=source, holdings=tuple(holdings), cash=cash
            )
        )
        log.info("스냅샷 저장: id=%s 출처=%s 종목 %d개", snap.id, source.value, len(holdings))
        return snap

    def save_manual(self, rows: list[RawHoldingRow], cash_text: str) -> Snapshot | SnapshotInputResult:
        """US-04 · F1: 검증 → 위반 없으면 MANUAL 스냅샷 저장 (BR-IN-10)."""
        result = validate_snapshot_input(rows, cash_text, cash_required=True)
        if not result.ok or result.cash is None:
            return result
        return self._save(result.holdings, result.cash, Source.MANUAL)

    def save_collected(
        self, holdings: Sequence[Holding], cash: int, taken_at: datetime
    ) -> Snapshot | SnapshotInputResult:
        """U2 자동 수집 (BR-SAVE-02 · 03): 같은 입력 검증 (BR-IN) → 위반 없으면 AUTO 스냅샷 1건.

        위반이 있으면 저장하지 않고 검증 결과를 돌려줌. 화면에서 읽은 값 (reported_*) 은 그대로 보관.
        """
        rows = [holding_to_raw(i, h) for i, h in enumerate(holdings, start=1)]
        result = validate_snapshot_input(rows, str(cash), cash_required=True)
        if not result.ok or result.cash is None or len(result.holdings) != len(holdings):
            return result
        return self._save(holdings, cash, Source.AUTO, taken_at)

    def parse_csv(self, data: bytes) -> CsvPreview:
        """US-05 · F2: 파일 읽기 → 검증 → 미리보기 보관."""
        parsed = parse_csv_bytes(data)
        validation = validate_snapshot_input(parsed.rows, parsed.cash_text, cash_required=False)
        preview = CsvPreview(
            preview_id=uuid.uuid4().hex,
            rows=parsed.rows,
            cash_text=parsed.cash_text,
            validation=validation,
            violations=[*parsed.violations, *validation.violations],
        )
        self._preview = preview
        return preview

    def save_csv(self, preview_id: str) -> Snapshot | CsvPreview | None:
        """미리보기 확인 → 다시 검증 → CSV 스냅샷 저장. 미리보기가 없거나 다르면 None."""
        preview = self._preview
        if preview is None or preview.preview_id != preview_id:
            return None
        if not preview.ok:
            return preview
        again = validate_snapshot_input(preview.rows, preview.cash_text, cash_required=False)
        if not again.ok or again.cash is None:
            return preview
        self._preview = None
        return self._save(again.holdings, again.cash, Source.CSV)

    def csv_template(self) -> bytes:
        return template_bytes()
