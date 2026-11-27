"""표 해석 (순수 함수, KNP-10) — 화면 글자 (RawTables) → RawBalance.

근거: BR-READ-01 ~ 03. 열 위치는 머리 글자로 찾음 (순서가 바뀌어도 동작, US-03-AC2).
못 읽으면 그 항목 이름으로 CollectFailure("READ_FAILED") — 문구에 항목 이름이 나옴 (US-02-AC1).
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from pension_manager.core.ports.external import RawTable, RawTables

from .models import CollectFailure, ColumnNames, RawBalance, RawProduct
from .text_rules import clean, mask_headers

_PAREN_TAIL = re.compile(r"\([^()]*\)$")
_NAME_CODE = re.compile(r"^(?P<name>.+?)\s*\(\s*(?P<code>[A-Za-z0-9]+)\s*\)$")
_INT = re.compile(r"^-?\d+(\.0+)?$")
_SPACES = re.compile(r"\s+")


def header_key(text: str) -> str:
    """머리 글자 비교용: 공백 제거 + 끝의 괄호 설명 제거 (예: "매입원금(원)" → "매입원금")."""
    squeezed = _SPACES.sub("", text or "")
    return _PAREN_TAIL.sub("", squeezed)


def parse_amount(text: str) -> int | None:
    """쉼표 · "원" · 공백 제거, 앞의 `-` 는 음수 (BR-READ-03). 숫자가 아니면 None."""
    cleaned = _SPACES.sub("", text or "").replace(",", "").removesuffix("원")
    if not _INT.fullmatch(cleaned):
        return None
    return int(Decimal(cleaned))


def parse_rate(text: str) -> Decimal | None:
    """ "-6.67%" → Decimal("-0.0667"). 빈칸 · 숫자가 아니면 None."""
    cleaned = _SPACES.sub("", text or "").replace(",", "")
    if not cleaned.endswith("%"):
        return None
    try:
        return Decimal(cleaned[:-1]) / Decimal(100)
    except InvalidOperation:
        return None


def _all_headers(table: RawTable) -> tuple[str, ...]:
    return mask_headers(cell for row in table.headers for cell in row)


def _fail(field: str, table: RawTable) -> CollectFailure:
    return CollectFailure("READ_FAILED", field=field, found_headers=_all_headers(table))


def _locate(table: RawTable, name: str) -> tuple[int, int]:
    """머리 줄들에서 열 이름의 (줄 번호, 칸 번호). 없으면 READ_FAILED(name)."""
    key = header_key(name)
    for line_no, line in enumerate(table.headers):
        for col_no, cell in enumerate(line):
            if header_key(cell) == key:
                return line_no, col_no
    raise _fail(name, table)


def _is_empty_body(table: RawTable, cols: ColumnNames) -> bool:
    if not table.rows:
        return True
    return len(table.rows) == 1 and len(table.rows[0]) <= 1 and cols.empty_text in "".join(table.rows[0])


def _cell(group: tuple[tuple[str, ...], ...], where: tuple[int, int], name: str, table: RawTable) -> str:
    line_no, col_no = where
    if line_no >= len(group) or col_no >= len(group[line_no]):
        raise _fail(name, table)
    return clean(group[line_no][col_no])


def _amount(group: tuple[tuple[str, ...], ...], where: tuple[int, int], name: str, table: RawTable) -> int:
    value = parse_amount(_cell(group, where, name, table))
    if value is None:
        raise _fail(name, table)
    return value


def parse_products(table: RawTable, cols: ColumnNames) -> tuple[RawProduct, ...]:
    if not table.headers:
        raise _fail(cols.product_name, table)
    where = {
        name: _locate(table, name)
        for name in (
            cols.product_name,
            cols.quantity,
            cols.cost,
            cols.eval_amount,
            cols.return_rate,
            cols.pnl,
        )
    }
    if _is_empty_body(table, cols):
        return ()  # 보유 종목 0개도 정상 (BR-READ-07)
    lines = len(table.headers)  # 머리 줄 수 = 상품 1개의 줄 수 (2줄 = 상품 1개)
    if len(table.rows) % lines:
        # 줄이 빠짐: 마지막 머리 줄에 있는 항목 (평가손익) 을 읽지 못한 것으로 알림
        raise _fail(cols.pnl, table)
    products: list[RawProduct] = []
    for start in range(0, len(table.rows), lines):
        group = table.rows[start : start + lines]
        label = _cell(group, where[cols.product_name], cols.product_name, table)
        found = _NAME_CODE.fullmatch(label)
        if not found:
            raise _fail(cols.product_name, table)
        pnl_text = _cell(group, where[cols.pnl], cols.pnl, table)
        pnl = parse_amount(pnl_text)
        if pnl is None:
            raise _fail(cols.pnl, table)
        products.append(
            RawProduct(
                name=clean(found.group("name")),
                code=found.group("code").upper(),
                quantity=_amount(group, where[cols.quantity], cols.quantity, table),
                cost=_amount(group, where[cols.cost], cols.cost, table),
                eval_amount=_amount(group, where[cols.eval_amount], cols.eval_amount, table),
                return_rate=parse_rate(_cell(group, where[cols.return_rate], cols.return_rate, table)),
                pnl=pnl,
            )
        )
    return tuple(products)


def parse_summary_value(table: RawTable, name: str) -> int:
    """요약 표: 이름 칸 바로 다음 칸이 값 (BR-READ-02)."""
    key = header_key(name)
    for row in table.rows:
        for i, cell in enumerate(row[:-1]):
            if header_key(cell) == key:
                value = parse_amount(row[i + 1])
                if value is None:
                    break
                return value
    labels = mask_headers(cell for row in table.rows for cell in row[::2])
    raise CollectFailure("READ_FAILED", field=name, found_headers=labels)


def parse_cash_balance(table: RawTable, cols: ColumnNames) -> int:
    """현금잔고 표의 원화 현금잔고. 줄이 없으면 0 (DC 는 보통 "조회할 내용이 없습니다")."""
    if not table.headers:
        raise _fail(cols.cash_balance, table)
    currency_at = _locate(table, cols.cash_currency)
    balance_at = _locate(table, cols.cash_balance)
    if _is_empty_body(table, cols):
        return 0
    total, matched = 0, False
    for row in table.rows:
        group = (row,)
        currency = _cell(group, (0, currency_at[1]), cols.cash_currency, table)
        if not any(mark in currency for mark in cols.krw_marks):
            continue
        matched = True
        total += _amount(group, (0, balance_at[1]), cols.cash_balance, table)
    if not matched:
        # 줄은 있는데 원화 줄을 못 찾음 → 조용히 0 으로 두지 않음
        raise _fail(cols.cash_balance, table)
    return total


def parse_balance(tables: RawTables, cols: ColumnNames, account_label: str) -> RawBalance:
    return RawBalance(
        account_label=account_label,
        products=parse_products(tables.products, cols),
        cash_equivalent_total=parse_summary_value(tables.summary, cols.summary_cash_equivalent),
        total_eval=parse_summary_value(tables.summary, cols.summary_total),
        cash_balance=parse_cash_balance(tables.cash, cols),
        read_at=tables.read_at,
    )
