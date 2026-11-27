"""직접 입력 · CSV 서비스 — US-04-AC1 · AC3, US-05-AC1 ~ AC3, BR-CSV-01 ~ 08."""

from __future__ import annotations

import time

import pytest

from pension_manager.core.domain.models import Snapshot, Source
from pension_manager.core.domain.validation import RawHoldingRow, SnapshotInputResult
from pension_manager.core.services.csv_parser import parse_csv_bytes
from pension_manager.core.services.snapshot_input import CsvPreview, SnapshotInputService
from tests.fakes.clock import FixedClock
from tests.fakes.memory_repos import MemorySnapshotRepository

HEADER = "종목코드,종목명,종류,수량,평균매입가,현재가,평가금액,매입금액"


@pytest.fixture
def svc():
    return SnapshotInputService(MemorySnapshotRepository(), FixedClock())


def csv_bytes(*lines: str, encoding: str = "utf-8") -> bytes:
    return "\r\n".join([HEADER, *lines]).encode(encoding)


def test_us04_ac1_prefill_empty_then_latest(svc):
    """US-04-AC1 · BR-HIST-04: 스냅샷 없으면 빈 행 1개, 있으면 최근 값으로 미리 채움."""
    form = svc.prefill()
    assert len(form.rows) == 1 and form.rows[0].is_blank() and form.cash == ""
    saved = svc.save_manual(
        [
            RawHoldingRow(1, "A111110", "ETF A", "ETF", "100", "45000", "50000"),
            RawHoldingRow(2, "KR1", "국채 B", "채권", "40", "", "", "4000000", "4000000"),
        ],
        "1,000,000",
    )
    assert (
        isinstance(saved, Snapshot) and saved.source is Source.MANUAL and saved.taken_at == FixedClock().now()
    )
    form = svc.prefill()
    assert [r.code for r in form.rows] == ["A111110", "KR1"] and form.cash == "1000000"
    assert (
        form.rows[0].kind == "ETF" and form.rows[1].kind == "채권" and form.rows[1].eval_amount == "4000000"
    )


def test_us04_ac3_violations_not_saved(svc):
    """US-04-AC3 · BR-IN-10."""
    res = svc.save_manual(
        [RawHoldingRow(1, "A", "A", "ETF", "-5", "", "100"), RawHoldingRow(2, "B", "B", "ETF", "1", "", "")],
        "0",
    )
    assert isinstance(res, SnapshotInputResult) and len(res.violations) == 2
    assert svc.snapshots.latest() is None


def test_us05_ac1_template(svc):
    """US-05-AC1 · BR-CSV-07: 견본은 UTF-8 BOM, 머리글 + 예시 3행 + CASH 행, 그대로 올려도 통과."""
    data = svc.csv_template()
    assert data.startswith(b"\xef\xbb\xbf")
    text = data.decode("utf-8-sig")
    assert text.splitlines()[0] == HEADER and "CASH" in text
    preview = svc.parse_csv(data)
    assert preview.ok, preview.violations
    assert len(preview.validation.holdings) == 3 and preview.validation.cash == 300_000


def test_us05_ac2_upload_preview_then_confirm(svc):
    """US-05-AC2: 미리보기 → 확인 → CSV 스냅샷."""
    data = csv_bytes(
        "A111110,ETF A,ETF,100,,50000,,",
        "KR1,국채,채권,20000000,,,14110000,17000000",
        "B1,ETF B,ETF,0,,100,,",
        "CASH,예수금,,,,,123450,",
    )
    preview = svc.parse_csv(data)
    assert preview.ok and preview.validation.excluded_rows == [3] and preview.validation.cash == 123_450
    saved = svc.save_csv(preview.preview_id)
    assert isinstance(saved, Snapshot) and saved.source is Source.CSV and len(saved.holdings) == 2
    assert svc.save_csv(preview.preview_id) is None  # 한 번 저장한 미리보기는 폐기


def test_us05_ac3_bad_row_blocks_confirm(svc):
    """US-05-AC3: 2번째 행 수량 "abc" → 표시, 저장 안 됨."""
    preview = svc.parse_csv(csv_bytes("A,A,ETF,1,,100,,", "B,B,ETF,abc,,100,,", "C,C,ETF,1,,100,,"))
    assert not preview.ok and "2행: 수량이 숫자가 아닙니다" in preview.violations[0].message
    assert isinstance(svc.save_csv(preview.preview_id), CsvPreview)
    assert svc.snapshots.latest() is None
    assert svc.save_csv("other-id") is None


def test_cp949_and_bom_encodings():
    """BR-CSV-01: UTF-8 BOM · UTF-8 · CP949 모두 읽음."""
    line = "A,국내 ETF,ETF,1,,100,,"
    for enc in ("utf-8-sig", "utf-8", "cp949"):
        res = parse_csv_bytes(csv_bytes(line, encoding=enc))
        assert not res.violations and res.rows[0].name == "국내 ETF", enc


def test_undecodable_file():
    assert parse_csv_bytes(b"\xff\xfe\x00\x81\x00" * 10).violations[0].rule == "BR-CSV-01"


def test_missing_required_header():
    """BR-CSV-03."""
    res = parse_csv_bytes("종목코드,종목명,종류,수량\r\nA,A,ETF,1".encode())
    assert res.violations[0].rule == "BR-CSV-03" and "현재가" in res.violations[0].message and not res.rows
    assert parse_csv_bytes(b"").violations[0].rule == "BR-CSV-03"


def test_columns_any_order_extra_ignored_short_rows():
    """BR-CSV-02: 열 순서 무관, 다른 열 무시, 칸이 모자란 행은 빈칸."""
    data = " 현재가 ,메모,종목코드,종류,수량,종목명\r\n100,x,A,ETF,2,에이\r\n200,y,B,ETF\r\n".encode()
    res = parse_csv_bytes(data)
    assert res.rows[0].code == "A" and res.rows[0].price == "100" and res.rows[0].name == "에이"
    assert res.rows[1].quantity == "" and res.rows[1].row_no == 2


def test_blank_rows_skipped_and_row_numbers_kept():
    """BR-CSV-05 · 06."""
    res = parse_csv_bytes(csv_bytes("A,A,ETF,1,,100,,", ",,,,,,,", "B,B,ETF,1,,100,,"))
    assert [r.row_no for r in res.rows] == [1, 3]


def test_cash_row_rules():
    """BR-CSV-04: CASH 금액은 평가금액 (없으면 현재가), 2개 이상이면 오류."""
    assert parse_csv_bytes(csv_bytes("cash,,,,,500,,")).cash_text == "500"
    res = parse_csv_bytes(csv_bytes("CASH,,,,,,1,", "CASH,,,,,,2,"))
    assert res.violations[0].rule == "BR-CSV-04"


def test_size_and_row_limits():
    """BR-CSV-05: 1MB · 500행 제한."""
    assert parse_csv_bytes(b"x" * 1_000_001).violations[0].rule == "BR-CSV-05"
    many = csv_bytes(*[f"C{i},n,ETF,1,,1,," for i in range(501)])
    assert parse_csv_bytes(many).violations[-1].rule == "BR-CSV-05"


def test_csv_500_rows_under_2_seconds(svc):
    """CNFR-PERF-02: 500행 미리보기 2초 이내."""
    data = csv_bytes(*[f"C{i},종목{i},ETF,{i + 1},1000,1100,," for i in range(500)])
    start = time.perf_counter()
    preview = svc.parse_csv(data)
    assert preview.ok and time.perf_counter() - start < 2
