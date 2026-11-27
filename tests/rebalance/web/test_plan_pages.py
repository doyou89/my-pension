"""U4 화면 테스트 — 실제 앱 조립 + U3 · U1 저장소에 데이터 넣기 (외부 호출 없음)."""

from __future__ import annotations

from decimal import Decimal

from pension_manager.core.domain.models import Holding, Kind, Risk, Snapshot, Source, WeightLine
from pension_manager.recommendation.domain.catalog import CatalogMeta
from tests.fakes.data import T0
from tests.fakes.instruments import PRICE_DATE, instruments
from tests.fakes.llm import target
from tests.recommendation.web.conftest import app, client, settings, u3  # noqa: F401 (픽스처)

BOND = "KR1035010A12"


def seed(app, *, deposit: int | None = None, cash: int = 1_000_000, with_target: bool = True):  # noqa: F811
    """예시 1 (US-15-AC1) 을 실제 저장소에 넣음: KODEX 200 = ETF A, TIGER 미국S&P500 = ETF C (종가 21,000)."""
    services = u3(app)
    services.catalog.repo.replace_all(instruments(), CatalogMeta(T0, T0, price_date=PRICE_DATE))
    holdings = [
        Holding("069500", "KODEX 200", Kind.ETF, 100, price=50_000),
        Holding(BOND, "국고02750-2706(22-4)", Kind.BOND, 4_000_000, price=10_000),
    ]
    if deposit:
        holdings.append(Holding("DEP1", "정기예금", Kind.DEPOSIT, 1, eval_amount_override=deposit))
    services.rec.snapshots.save(Snapshot(T0, Source.MANUAL, tuple(holdings), cash))
    if with_target:
        services.tp.repo.confirm(
            target(
                [
                    WeightLine("069500", "KODEX 200", Decimal(40), Risk.RISK, Kind.ETF, "국내주식 ETF"),
                    WeightLine(
                        "360750", "TIGER 미국S&P500", Decimal(20), Risk.RISK, Kind.ETF, "해외주식 ETF"
                    ),
                    WeightLine(BOND, "국고02750-2706(22-4)", Decimal(35), Risk.SAFE, Kind.BOND, "국채"),
                ],
                cash="5",
                at=T0,
            ),
            [],
        )


def test_nav_enabled_and_no_target_us_15_ac9(client, app):  # noqa: F811
    seed(app, with_target=False)
    html = client.get("/plan").text
    assert 'href="/plan" data-testid="nav-plan-link"' in html
    assert "먼저 목표 포트폴리오를 확정하세요" in html and 'data-testid="plan-recommend-button"' in html


def test_no_snapshot(client, app):  # noqa: F811
    """BR-PFB-02 · PNP-04: 스냅샷이 없으면 계획 대신 안내 + 직접 입력 · CSV 버튼 (오류 아님)."""
    u3(app).tp.repo.confirm(target([], cash="100", at=T0), [])
    html = client.get("/plan").text
    assert "먼저 잔고를 입력하세요" in html and 'data-testid="plan-snapshot-button"' in html


def test_plan_page_steps_and_summary_us_15_ac1_ac2_us_17(client, app):  # noqa: F811
    seed(app)
    html = client.get("/plan").text
    assert 'data-testid="plan-qty-1-069500">20주' in html
    assert f'data-testid="plan-qty-1-{BOND}">액면 500,000원' in html
    # 360750 종가 21,000 → 목표 2,000,000 ÷ 21,000 = 95주 (1,995,000), 지금 현금 1,000,000 → 47주
    assert 'data-testid="plan-qty-2-360750">47주' in html and 'data-testid="plan-qty-3-360750">48주' in html
    assert "종목 목록 종가 (기준일 2026-11-26)" in html
    assert 'data-testid="plan-post-weight-069500">40.00%' in html
    assert 'data-testid="plan-risk-account">' in html and "한도 70%" in html  # US-16-AC3
    assert "가격 기준: 2026-11-26 21:00 잔고" in html  # US-15-AC5 (스냅샷 시각, 한국 시간)
    assert "ETF · 국채 매도 대금은 매도일 포함 2영업일 뒤 (T+2) 에 들어옵니다" in html  # US-17-AC4


def test_order_and_fee_notice_no_order_button_us_15_ac8_us_17_ac3(client, app):  # noqa: F811
    """US-15-AC8 · US-17-AC3, PNFR-USA-04 (NFR-8 참고용 표시): 주문 버튼 없음 + 참고용 문구."""
    seed(app)
    html = client.get("/plan").text
    assert "주문은 삼성증권에서 직접 하세요" in html and "수수료 · 세금 · 보수 제외, 참고용" in html
    assert "주문하기" not in html and 'method="post"' not in html.split('id="main"')[1]


def test_deposit_locked_us_15_ac10(client, app):  # noqa: F811
    seed(app, deposit=5_100_000)
    html = client.get("/plan").text
    assert 'data-testid="plan-locked-row-DEP1"' in html and "5,100,000원" in html
    assert 'data-testid="plan-deposit-total">정기예금 5,100,000원 제외 기준' in html


def test_price_override_fragment_f3(client, app):  # noqa: F811
    """F3 · BR-PRC-02 · 04: 화면에서 고친 가격으로 조각을 다시 계산 (저장 안 함), 잘못된 값은 쓰지 않음."""
    seed(app)
    html = client.get("/plan/table", params={"price.360750": "20,000"}).text
    assert html.lstrip().startswith('<div id="plan-table"') and 'data-testid="plan-qty-2-360750">50주' in html
    assert "직접 입력" in html
    bad = client.get("/plan/table", params={"price.360750": "abc"}).text
    assert "가격은 1 ~ 100,000,000 사이 정수로 입력하세요" in bad and 'value="abc"' in bad


def test_print_css_present_pnfr_usa_01(client):  # noqa: F811
    css = client.get("/static/app.css").text
    assert "@media print" in css and ".no-print" in css


def test_u3_links_to_plan(client, app):  # noqa: F811
    """BR-FB-02 (U4 logical-components 3절): U3 화면에서 매매 계획으로 가는 링크."""
    seed(app)
    assert 'data-testid="portfolio-plan-link"' in client.get("/portfolio").text


def test_table_fragment_without_plan_is_not_error_pnfr_rel_06(client, app):  # noqa: F811
    r = client.get("/plan/table")
    assert r.status_code == 200 and "먼저 목표 포트폴리오를 확정하세요" in r.text
