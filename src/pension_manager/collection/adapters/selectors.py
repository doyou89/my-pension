"""삼성증권 화면 주소 · 선택자 · 표 머리 글자 — **이 파일 한 곳에만** 둔다 (NFR-7, US-03, KNP-11).

화면이 바뀌어 수집이 실패하면 (로그: 항목 이름 · 선택자 · 찾은 열) 이 파일의 해당 항목만 고친 뒤
앱을 다시 시작한다. 고친 뒤 `uv run pytest tests/collection` 으로 형식 검사를 돌린다.

값의 출처: 화면 탐색 (2026-11-26, 계좌잔고 > 퇴직연금 탭) 의 화면 구조. 금액 · 계좌 글자는 여기 없음.
"확인: 수동" 표시는 실제 수집 1회 (Code Generation Step 9) 로 맞춰 보는 항목.
"""

from __future__ import annotations

from dataclasses import dataclass

from pension_manager.collection.domain.models import ColumnNames


@dataclass(frozen=True)
class Item:
    """화면 항목 1개. name = 화면 · 로그 문구에 쓰는 한국어 이름."""

    name: str
    selector: str
    description: str


@dataclass(frozen=True)
class SelectorConfig:
    allowed_host: str
    start_url: str
    balance_url: str
    login_mark: Item
    account_select: Item
    search_button: Item
    pension_tab: Item
    pension_tab_on_class: str
    product_table: Item
    summary_table: Item
    cash_table: Item
    columns: ColumnNames
    forbidden_words: tuple[str, ...]
    clickable: tuple[Item, ...]  # 누르기 허용 목록 (BR-NAV-03)

    def items(self) -> tuple[Item, ...]:
        return (
            self.login_mark,
            self.account_select,
            self.search_button,
            self.pension_tab,
            self.product_table,
            self.summary_table,
            self.cash_table,
        )


_SEARCH = Item("조회 버튼", "#doSearch", "계좌번호 옆 '조회' 버튼 (조회 전용)")
_TAB = Item("퇴직연금 탭", "#tab10 a", "잔고 구분 탭 줄의 '퇴직연금'")

SELECTORS = SelectorConfig(
    allowed_host="samsungpop.com",
    # 시작 (로그인) 화면
    start_url="https://www.samsungpop.com/",
    # 계좌잔고 (인터넷뱅킹 > 잔고/거래내역 > 계좌잔고) 메뉴 주소. 확인: 수동
    balance_url="https://www.samsungpop.com/?MENU_CODE=M1231749068453",
    login_mark=Item("로그인 표시", "a.logout", "로그인하면 위쪽에 보이는 '로그아웃' 링크 (누르지 않음)"),
    # 같은 id 의 숨은 입력 칸 (input) 이 앞에 2개 더 있어 select 로 한정 (2026-11-27 실제 화면에서 확인)
    account_select=Item("계좌 선택", "select#AcctNo", "계좌번호 선택 칸 — 항목 글자의 [계좌유형] 만 읽음"),
    search_button=_SEARCH,
    pension_tab=_TAB,
    pension_tab_on_class="on",  # 고른 탭의 <li> 에 붙는 class
    product_table=Item("상품 표", "#balanceListTb10", "퇴직연금 잔고내역 상세 (2줄 = 상품 1개)"),
    summary_table=Item("요약 표", "#areaTab10 table.tbl_row", "퇴직연금 계좌잔고 요약 (이름 칸 다음이 값)"),
    cash_table=Item("현금잔고 표", "#balanceListTop", "현금잔고상세 (통화별 현금잔고)"),
    columns=ColumnNames(
        product_name="상품명",
        quantity="수량",
        cost="매입원금",
        eval_amount="평가금액",
        return_rate="단순수익률",
        pnl="평가손익",
        summary_cash_equivalent="현금성자산",
        summary_total="총 평가금액",
        cash_currency="통화",
        cash_balance="현금잔고",
        krw_marks=("원화", "KRW"),  # 확인: 수동 (DC 계좌는 보통 줄이 없음)
        empty_text="조회할 내용이 없습니다",
        dc_account_mark="퇴직연금(DC)",
        cash_equivalent_mark="현금성자산",
        cash_equivalent_code="A00001",
    ),
    forbidden_words=("주문", "매수", "매도", "매매", "이체", "신청", "변경", "해지", "로그아웃"),
    clickable=(_SEARCH, _TAB),
)
