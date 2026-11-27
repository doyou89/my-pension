"""U4 화면 (PLC-03, C13 의 U4 부분) — `GET /plan` (전체) · `GET /plan/table` (가격 고침 조각).

가격 고침은 상태를 바꾸지 않으므로 GET (PNP-09). 계획은 저장하지 않음.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request

from pension_manager.core.web.shell import add_template_dir, enable_nav, render
from pension_manager.rebalance.domain.models import PlanUnavailable, Unit
from pension_manager.rebalance.domain.planner import qty_text
from pension_manager.rebalance.services.plan import PlanService, PlanView

WEB_DIR = Path(__file__).parent
router = APIRouter()
PRICE_PREFIX = "price."

HELP = {
    "SETTLEMENT": "ETF · 국채 매도 대금은 매도일 포함 2영업일 뒤 (T+2) 에 들어옵니다",
    "ROUNDING": (
        "수량은 거래 단위 (ETF 1주, 국채 액면 1,000원) 로 내림합니다. 단위 차이로 남는 돈은 현금으로 둡니다."
    ),
    "LIMIT_BASIS": (
        "DC 위험자산 70% 한도는 정기예금을 포함한 계좌 전체 기준으로 판정합니다. "
        "목표 비중은 정기예금을 뺀 운용 부분 기준입니다."
    ),
}


@dataclass
class RebalanceWeb:
    plan: PlanService


def install_rebalance(app: FastAPI, services: RebalanceWeb) -> None:
    """U4 화면을 U1 앱에 붙임: 라우터 · 템플릿 폴더 · 필터 · 메뉴 "매매 계획"."""
    app.state.rebalance = services
    templates = app.state.templates
    add_template_dir(templates, WEB_DIR / "templates")
    templates.env.filters.update(qty=_qty, price=_price)
    templates.env.globals.update(plan_help=HELP)
    app.include_router(router)
    enable_nav("plan")


def _qty(qty: int, unit: Unit | str) -> str:
    return qty_text(qty, Unit(unit))


def _price(value: Decimal | None) -> str:
    """가격 표시: 정수면 1,234, 아니면 소수 둘째 자리 (평가금액 ÷ 수량으로 구한 채권 1단위 가치)."""
    if value is None:
        return "-"
    if value == value.to_integral_value():
        return f"{int(value):,}"
    return f"{value:,.2f}"


def _price_inputs(request: Request) -> dict[str, str]:
    return {
        key[len(PRICE_PREFIX) :]: value
        for key, value in request.query_params.items()
        if key.startswith(PRICE_PREFIX)
    }


def _context(view: PlanView) -> dict:
    return {
        "active": "plan",
        "view": view,
        "result": view.result,
        "unavailable": isinstance(view.result, PlanUnavailable),
    }


@router.get("/plan")
async def plan_page(request: Request):
    view = request.app.state.rebalance.plan.compute(_price_inputs(request))
    return render(request, "plan.html", _context(view))


@router.get("/plan/table")
async def plan_table(request: Request):
    view = request.app.state.rebalance.plan.compute(_price_inputs(request))
    return render(request, "plan_table.html", _context(view))
