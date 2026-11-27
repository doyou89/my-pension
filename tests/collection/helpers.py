"""U2 테스트 도우미 (KLC-10, KNP-13).

- 견본 HTML (`fixtures/`) → RawTables: 표준 `html.parser` 로 selectors 의 표 · 계좌 선택 칸을 찾아
  실제 어댑터와 같은 모양 (머리 줄 · 본문 줄 글자) 으로 만든다. 값은 모두 지어낸 것.
- 견본을 만드는 함수 (`build_page`) 도 여기 둔다 — `python -m tests.collection.helpers` 로 fixtures 를 다시 만든다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from pension_manager.collection.adapters.selectors import SELECTORS, Item
from pension_manager.collection.domain.text_rules import account_type_of, clean
from pension_manager.core.ports.external import RawTable, RawTables
from tests.fakes.data import T0

FIXTURES = Path(__file__).parent / "fixtures"
COLS = SELECTORS.columns
DC_LABEL = "퇴직연금(DC)"


# ---------- 견본 HTML → RawTables ----------


class _Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent: _Node | None) -> None:
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.children: list[_Node | str] = []

    def text(self) -> str:
        return clean("".join(c if isinstance(c, str) else c.text() for c in self.children))

    def walk(self):
        for child in self.children:
            if isinstance(child, _Node):
                yield child
                yield from child.walk()

    def classes(self) -> list[str]:
        return self.attrs.get("class", "").split()


class _Tree(HTMLParser):
    VOID = {"br", "col", "input", "meta", "link", "img", "hr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", {}, None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, {k: v or "" for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        if tag not in self.VOID:
            self.cur = node

    def handle_endtag(self, tag):
        node = self.cur
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self.cur = node.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def _find(root: _Node, selector: str) -> _Node | None:
    """`#id` · `tag#id` · `#id tag.class` · `tag.class` 만 지원 (selectors.py 가 쓰는 모양)."""
    scope = root
    for part in selector.split():
        tag, _, rest = part.partition("#") if "#" in part else (part, "", "")
        if rest:
            scope = next(
                (n for n in scope.walk() if n.attrs.get("id") == rest and (not tag or n.tag == tag)), None
            )
        else:
            name, _, cls = tag.partition(".")
            scope = next(
                (n for n in scope.walk() if (not name or n.tag == name) and (not cls or cls in n.classes())),
                None,
            )
        if scope is None:
            return None
    return scope


def _table(root: _Node, item: Item) -> RawTable:
    table = _find(root, item.selector)
    if table is None:
        return RawTable()

    def lines(section: str) -> tuple[tuple[str, ...], ...]:
        out = []
        for part in (n for n in table.walk() if n.tag == section):
            for tr in (n for n in part.walk() if n.tag == "tr"):
                out.append(
                    tuple(c.text() for c in tr.children if isinstance(c, _Node) and c.tag in ("th", "td"))
                )
        return tuple(out)

    return RawTable(headers=lines("thead"), rows=lines("tbody"))


def tables_from_html(html: str, read_at: datetime = T0) -> RawTables:
    tree = _Tree()
    tree.feed(html)
    select = _find(tree.root, SELECTORS.account_select.selector)
    labels = tuple(account_type_of(n.text()) for n in select.walk() if n.tag == "option") if select else ()
    return RawTables(
        account_labels=labels,
        read_at=read_at,
        products=_table(tree.root, SELECTORS.product_table),
        summary=_table(tree.root, SELECTORS.summary_table),
        cash=_table(tree.root, SELECTORS.cash_table),
    )


def load(name: str) -> RawTables:
    return tables_from_html((FIXTURES / name).read_text("utf-8"))


# ---------- 견본 만들기 (값은 지어낸 것) ----------


@dataclass(frozen=True)
class P:
    name: str
    code: str
    qty: int
    cost: int
    eval: int
    rate: str
    pnl: int


NORMAL = (
    P("가나은행 퇴직플랜정기예금(1년_DC)", "100001", 5_000_000, 5_000_000, 5_100_000, "2.00%", 100_000),
    P("다라증권금융 퇴직연금 정기예금 DC(2년)", "100002", 8_000_000, 8_000_000, 8_240_000, "3.00%", 240_000),
    P("국고01234-5001(20-1)", "KR1035010A12", 10_000_000, 9_000_000, 8_500_000, "-5.56%", -500_000),
    P("견본 미국주식ETF", "A111110", 1_000, 20_000_000, 21_000_000, "5.00%", 1_000_000),
    P("견본 금현물ETF", "A222220", 300, 7_000_100, 6_300_000, "-10.00%", -700_100),
    P("견본 채권액티브ETF", "A0033P0", 500, 5_000_000, 5_250_000, "5.00%", 250_000),
    P("현금성자산(견본증권)", "A00001", 300_000, 300_000, 300_000, "0.00%", 0),
)
NORMAL_TOTAL = sum(p.eval for p in NORMAL)  # 54,690,000
HEAD1 = (
    "계정명",
    "상품명",
    "수량",
    "매입원금(원)",
    "평가금액",
    "단순수익률",
    "상품제공기관",
    "설정일",
    "기간수익률",
)
HEAD2 = ("평가손익", "연환산수익률", "자산관리기관", "1개월", "3개월", "6개월", "9개월", "1년")


def _n(value: int) -> str:
    return f"{value:,}"


def _product_rows(p: P, order: tuple[int, ...]) -> str:
    first = [
        "퇴직연금001",
        f"{escape(p.name)} ({p.code} )",
        _n(p.qty),
        _n(p.cost),
        _n(p.eval),
        p.rate,
        "견본기관",
        "",
    ]
    first = [first[i] for i in order] + ["0.10%"] * 5
    cells = "".join(
        f'<td rowspan="2">{c}</td>' if i < 4 or i >= 7 else f"<td>{c}</td>" for i, c in enumerate(first)
    )
    return f"<tr>{cells}</tr><tr><td>{_n(p.pnl)}</td><td>1.00%</td><td>견본증권</td></tr>"


def build_page(
    products: tuple[P, ...] = NORMAL,
    *,
    head1: tuple[str, ...] = HEAD1,
    order: tuple[int, ...] = tuple(range(8)),
    drop_second_row_of: int | None = None,
    accounts: tuple[str, ...] = ("…-01 [퇴직연금(DC)] 홍길동", "…-02 [종합] 홍길동"),
    cash_equivalent: int | None = None,
    total: int | None = None,
) -> str:
    """계좌잔고 화면 (퇴직연금 탭) 의 구조만 본뜬 HTML. 실제 화면의 id · 표 모양과 같게 둔다."""
    head1 = tuple(head1[i] for i in order) + head1[8:]
    body = []
    for i, p in enumerate(products):
        rows = _product_rows(p, order)
        if i == drop_second_row_of:
            rows = rows.split("</tr>")[0] + "</tr>"
        body.append(rows)
    if not products:
        body.append('<tr><td colspan="13">조회할 내용이 없습니다.</td></tr>')
    cash_eq = (
        sum(p.eval for p in products if p.code == "A00001") if cash_equivalent is None else cash_equivalent
    )
    total = sum(p.eval for p in products) if total is None else total
    options = "".join(f'<option value="v{i}">{escape(a)}</option>' for i, a in enumerate(accounts))
    th1 = "".join(f'<th scope="col">{h}</th>' for h in head1)
    th2 = "".join(f'<th scope="col">{h}</th>' for h in HEAD2)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>계좌잔고 (견본 — 값은 지어낸 것)</title></head>
<body>
<ul class="util"><li><a href="javascript:void(0);" class="logout">로그아웃</a></li></ul>
<form id="frm1"><input type="hidden" id="AcctNo" name="AcctNo" value=""></form>
<form id="frm2"><input type="hidden" id="AcctNo" name="AcctNo" value=""></form>
<table class="tbl1"><caption>계좌잔고 조회</caption><tbody><tr><th scope="row">계좌번호</th><td>
<select id="AcctNo" name="AcctNo" title="계좌번호 선택" style="display: none;">{options}</select>
<button type="button" class="btnLarge gray" id="doSearch">조회</button></td></tr></tbody></table>
<table id="balanceListTop"><caption>현금잔고상세 금액 현황 상세</caption>
<thead><tr><th scope="col">통화</th><th scope="col">현금잔고</th><th scope="col">증거금</th><th scope="col">출금가능</th></tr></thead>
<tbody><tr><td colspan="4">조회할 내용이 없습니다.</td></tr></tbody></table>
<ul class="tab"><li id="tab1" class="off"><a href="javascript:void(0);">전체</a></li>
<li id="tab10" class="on"><a href="javascript:void(0);" title="현재탭">퇴직연금</a></li></ul>
<div class="tabCon" id="areaTab10">
<table class="tbl_row taR"><caption>퇴직연금 계좌잔고 요약</caption><tbody>
<tr><th scope="row">현금성자산</th><td>{_n(cash_eq)}원</td><th scope="row">매수예약금액</th><td>0원</td><th scope="row">출금예정금액</th><td>0원</td></tr>
<tr><th scope="row">운용관리수수료</th><td>0원</td><th scope="row">자산관리 수수료</th><td>0원</td><th scope="row">총 평가금액</th><td>{_n(total)}원</td></tr>
<tr><th scope="row">공시수익률(누적)</th><td>1.00%</td><th scope="row">연환산수익률</th><td>1.00%</td><td>1.00%</td></tr>
</tbody></table>
<table id="balanceListTb10"><caption>퇴직연금 잔고내역 상세</caption>
<thead><tr>{th1}</tr><tr>{th2}</tr></thead>
<tbody>{"".join(body)}</tbody></table>
</div>
</body></html>
"""


def many_products(n: int = 50) -> tuple[P, ...]:
    """성능 테스트용 (KNFR-PERF-01): ETF n-1 개 + 현금성 1개."""
    etfs = tuple(
        P(
            f"견본 ETF {i:02d}",
            f"A{100000 + i * 10}",
            100 + i,
            (100 + i) * 10_000,
            (100 + i) * 11_000,
            "10.00%",
            (100 + i) * 1_000,
        )
        for i in range(n - 1)
    )
    return (*etfs, NORMAL[-1])


VARIANTS = {
    "normal.html": {},
    "column_renamed.html": {"head1": (*HEAD1[:3], "매입금액(원)", *HEAD1[4:])},
    "column_reordered.html": {"order": (0, 1, 3, 2, 5, 4, 6, 7)},
    "second_row_missing.html": {"drop_second_row_of": 2},
    "unknown_product.html": {
        "products": (
            *NORMAL[:5],
            P("견본 글로벌펀드", "K55101B1234", 500, 5_000_000, 5_250_000, "5.00%", 250_000),
            NORMAL[6],
        )
    },
    "holdings_zero.html": {"products": (NORMAL[6],)},
}


def write_fixtures() -> None:
    FIXTURES.mkdir(exist_ok=True)
    for name, options in VARIANTS.items():
        (FIXTURES / name).write_text(build_page(**options), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    write_fixtures()
    print(f"견본 {len(VARIANTS)}개 → {FIXTURES}")
