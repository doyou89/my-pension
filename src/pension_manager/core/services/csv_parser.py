"""CSV 읽기 (BR-CSV-01 ~ 07) — 인코딩 판별 · 머리글 · CASH 행 · 크기 제한 · 행 번호."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from pension_manager.core.domain.models import Violation
from pension_manager.core.domain.validation import RawHoldingRow

MAX_BYTES = 1_000_000  # BR-CSV-05
MAX_ROWS = 500
ENCODINGS = ("utf-8-sig", "cp949")  # utf-8-sig 는 BOM 있음 · 없음 모두 처리 (BR-CSV-01)

REQUIRED = ("종목코드", "종목명", "종류", "수량", "현재가")
OPTIONAL = ("평균매입가", "평가금액", "매입금액")
CASH_CODE = "CASH"
_FIELD_MAP = {
    "종목코드": "code",
    "종목명": "name",
    "종류": "kind",
    "수량": "quantity",
    "평균매입가": "avg_price",
    "현재가": "price",
    "평가금액": "eval_amount",
    "매입금액": "cost_amount",
}


@dataclass
class CsvParseResult:
    rows: list[RawHoldingRow] = field(default_factory=list)
    cash_text: str | None = None
    violations: list[Violation] = field(default_factory=list)
    encoding: str | None = None


def decode(data: bytes) -> tuple[str, str] | None:
    for enc in ENCODINGS:
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return None


def parse_csv_bytes(data: bytes) -> CsvParseResult:
    result = CsvParseResult()
    if len(data) > MAX_BYTES:
        result.violations.append(Violation("BR-CSV-05", "file", "파일이 너무 큽니다 (1MB 이하)"))
        return result
    decoded = decode(data)
    if decoded is None:
        result.violations.append(
            Violation(
                "BR-CSV-01", "file", "파일 인코딩을 읽을 수 없습니다 (UTF-8 또는 엑셀 CSV 로 저장하세요)"
            )
        )
        return result
    text, result.encoding = decoded

    reader = csv.reader(io.StringIO(text))
    header_row = next(reader, None)
    if header_row is None:
        result.violations.append(
            Violation("BR-CSV-03", "header", "필수 열이 없습니다: " + ", ".join(REQUIRED))
        )
        return result
    headers = [h.strip() for h in header_row]
    missing = [h for h in REQUIRED if h not in headers]
    if missing:  # BR-CSV-03: 행 검증 없이 거부
        result.violations.append(
            Violation("BR-CSV-03", "header", "필수 열이 없습니다: " + ", ".join(missing))
        )
        return result
    index = {name: headers.index(name) for name in (*REQUIRED, *OPTIONAL) if name in headers}

    cash_rows: list[int] = []
    for row_no, cells in enumerate(reader, start=1):  # BR-CSV-06: 머리글 다음 행 = 1행
        if row_no > MAX_ROWS:
            result.violations.append(Violation("BR-CSV-05", "file", f"데이터 행은 {MAX_ROWS}개 이하입니다"))
            break

        def cell(name: str, cells=cells) -> str:
            i = index.get(name)
            return cells[i].strip() if i is not None and i < len(cells) else ""

        values = {_FIELD_MAP[name]: cell(name) for name in index}
        raw = RawHoldingRow(row_no=row_no, **values)
        if raw.is_blank():  # BR-CSV-05: 빈 행 건너뜀
            continue
        if raw.code.strip().upper() == CASH_CODE:  # BR-CSV-04
            cash_rows.append(row_no)
            result.cash_text = raw.eval_amount or raw.price
            continue
        result.rows.append(raw)
    if len(cash_rows) > 1:
        result.violations.append(
            Violation("BR-CSV-04", ",".join(map(str, cash_rows)), "CASH (예수금) 행은 하나만 있어야 합니다")
        )
    return result


TEMPLATE_HEADERS = ("종목코드", "종목명", "종류", "수량", "평균매입가", "현재가", "평가금액", "매입금액")
# BR-CSV-07: 예시 3행 (ETF · 채권 · 예금) + CASH 행. 실제 계좌 값이 아닌 예시 값
TEMPLATE_ROWS = (
    ("A000001", "예시 미국주식 ETF", "ETF", "100", "20000", "21000", "", ""),
    ("KR0000000001", "예시 국고채", "채권", "10000000", "", "", "9500000", "10000000"),
    ("100001", "예시 정기예금", "예금", "5000000", "", "", "5100000", "5000000"),
    ("CASH", "예수금", "", "", "", "", "300000", ""),
)


def template_bytes() -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(TEMPLATE_HEADERS)
    writer.writerows(TEMPLATE_ROWS)
    return buf.getvalue().encode("utf-8-sig")
