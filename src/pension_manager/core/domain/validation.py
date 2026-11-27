"""규칙 검증 (C3) — 판단만 하고 저장 · 외부 호출은 하지 않는다.

- 잔고 입력 검증: BR-IN-01 ~ 11 (직접 입력 · CSV 공통)
- 비중 · 매수 가능 · 추천 조건 검증: BR-W-01 ~ 05 (U3 · U4 재사용)
근거: aidlc-docs/construction/core/functional-design/business-rules.md §1 · §6
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from .models import (
    LABEL_TO_KIND,
    OVERRIDE_KINDS,
    RISK_LIMIT_RATIO,
    Holding,
    Kind,
    Risk,
    Severity,
    Violation,
    WeightLine,
)

CODE_PATTERN = re.compile(r"^[A-Z0-9]{1,12}$")
RESERVED_CODES = frozenset({"CASH"})
HUNDRED = Decimal("100")
LIMIT_PCT = RISK_LIMIT_RATIO * HUNDRED


@dataclass(frozen=True)
class RawHoldingRow:
    """화면 · CSV 에서 받은 원시 행 (모두 문자열, 빈칸은 "")."""

    row_no: int
    code: str = ""
    name: str = ""
    kind: str = ""
    quantity: str = ""
    avg_price: str = ""
    price: str = ""
    eval_amount: str = ""
    cost_amount: str = ""

    def is_blank(self) -> bool:
        return not any(
            v.strip()
            for v in (
                self.code,
                self.name,
                self.kind,
                self.quantity,
                self.avg_price,
                self.price,
                self.eval_amount,
                self.cost_amount,
            )
        )


@dataclass
class SnapshotInputResult:
    holdings: list[Holding] = field(default_factory=list)
    excluded_rows: list[int] = field(default_factory=list)
    cash: int | None = None
    violations: list[Violation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations


class _NotInt(Exception):
    pass


def parse_int(text: str) -> int | None:
    """쉼표 · 공백을 지우고 정수로. 빈칸 → None, 정수가 아니면 _NotInt (BR-IN-03 · 04)."""
    cleaned = text.replace(",", "").strip()
    if cleaned == "":
        return None
    if not re.fullmatch(r"[+-]?\d+", cleaned):
        raise _NotInt(text)
    return int(cleaned)


def _num(
    row: RawHoldingRow, attr: str, label: str, minimum: int, rule: str, out: list[Violation]
) -> int | None:
    try:
        value = parse_int(getattr(row, attr))
    except _NotInt:
        out.append(Violation(rule, f"{row.row_no}:{attr}", f"{row.row_no}행: {label}이(가) 숫자가 아닙니다"))
        return None
    if value is not None and value < minimum:
        out.append(
            Violation(
                rule, f"{row.row_no}:{attr}", f"{row.row_no}행: {label}은(는) {minimum} 이상 정수입니다"
            )
        )
        return None
    return value


def validate_snapshot_input(
    rows: Sequence[RawHoldingRow], cash_text: str | None, *, cash_required: bool = True
) -> SnapshotInputResult:
    """BR-IN-01 ~ 11. 위반이 하나라도 있으면 holdings 를 쓰지 말 것 (BR-IN-10)."""
    result = SnapshotInputResult()
    out = result.violations
    candidates: list[tuple[RawHoldingRow, Holding | None]] = []

    for row in rows:
        if row.is_blank():
            continue
        # BR-IN-03 · 05: 수량 0 은 오류가 아니라 제외
        try:
            qty = parse_int(row.quantity)
        except _NotInt:
            qty = None
            out.append(
                Violation("BR-IN-03", f"{row.row_no}:quantity", f"{row.row_no}행: 수량이 숫자가 아닙니다")
            )
            candidates.append((row, None))
            continue
        if qty == 0:
            result.excluded_rows.append(row.row_no)
            continue
        candidates.append((row, _validate_row(row, qty, out)))

    # BR-IN-06: 중복 종목코드 → 해당 행 모두 오류
    codes = [_clean_code(r.code) for r, _ in candidates if r.code.strip()]
    for code, n in Counter(codes).items():
        if n > 1:
            nos = [r.row_no for r, _ in candidates if _clean_code(r.code) == code]
            out.append(
                Violation(
                    "BR-IN-06",
                    ",".join(map(str, nos)),
                    f"{' · '.join(f'{no}행' for no in nos)}: 종목코드 {code} 이(가) 중복됩니다",
                )
            )

    # BR-IN-08: 예수금
    try:
        cash = parse_int(cash_text or "")
    except _NotInt:
        cash = None
        out.append(Violation("BR-IN-08", "cash", "예수금은 0 이상 정수입니다"))
    else:
        if cash is None:
            if cash_required:
                out.append(Violation("BR-IN-08", "cash", "예수금은 0 이상 정수입니다"))
            else:
                cash = 0
        elif cash < 0:
            out.append(Violation("BR-IN-08", "cash", "예수금은 0 이상 정수입니다"))
            cash = None
    result.cash = cash

    holdings = [h for _, h in candidates if h is not None]
    # BR-IN-09: 빈 스냅샷 방지 (다른 위반이 없을 때만 판단)
    if not out and not holdings and not cash:
        out.append(Violation("BR-IN-09", "snapshot", "보유 종목이나 예수금이 하나도 없습니다"))
    result.holdings = holdings if not out else []
    return result


def _clean_code(code: str) -> str:
    return code.strip().upper()


def _validate_row(row: RawHoldingRow, qty: int | None, out: list[Violation]) -> Holding | None:
    before = len(out)
    no = row.row_no
    code = _clean_code(row.code)
    name = row.name.strip()
    kind_text = row.kind.strip()

    # BR-IN-01 필수 (공통)
    for value, label, attr in (
        (code, "종목코드", "code"),
        (name, "종목명", "name"),
        (kind_text, "종류", "kind"),
    ):
        if not value:
            out.append(Violation("BR-IN-01", f"{no}:{attr}", f"{no}행: {label}은(는) 필수입니다"))
    if qty is None:
        out.append(Violation("BR-IN-01", f"{no}:quantity", f"{no}행: 수량은 필수입니다"))
    elif qty < 0:
        out.append(Violation("BR-IN-03", f"{no}:quantity", f"{no}행: 수량은 0 이상 정수입니다"))

    # BR-IN-02 종목코드
    if code and (not CODE_PATTERN.fullmatch(code) or code in RESERVED_CODES):
        out.append(Violation("BR-IN-02", f"{no}:code", f"{no}행: 종목코드 형식이 올바르지 않습니다"))

    # BR-IN-07 종류
    kind = LABEL_TO_KIND.get(kind_text) if kind_text else None
    if kind_text and kind is None:
        out.append(
            Violation("BR-IN-07", f"{no}:kind", f"{no}행: 종류는 ETF · 주식 · 채권 · 예금 중 하나입니다")
        )

    # BR-IN-04 숫자 값
    price_min = 1 if kind in (Kind.ETF, Kind.STOCK) else 0
    price = _num(row, "price", "현재가", price_min, "BR-IN-04", out)
    avg_price = _num(row, "avg_price", "평균 매입가", 0, "BR-IN-04", out)
    eval_amount = _num(row, "eval_amount", "평가금액", 1, "BR-IN-04", out)
    cost_amount = _num(row, "cost_amount", "매입금액", 0, "BR-IN-04", out)
    if kind in OVERRIDE_KINDS and price == 0:
        price = None  # 채권 · 예금 현재가 0 = 없음

    if kind is not None:
        # BR-IN-11: 직접 입력은 채권 · 예금만
        if kind not in OVERRIDE_KINDS and (row.eval_amount.strip() or row.cost_amount.strip()):
            out.append(
                Violation(
                    "BR-IN-11",
                    f"{no}:eval_amount",
                    f"{no}행: {row.kind.strip()} 는 평가금액 · 매입금액을 직접 입력할 수 없습니다 "
                    "(수량 × 현재가 로 계산)",
                )
            )
        # BR-IN-01 종류별 필수
        if kind in (Kind.ETF, Kind.STOCK) and price is None and not row.price.strip():
            out.append(Violation("BR-IN-01", f"{no}:price", f"{no}행: 현재가는 필수입니다"))
        if (
            kind is Kind.BOND
            and price is None
            and eval_amount is None
            and not _has_num_error(out, before, no)
        ):
            out.append(
                Violation(
                    "BR-IN-01", f"{no}:eval_amount", f"{no}행: 채권은 현재가나 평가금액 중 하나가 필요합니다"
                )
            )
        if kind is Kind.DEPOSIT and eval_amount is None and not row.eval_amount.strip():
            out.append(Violation("BR-IN-01", f"{no}:eval_amount", f"{no}행: 예금은 평가금액이 필수입니다"))

    if len(out) > before or kind is None or qty is None:
        return None
    return Holding(
        code=code,
        name=name,
        kind=kind,
        quantity=qty,
        price=price,
        avg_price=avg_price,
        eval_amount_override=eval_amount if kind in OVERRIDE_KINDS else None,
        cost_override=cost_amount if kind in OVERRIDE_KINDS else None,
    )


def _has_num_error(out: list[Violation], start: int, row_no: int) -> bool:
    return any(v.rule == "BR-IN-04" and v.target.startswith(f"{row_no}:") for v in out[start:])


# ---------- 비중 · 매수 가능 · 추천 조건 (BR-W, U3 · U4 용) ----------


def _two_decimals(value: Decimal) -> bool:
    try:
        return value == value.quantize(Decimal("0.01"))
    except InvalidOperation:
        return False


def validate_weights(
    lines: Sequence[WeightLine],
    cash_weight_pct: Decimal,
    *,
    target_risk_pct: Decimal | None = None,
) -> list[Violation]:
    """BR-W-01 ~ 03: 각 비중 0 ~ 100 (소수 둘째 자리), 합계 정확히 100, 위험자산 ≤ 70 (· ≤ 목표)."""
    out: list[Violation] = []
    for line in [*lines, WeightLine("CASH", "현금", cash_weight_pct, Risk.SAFE)]:
        w = line.weight_pct
        if w < 0 or w > HUNDRED or not _two_decimals(w):
            out.append(
                Violation(
                    "BR-W-01", line.code, f"{line.name}: 비중은 0 ~ 100 사이, 소수점 둘째 자리까지입니다"
                )
            )
    total = sum((line.weight_pct for line in lines), Decimal(0)) + cash_weight_pct
    if total != HUNDRED:
        out.append(Violation("BR-W-02", "total", f"비중 합계 {total:.2f}% ≠ 100%"))
    risk = sum((line.weight_pct for line in lines if line.risk is Risk.RISK), Decimal(0))
    over_target = target_risk_pct is not None and risk > target_risk_pct
    if risk > LIMIT_PCT and over_target:
        # US-12-AC4: 목표와 한도를 모두 넘으면 메시지 1개 (BLOCK)
        out.append(
            Violation(
                "BR-W-03",
                "risk",
                f"위험자산 {risk:.2f}% 가 목표 {target_risk_pct:.2f}% · 한도 {LIMIT_PCT:.0f}% 초과",
            )
        )
    elif risk > LIMIT_PCT:
        out.append(Violation("BR-W-03", "risk", f"위험자산 {risk:.2f}% > {LIMIT_PCT:.0f}%"))
    elif over_target:
        # 70% 이하지만 목표 초과 = 추천 조건 미충족 (CONDITION, U3 BR-REC-05)
        out.append(
            Violation(
                "BR-W-03",
                "risk",
                f"위험자산 {risk:.2f}% 가 목표 {target_risk_pct:.2f}% 를 넘습니다",
                Severity.CONDITION,
            )
        )
    return out


def validate_tradable(
    codes: Iterable[str],
    listed: Iterable[str],
    tradable: Iterable[str],
    *,
    reasons: Mapping[str, str] | None = None,
) -> list[Violation]:
    """BR-W-05: 상장 목록과 DC 매수 가능 목록에 모두 있어야 함.

    reasons: 상장돼 있지만 매수 불가인 종목의 사유 문구 (예: 레버리지 ETF, U3 BR-REC-07).
    """
    listed_set, tradable_set = set(listed), set(tradable)
    reasons = reasons or {}
    out: list[Violation] = []
    for code in codes:
        if code not in listed_set:
            out.append(Violation("BR-W-05", code, f"종목코드 {code} 를 찾을 수 없음"))
        elif code not in tradable_set:
            message = reasons.get(code) or f"종목코드 {code} 는 DC 계좌에서 매수할 수 없습니다"
            out.append(Violation("BR-W-05", code, message))
    return out


def validate_request(target_risk_pct: Decimal) -> list[Violation]:
    """BR-W-04: 추천 조건의 목표 위험자산 비중 0 ~ 70 (소수 둘째 자리)."""
    if target_risk_pct < 0 or target_risk_pct > LIMIT_PCT or not _two_decimals(target_risk_pct):
        return [Violation("BR-W-04", "target_risk", "0 ~ 70% 사이로 입력하세요")]
    return []
