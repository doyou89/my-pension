"""추천 조건 · 응답 정규화 · 검증 · 결과 판정 · 편집 초안 검사 (BR-REQ · BR-PRIV-04 · BR-REC · BR-TP).

순수 함수 — LLM · DB · 웹 없이 테스트 (NFR-9). 근거: functional-design/business-rules.md §1 · §2 · §5 · §7
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum

from pension_manager.core.domain.classification import effective_classification, validate_assignable
from pension_manager.core.domain.models import (
    AssetClass,
    Classification,
    DcRules,
    Kind,
    Profile,
    RecommendationRequest,
    Risk,
    Severity,
    SourceLink,
    TargetOrigin,
    Violation,
    WeightLine,
)
from pension_manager.core.domain.validation import validate_request, validate_tradable, validate_weights
from pension_manager.core.ports.external import RawRecommendation

from .catalog import CatalogSnapshot, InstrumentType, standard_code
from .risk import parse_llm_risk, program_class
from .usage import Usage

HUNDRED = Decimal(100)
CENT = Decimal("0.01")
MAX_COND_TEXT = 200  # BR-REQ-03
MAX_FREE_TEXT = 1000
COUNT_MIN, COUNT_MAX = 1, 15  # BR-REQ-04
# BR-PRIV-04: 숫자 8자리 이상 (숫자 사이 하이픈 · 공백 1개 허용). 쉼표 금액 (10,000,000) 은 통과
ACCOUNT_LIKE = re.compile(r"(?<!\d)\d(?:[ -]?\d){7,}(?!\d)")
ACCOUNT_MESSAGE = (
    "계좌번호로 보이는 내용이 있습니다. 지우고 다시 요청하세요 (금액은 10,000,000 처럼 쉼표를 넣어 주세요)"
)


# ---------- 추천 조건 (BR-REQ, BR-PRIV-04) ----------


def _parse_decimal(text: str) -> Decimal | None:
    try:
        value = Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _parse_count(text: str) -> int | None:
    t = text.strip()
    return int(t) if re.fullmatch(r"\d{1,3}", t) else None


def looks_like_account(text: str) -> bool:
    return bool(ACCOUNT_LIKE.search(text))


def parse_request(form: Mapping[str, str]) -> tuple[RecommendationRequest | None, list[Violation]]:
    """화면 폼 → 추천 조건. 위반이 있으면 (None, 모든 위반) — BR-REQ-08 (작업 시작 안 함)."""
    out: list[Violation] = []
    target = _parse_decimal(form.get("target_risk_pct", ""))
    if target is None or validate_request(target):
        out.append(Violation("BR-REQ-01", "target_risk_pct", "0 ~ 70% 사이로 입력하세요"))

    profile_text = form.get("profile", "") or Profile.NEUTRAL.value
    profile = Profile(profile_text) if profile_text in Profile.__members__ else None
    if profile is None:
        out.append(Violation("BR-REQ-02", "profile", "투자 성향을 선택하세요"))

    texts: dict[str, str] = {}
    for key, label, limit in (
        ("preferences", "선호 조건", MAX_COND_TEXT),
        ("exclusions", "제외 조건", MAX_COND_TEXT),
        ("free_text", "요청문", MAX_FREE_TEXT),
    ):
        value = form.get(key, "").strip()
        texts[key] = value
        if len(value) > limit:
            out.append(Violation("BR-REQ-03", key, f"{label}은(는) {limit:,}자 이하로 입력하세요"))
        elif looks_like_account(value):
            out.append(Violation("BR-PRIV-04", key, ACCOUNT_MESSAGE))

    min_count = _parse_count(form.get("min_count", "3"))
    max_count = _parse_count(form.get("max_count", "8"))
    if (
        min_count is None
        or max_count is None
        or not (COUNT_MIN <= min_count <= COUNT_MAX)
        or not (COUNT_MIN <= max_count <= COUNT_MAX)
        or min_count > max_count
    ):
        out.append(Violation("BR-REQ-04", "count", "종목 수는 1 ~ 15, 최소가 최대보다 클 수 없습니다"))

    if out:
        return None, out
    assert target is not None and profile is not None and min_count is not None and max_count is not None
    return (
        RecommendationRequest(
            target_risk_pct=target.quantize(CENT),
            profile=profile,
            preferences=texts["preferences"],
            exclusions=texts["exclusions"],
            free_text=texts["free_text"],
            min_count=min_count,
            max_count=max_count,
        ),
        [],
    )


# ---------- 추천 응답 (BR-REC) ----------


class RecStatus(StrEnum):
    PASSED = "PASSED"
    VIOLATIONS = "VIOLATIONS"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class DraftLine:
    code: str  # 표준 코드 (BR-CAT-01)
    raw_code: str
    name: str
    weight_pct: Decimal
    kind: Kind
    risk: Risk  # 프로그램 판정 (BR-RISK-U3-01)
    asset_class_id: int
    asset_class: str
    llm_risk: Risk | None = None  # 참고용 (BR-RISK-U3-03)
    reason: str = ""

    @property
    def risk_mismatch(self) -> bool:
        return self.llm_risk is not None and self.llm_risk is not self.risk

    def weight_line(self) -> WeightLine:
        return WeightLine(
            code=self.code,
            name=self.name,
            weight_pct=self.weight_pct,
            risk=self.risk,
            kind=self.kind,
            asset_class=self.asset_class,
            reason=self.reason,
        )


@dataclass(frozen=True)
class RecommendationDraft:
    lines: tuple[DraftLine, ...]
    cash_weight_pct: Decimal
    strategy_summary: str
    sources: tuple[SourceLink, ...] = ()
    adjustments: tuple[str, ...] = ()

    @property
    def total_pct(self) -> Decimal:
        return sum((ln.weight_pct for ln in self.lines), Decimal(0)) + self.cash_weight_pct

    @property
    def risk_pct(self) -> Decimal:
        return sum((ln.weight_pct for ln in self.lines if ln.risk is Risk.RISK), Decimal(0))

    def summary(self) -> list[tuple[str, Decimal]]:
        """재요청용 초안 요약 (종목코드 · 비중, BR-REC-10)."""
        return [(ln.code, ln.weight_pct) for ln in self.lines]


@dataclass(frozen=True)
class Attempt:
    n: int
    draft: RecommendationDraft | None
    violations: tuple[Violation, ...] = ()
    format_error: str | None = None
    feedback_sent: str = ""

    @property
    def passed(self) -> bool:
        return self.draft is not None and not self.violations

    @property
    def has_block(self) -> bool:
        return any(v.severity is Severity.BLOCK for v in self.violations)


@dataclass(frozen=True)
class Failure:
    reason: str  # BR-FB-01 원인 코드
    message: str


@dataclass(frozen=True)
class RecommendationRecord:
    """추천 1회 기록 (최근 20건 보관). 확정 포트폴리오는 기록이 지워져도 남음."""

    request: RecommendationRequest
    provider: str
    model: str
    requested_at: datetime
    status: RecStatus
    attempts: tuple[Attempt, ...] = ()
    final_attempt: int | None = None
    failure: Failure | None = None
    price_date: date | None = None
    usage: Usage = field(default_factory=Usage)
    finished_at: datetime | None = None
    job_id: str = ""
    id: int | None = None

    @property
    def display_attempt(self) -> Attempt | None:
        if self.final_attempt is None:
            return None
        return next((a for a in self.attempts if a.n == self.final_attempt), None)

    @property
    def last_was_format_error(self) -> bool:
        """BR-REC-11: 마지막 시도만 형식 오류면 그 전 시도를 보여 주고 표시."""
        return bool(self.attempts) and self.attempts[-1].draft is None and self.final_attempt is not None


def _round_pct(value: Decimal, label: str, adjustments: list[str]) -> Decimal:
    rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if rounded != value:
        adjustments.append(f"비중 반올림 ({label}): {value.normalize():f} → {rounded:.2f}")
    return rounded


def _to_decimal(value: object) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float | Decimal | str):
        return _parse_decimal(str(value))
    return None


def _guess_type(code: str) -> InstrumentType:
    return InstrumentType.GOV_BOND if len(code) == 12 and code.startswith("KR") else InstrumentType.ETF


def normalize(
    raw: RawRecommendation,
    catalog: CatalogSnapshot,
    saved: Mapping[str, Classification],
    asset_classes: Iterable[AssetClass],
) -> tuple[RecommendationDraft, list[Violation]]:
    """BR-REC-02 (정규화) + BR-REC-03 (형식 · 중복 검사). 형식 위반은 BLOCK."""
    classes = list(asset_classes)
    out: list[Violation] = []
    adjustments: list[str] = []
    lines: list[DraftLine] = []
    for i, rl in enumerate(raw.lines, start=1):
        code = standard_code(str(rl.code or ""))
        label = code or f"{i}번째 줄"
        if not code:
            out.append(
                Violation("BR-REC-03", f"line{i}", f"응답 형식 오류: {i}번째 종목의 종목코드가 없습니다")
            )
            continue
        weight = _to_decimal(rl.weight)
        if weight is None or weight < 0 or weight > HUNDRED:
            out.append(
                Violation(
                    "BR-REC-03", code, f"응답 형식 오류: {label} 의 비중이 0 ~ 100 사이 숫자가 아닙니다"
                )
            )
            weight = Decimal(0)
        else:
            weight = _round_pct(weight, label, adjustments)
        reason = str(rl.reason or "").strip()
        if not reason:
            out.append(Violation("BR-REC-03", code, f"응답 형식 오류: {label} 의 추천 이유가 없습니다"))
        inst = catalog.get(code)
        itype = inst.type if inst else _guess_type(code)
        name = inst.name if inst else str(rl.name or "").strip() or code
        pc = program_class(code, itype, name, inst.underlying_index if inst else None, saved, classes)
        lines.append(
            DraftLine(
                code=code,
                raw_code=str(rl.code),
                name=name,
                weight_pct=weight,
                kind=itype.kind,
                risk=pc.risk,
                asset_class_id=pc.asset_class.id,
                asset_class=pc.asset_class.name,
                llm_risk=parse_llm_risk(rl.risk),
                reason=reason,
            )
        )
    for code, n in Counter(ln.code for ln in lines).items():
        if n > 1:
            out.append(Violation("BR-REC-03", code, f"종목 {code} 이(가) {n}번 나옵니다"))

    cash = _to_decimal(raw.cash_weight) if raw.cash_weight not in (None, "") else Decimal(0)
    if cash is None or cash < 0 or cash > HUNDRED:
        out.append(Violation("BR-REC-03", "CASH", "응답 형식 오류: 현금 비중이 0 ~ 100 사이 숫자가 아닙니다"))
        cash = Decimal(0)
    else:
        cash = _round_pct(cash, "현금", adjustments)
    summary = (raw.strategy_summary or "").strip()
    if not summary:
        out.append(Violation("BR-REC-03", "summary", "응답 형식 오류: 전략 요약이 없습니다"))
    sources = tuple(s for s in raw.sources if s.url.lower().startswith(("http://", "https://")))
    draft = RecommendationDraft(tuple(lines), cash, summary, sources, tuple(adjustments))
    return draft, out


def fix_small_sum(draft: RecommendationDraft, tolerance_pct: Decimal) -> RecommendationDraft:
    """BR-REC-04: 합계와 100 의 차이가 0 < 차이 ≤ 0.10%p 면 현금으로 맞춤 (현금이 0 미만이 되면 안 맞춤)."""
    diff = HUNDRED - draft.total_pct
    if diff == 0 or abs(diff) > tolerance_pct:
        return draft
    cash = draft.cash_weight_pct + diff
    if cash < 0:
        return draft
    sign = "+" if diff > 0 else ""
    note = f"합계 맞춤: 현금 {sign}{diff:.2f}%p"
    return replace(draft, cash_weight_pct=cash, adjustments=(*draft.adjustments, note))


def check_recommendation(
    draft: RecommendationDraft,
    request: RecommendationRequest,
    catalog: CatalogSnapshot,
    rules: DcRules,
    *,
    require_sources: bool,
) -> list[Violation]:
    """BR-REC-05 ~ 09. 형식 검사 (BR-REC-03) 는 normalize 가 함."""
    lines = [ln.weight_line() for ln in draft.lines]
    out = validate_weights(lines, draft.cash_weight_pct, target_risk_pct=request.target_risk_pct)  # BR-REC-05
    risk = draft.risk_pct
    floor = max(request.target_risk_pct - rules.risk_floor_gap_pct, Decimal(0))
    if risk < floor:  # BR-REC-06
        out.append(
            Violation(
                "BR-REC-06",
                "risk",
                f"위험자산 {risk:.2f}% 가 목표 {request.target_risk_pct:.2f}% 보다 "
                f"{rules.risk_floor_gap_pct:.0f}%p 넘게 낮습니다",
                Severity.CONDITION,
            )
        )
    out += validate_tradable(  # BR-REC-07
        [ln.code for ln in draft.lines],
        catalog.listed_codes,
        catalog.tradable_codes,
        reasons=catalog.exclusion_messages(),
    )
    count = len(draft.lines)
    if not (request.min_count <= count <= request.max_count):  # BR-REC-08
        out.append(
            Violation(
                "BR-REC-08",
                "count",
                f"종목 수 {count}개가 조건 {request.min_count} ~ {request.max_count}개를 벗어납니다",
                Severity.CONDITION,
            )
        )
    if require_sources and not draft.sources:  # BR-REC-09 (Claude 일 때만)
        out.append(Violation("BR-REC-09", "sources", "웹 검색 출처가 없습니다", Severity.CONDITION))
    return out


def format_error_violation(detail: str) -> Violation:
    """BR-REC-03: 응답 자체를 읽을 수 없음 → 초안 없이 위반 1개."""
    return Violation("BR-REC-03", "response", f"응답 형식 오류: {detail}")


def decide(
    attempts: Sequence[Attempt], failure: Failure | None
) -> tuple[RecStatus, int | None, Failure | None]:
    """BR-REC-11 · 12: (상태, 표시 시도 번호, 실패)."""
    if failure is not None:
        status = RecStatus.CANCELLED if failure.reason == "CANCELLED" else RecStatus.FAILED
        return status, None, failure
    passed = next((a for a in attempts if a.passed), None)
    if passed is not None:
        return RecStatus.PASSED, passed.n, None
    formed = [a for a in attempts if a.draft is not None]
    if formed:
        return RecStatus.VIOLATIONS, formed[-1].n, None
    return RecStatus.FAILED, None, Failure("FORMAT", "LLM 응답 형식 오류")


# ---------- 편집 · 확정 (BR-TP) ----------


@dataclass(frozen=True)
class EditLine:
    """편집 초안 1줄 (화면 폼 값). weight_text 는 입력 그대로."""

    code: str
    name: str
    kind: Kind
    weight_text: str
    asset_class_id: int
    risk: Risk
    reason: str = ""


@dataclass(frozen=True)
class PortfolioDraft:
    """편집 초안 (서버에 저장하지 않음, BR-TP-03)."""

    origin: TargetOrigin
    lines: tuple[EditLine, ...] = ()
    cash_text: str = ""
    record_id: int | None = None
    strategy_summary: str = ""
    sources: tuple[SourceLink, ...] = ()
    price_date: date | None = None
    target_risk_pct: Decimal | None = None

    @property
    def codes(self) -> list[str]:
        return [ln.code for ln in self.lines]


@dataclass(frozen=True)
class DraftCheck:
    total_pct: Decimal | None
    risk_pct: Decimal | None
    violations: tuple[Violation, ...]
    lines: tuple[WeightLine, ...] = ()
    cash_weight_pct: Decimal | None = None

    @property
    def can_confirm(self) -> bool:
        return not self.violations


def _parse_weight(text: str) -> Decimal | None:
    if not text.strip():
        return Decimal(0)
    return _parse_decimal(text)


def check_portfolio_draft(
    draft: PortfolioDraft, catalog: CatalogSnapshot, asset_classes: Iterable[AssetClass]
) -> DraftCheck:
    """BR-TP-03: 합계 · 위험자산 · 위반 (BR-W-01 · 02 · 03 (70% 만), BR-W-05, 같은 종목 2줄). 모두 BLOCK."""
    classes = {ac.id: ac for ac in asset_classes}
    out: list[Violation] = []
    if catalog.is_empty:
        out.append(Violation("BR-CAT-05", "catalog", "먼저 종목 목록을 갱신하세요"))
    lines: list[WeightLine] = []
    parse_failed = False
    for ln in draft.lines:
        weight = _parse_weight(ln.weight_text)
        if weight is None:
            parse_failed = True
            out.append(
                Violation("BR-W-01", ln.code, f"{ln.name}: 비중은 0 ~ 100 사이, 소수점 둘째 자리까지입니다")
            )
            weight = Decimal(0)
        ac = classes.get(ln.asset_class_id)
        out += [replace(v, target=ln.code) for v in validate_assignable(ac)]
        lines.append(
            WeightLine(
                code=ln.code,
                name=ln.name,
                weight_pct=weight,
                risk=ln.risk,
                kind=ln.kind,
                asset_class=ac.name if ac else "",
                reason=ln.reason,
            )
        )
    cash = _parse_weight(draft.cash_text)
    if cash is None:
        parse_failed = True
        out.append(Violation("BR-W-01", "CASH", "현금: 비중은 0 ~ 100 사이, 소수점 둘째 자리까지입니다"))
        cash = Decimal(0)
    out += validate_weights(lines, cash)  # 목표 하한 · 목표 초과는 적용 안 함
    out += validate_tradable(
        [ln.code for ln in lines],
        catalog.listed_codes,
        catalog.tradable_codes,
        reasons=catalog.exclusion_messages(),
    )
    for code, n in Counter(ln.code for ln in lines).items():
        if n > 1:
            out.append(Violation("BR-TP-03", code, f"종목 {code} 이(가) {n}줄 있습니다"))
    total = sum((ln.weight_pct for ln in lines), Decimal(0)) + cash
    risk = sum((ln.weight_pct for ln in lines if ln.risk is Risk.RISK), Decimal(0))
    return DraftCheck(
        total_pct=None if parse_failed else total,
        risk_pct=None if parse_failed else risk,
        violations=tuple(replace(v, severity=Severity.BLOCK) for v in out),
        lines=tuple(lines),
        cash_weight_pct=cash,
    )


def classification_changes(
    lines: Iterable[WeightLine],
    saved: Mapping[str, Classification],
    asset_classes: Iterable[AssetClass],
) -> list[tuple[str, int, Risk]]:
    """BR-RISK-U3-04: (자산군, 위험 · 안전) 이 U1 현재 적용 분류와 다른 종목만.

    반환: (code, asset_class_id, risk) 목록.
    """
    classes = list(asset_classes)
    by_name = {ac.name: ac for ac in classes}
    changes: list[tuple[str, int, Risk]] = []
    for ln in lines:
        ac = by_name.get(ln.asset_class)
        if ac is None or ln.kind is None:
            continue
        current = effective_classification(ln.code, ln.kind, saved, classes)
        if current.asset_class.id != ac.id or current.risk is not ln.risk:
            changes.append((ln.code, ac.id, ln.risk))
    return changes
