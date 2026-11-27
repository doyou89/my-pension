"""목표 포트폴리오 서비스 (C10) — F5 편집 · 다시 계산, F6 확정, F7 조회. BR-TP-01 ~ 08, BR-RISK-U3-04 · 05."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pension_manager.core.domain.models import (
    AssetClass,
    Classification,
    Risk,
    TargetOrigin,
    TargetPortfolio,
)
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.repositories import (
    AssetClassRepository,
    ClassificationRepository,
    SnapshotRepository,
)
from pension_manager.recommendation.domain.comparison import OperatingComparison, operating_compare
from pension_manager.recommendation.domain.draft import (
    DraftCheck,
    EditLine,
    PortfolioDraft,
    check_portfolio_draft,
    classification_changes,
)
from pension_manager.recommendation.domain.risk import program_class

from .catalog import CatalogService
from .repositories import RecommendationRecordRepository, TargetPortfolioRepository


@dataclass(frozen=True)
class DraftForm:
    """편집 화면 폼 값 (같은 이름 칸이 줄마다 반복)."""

    codes: Sequence[str]
    weights: Sequence[str]
    asset_class_ids: Sequence[str]
    risks: Sequence[str]
    cash: str
    origin: str = TargetOrigin.MANUAL.value
    record_id: str = ""


class TargetPortfolioService:
    def __init__(
        self,
        repo: TargetPortfolioRepository,
        records: RecommendationRecordRepository,
        catalog: CatalogService,
        snapshots: SnapshotRepository,
        classifications: ClassificationRepository,
        asset_classes: AssetClassRepository,
        clock: Clock,
    ) -> None:
        self.repo = repo
        self.records = records
        self.catalog = catalog
        self.snapshots = snapshots
        self.classifications = classifications
        self.asset_classes = asset_classes
        self.clock = clock

    def classes(self) -> list[AssetClass]:
        return self.asset_classes.list()

    # ---------- 초안 만들기 (F5) ----------

    def draft_from_recommendation(self, record_id: int) -> PortfolioDraft | None:
        """BR-TP-01: 기록의 표시 시도를 그대로 가져옴. 표시할 시도가 없으면 None (FAILED · CANCELLED)."""
        record = self.records.get(record_id)
        attempt = record.display_attempt if record else None
        if record is None or attempt is None or attempt.draft is None:
            return None
        d = attempt.draft
        return PortfolioDraft(
            origin=TargetOrigin.RECOMMEND,
            lines=tuple(
                EditLine(
                    ln.code, ln.name, ln.kind, f"{ln.weight_pct:.2f}", ln.asset_class_id, ln.risk, ln.reason
                )
                for ln in d.lines
            ),
            cash_text=f"{d.cash_weight_pct:.2f}",
            record_id=record.id,
            strategy_summary=d.strategy_summary,
            sources=d.sources,
            price_date=record.price_date,
            target_risk_pct=record.request.target_risk_pct,
        )

    def draft_manual(self) -> PortfolioDraft:
        """BR-TP-06: 빈 초안 (종목 0줄, 현금 빈칸). 키 · LLM 상태와 상관없이 사용 가능."""
        return PortfolioDraft(origin=TargetOrigin.MANUAL)

    def new_line(self, code: str) -> EditLine | None:
        """종목 추가 (BR-TP-02): 매수 가능 종목만, 구분은 프로그램 판정 (BR-RISK-U3-01)."""
        inst = self.catalog.get(code)
        if inst is None or not inst.tradable:
            return None
        pc = program_class(
            inst.code,
            inst.type,
            inst.name,
            inst.underlying_index,
            self.classifications.get_all(),
            self.classes(),
        )
        return EditLine(inst.code, inst.name, inst.kind, "0", pc.asset_class.id, pc.risk)

    def parse_form(self, form: DraftForm) -> PortfolioDraft:
        """폼 → 초안. 종목명 · 종류는 목록에서, 이유 · 요약 · 출처는 기록에서 (브라우저 값을 믿지 않음)."""
        snapshot = self.catalog.snapshot()
        record = None
        if form.origin == TargetOrigin.RECOMMEND.value and form.record_id.isdigit():
            record = self.records.get(int(form.record_id))
        rec_draft = record.display_attempt.draft if record and record.display_attempt else None
        reasons: Mapping[str, str] = {ln.code: ln.reason for ln in rec_draft.lines} if rec_draft else {}
        lines: list[EditLine] = []
        for i, code in enumerate(form.codes):
            inst = snapshot.get(code)
            rec_line = next((ln for ln in rec_draft.lines if ln.code == code), None) if rec_draft else None
            name = inst.name if inst else (rec_line.name if rec_line else code)
            kind = inst.kind if inst else (rec_line.kind if rec_line else None)
            if kind is None:
                continue  # 목록에도 기록에도 없는 코드는 무시 (화면에서 추가할 수 없음)
            ac_text = form.asset_class_ids[i] if i < len(form.asset_class_ids) else ""
            risk_text = form.risks[i] if i < len(form.risks) else ""
            lines.append(
                EditLine(
                    code=code,
                    name=name,
                    kind=kind,
                    weight_text=form.weights[i] if i < len(form.weights) else "",
                    asset_class_id=int(ac_text) if ac_text.isdigit() else 0,
                    risk=Risk(risk_text) if risk_text in Risk.__members__ else Risk.RISK,
                    reason=reasons.get(code, ""),
                )
            )
        return PortfolioDraft(
            origin=TargetOrigin.RECOMMEND if record else TargetOrigin.MANUAL,
            lines=tuple(lines),
            cash_text=form.cash,
            record_id=record.id if record else None,
            strategy_summary=rec_draft.strategy_summary if rec_draft else "",
            sources=rec_draft.sources if rec_draft else (),
            price_date=record.price_date if record else None,
            target_risk_pct=record.request.target_risk_pct if record else None,
        )

    # ---------- 다시 계산 (F5) ----------

    def recheck(self, draft: PortfolioDraft) -> tuple[DraftCheck, OperatingComparison | None]:
        """BR-TP-03 + 비교 (BR-CMP). 초안은 서버에 저장하지 않음."""
        check = check_portfolio_draft(draft, self.catalog.snapshot(), self.classes())
        comparison = None
        if check.cash_weight_pct is not None:
            comparison = operating_compare(
                self.snapshots.latest(),
                [(ln.code, ln.name, ln.weight_pct) for ln in check.lines],
                check.cash_weight_pct,
            )
        return check, comparison

    # ---------- 확정 (F6) ----------

    def confirm(self, draft: PortfolioDraft) -> tuple[TargetPortfolio | None, DraftCheck]:
        """BR-TP-04: 서버에서 다시 검사 → 위반이 없을 때만 저장 + 다른 분류만 U1 Classification 저장."""
        check = check_portfolio_draft(draft, self.catalog.snapshot(), self.classes())
        if not check.can_confirm or check.cash_weight_pct is None:
            return None, check
        now = self.clock.now()
        portfolio = TargetPortfolio(
            lines=check.lines,
            cash_weight_pct=check.cash_weight_pct,
            confirmed_at=now,
            origin=draft.origin,
            recommendation_id=draft.record_id,
            strategy_summary=draft.strategy_summary,
            sources=draft.sources,
            price_date=draft.price_date,
            target_risk_pct=draft.target_risk_pct,
        )
        changes = classification_changes(check.lines, self.classifications.get_all(), self.classes())
        classifications = [Classification(code, ac_id, risk, now) for code, ac_id, risk in changes]
        return self.repo.confirm(portfolio, classifications), check

    # ---------- 조회 (F7) ----------

    def current(self) -> TargetPortfolio | None:
        return self.repo.current()

    def history(self) -> list[TargetPortfolio]:
        return self.repo.history()

    def get(self, portfolio_id: int) -> TargetPortfolio | None:
        return self.repo.get(portfolio_id)

    def comparison(self, portfolio: TargetPortfolio) -> OperatingComparison | None:
        return operating_compare(
            self.snapshots.latest(),
            [(ln.code, ln.name, ln.weight_pct) for ln in portfolio.lines],
            portfolio.cash_weight_pct,
        )
