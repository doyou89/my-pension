"""U3 화면 (C13 의 U3 부분) — frontend-components.md 4절 엔드포인트. 최종 검증은 서비스 · 도메인.

상태를 바꾸는 요청은 POST 만 (U1 OriginGuard 대상). 화면 문구에는 키 · 요청 원문 · 내부 오류를 넣지 않음.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from pension_manager.core.domain import formatting as fmt
from pension_manager.core.domain.models import PROFILE_LABELS, JobKind, Profile, TargetOrigin
from pension_manager.core.web.shell import (
    JOB_RESULT_LINKS,
    NavItem,
    add_nav,
    add_template_dir,
    enable_nav,
    render,
)
from pension_manager.recommendation.domain import messages as msg
from pension_manager.recommendation.domain.catalog import TradableSource
from pension_manager.recommendation.domain.draft import PortfolioDraft, RecStatus
from pension_manager.recommendation.domain.usage import format_usd
from pension_manager.recommendation.services.catalog import CatalogKeyMissingError, CatalogService
from pension_manager.recommendation.services.recommendation import RecommendationService
from pension_manager.recommendation.services.target_portfolio import DraftForm, TargetPortfolioService

WEB_DIR = Path(__file__).parent
router = APIRouter()

HELP_TEXTS = {
    "EXTERNAL_SEND": (
        "요청문 · 선호 · 제외 조건은 외부 LLM (Google Gemini 또는 Claude, 설정에서 고른 쪽) 으로 그대로 "
        "전송됩니다. Gemini 무료 등급에서는 Google 이 입력 내용을 제품 개선에 사용할 수 있습니다. "
        "보유 종목 · 금액 · 계좌번호는 앱이 보내지 않으니, 직접 적지 마세요."
    ),
    "TRADABLE_ESTIMATE": (
        "삼성증권 매수 가능 목록을 아직 읽지 않아, 상장 ETF 중 레버리지 · 인버스를 뺀 목록과 "
        "국채를 매수 가능으로 추정합니다. 파생 비중이 높은 ETF 등 실제로는 DC 계좌에서 "
        "살 수 없는 종목이 섞일 수 있으니 주문 전에 "
        "확인하세요."
    ),
    "OPERATING_BASE": (
        "목표 비중 100% 는 정기예금을 뺀 운용 부분 (ETF · 국채 · 현금) 기준입니다. "
        "정기예금은 매매하지 않고 그대로 둡니다."
    ),
    "RISK_FLOOR": "추천은 목표 위험자산 비중에서 5%p 아래까지 허용합니다. 확정할 때는 70% 한도만 검사합니다.",
}


@dataclass
class RecommendationWeb:
    rec: RecommendationService
    tp: TargetPortfolioService
    catalog: CatalogService


def install_recommendation(app: FastAPI, services: RecommendationWeb) -> None:
    """U3 화면을 U1 앱에 붙임: 라우터 · 템플릿 폴더 · 정적 파일 · 메뉴 · 작업 결과 링크."""
    app.state.recommendation = services
    templates = app.state.templates
    add_template_dir(templates, WEB_DIR / "templates")
    templates.env.filters.update(pct100=_pct100, usd=format_usd)
    templates.env.globals.update(
        u3_help_texts=HELP_TEXTS, profile_labels=PROFILE_LABELS, disclaimer=msg.DISCLAIMER
    )
    app.mount("/static/rec", StaticFiles(directory=str(WEB_DIR / "static")), name="static-rec")
    app.include_router(router)
    enable_nav("recommend")
    enable_nav("settings")
    add_nav(NavItem("portfolio", "목표 포트폴리오", "/portfolio"), after="recommend")
    JOB_RESULT_LINKS[JobKind.RECOMMEND.value] = ("/recommend/job/{id}", True)
    JOB_RESULT_LINKS[JobKind.CATALOG.value] = ("/settings", False)


def _pct100(value: Decimal | None) -> str:
    """백분율 값 (40.00) → "40.00%" (U1 pct 필터는 비율 0 ~ 1 을 받음)."""
    return fmt.format_pct(None if value is None else value / 100)


def u3(request: Request) -> RecommendationWeb:
    return request.app.state.recommendation


def _catalog_context(services: RecommendationWeb) -> dict:
    snap = services.catalog.snapshot()
    return {
        "catalog": snap,
        "catalog_estimate": snap.meta.tradable_source is TradableSource.RULE and not snap.is_empty,
        "catalog_empty_text": msg.CATALOG_EMPTY,
        "estimate_text": msg.TRADABLE_ESTIMATE,
    }


# ---------- 추천 화면 (F1 · F2) ----------


def _form_values(services: RecommendationWeb, form: dict | None) -> dict[str, str]:
    if form is not None:
        return form
    last = services.rec.last_request()  # BR-REQ-07
    if last is None:
        return {"target_risk_pct": "", "profile": Profile.NEUTRAL.value, "min_count": "3", "max_count": "8"}
    return {
        "target_risk_pct": f"{last.target_risk_pct:.2f}",
        "profile": last.profile.value,
        "preferences": last.preferences,
        "exclusions": last.exclusions,
        "free_text": last.free_text,
        "min_count": str(last.min_count),
        "max_count": str(last.max_count),
    }


def _recommend_page(request: Request, form: dict | None = None, violations=None, status_code: int = 200):
    services = u3(request)
    ctx = _catalog_context(services)
    status = services.rec.llm_status()
    ctx.update(
        active="recommend",
        status=status,
        form=_form_values(services, form),
        violations=violations or [],
        field_errors={v.target: v.message for v in violations or []},
        running=services.rec.running_job(),
        current=services.tp.current(),
        records=services.rec.list_records(),
        can_submit=status.key_set and not ctx["catalog"].is_empty,
        profiles=list(Profile),
    )
    return render(request, "recommend.html", ctx, status_code=status_code)


@router.get("/recommend")
async def recommend_page(request: Request):
    return _recommend_page(request)


_FORM_FIELDS = (
    "target_risk_pct",
    "profile",
    "preferences",
    "exclusions",
    "free_text",
    "min_count",
    "max_count",
)


@router.post("/recommend")
async def recommend_start(request: Request):
    """F2: 위반이 있으면 작업을 시작하지 않고 폼 + 위반 (400). 시작하면 추천 화면 (진행 상태 표시) 으로."""
    data = await request.form()
    form = {k: str(data.get(k, "")) for k in _FORM_FIELDS}
    started = await u3(request).rec.start_recommendation(form)
    if started.job is None:
        return _recommend_page(request, form, started.violations, status_code=400)
    return RedirectResponse("/recommend", status_code=303)


@router.get("/recommend/job/{job_id}")
async def recommend_by_job(request: Request, job_id: str):
    record = u3(request).rec.record_by_job(job_id)
    if record is None:
        return RedirectResponse("/recommend", status_code=303)
    return RedirectResponse(f"/recommend/{record.id}", status_code=303)


# ---------- 결과 (F4 · F8) ----------


@router.get("/recommend/{record_id}")
async def recommend_result(request: Request, record_id: int):
    view = u3(request).rec.outcome_view(record_id)
    if view is None:
        raise HTTPException(status_code=404)
    return render(
        request,
        "recommend_result.html",
        {"active": "recommend", "view": view, "RecStatus": RecStatus, "no_sources_text": msg.NO_SOURCES},
    )


# ---------- 편집 · 확정 (F5 · F6) ----------


def _draft_form(data) -> DraftForm:
    return DraftForm(
        codes=[str(x) for x in data.getlist("code")],
        weights=[str(x) for x in data.getlist("weight")],
        asset_class_ids=[str(x) for x in data.getlist("asset_class_id")],
        risks=[str(x) for x in data.getlist("risk")],
        cash=str(data.get("cash", "")),
        origin=str(data.get("origin", TargetOrigin.MANUAL.value)),
        record_id=str(data.get("record_id", "")),
    )


def _edit_page(request: Request, draft: PortfolioDraft, status_code: int = 200):
    services = u3(request)
    check, comparison = services.tp.recheck(draft)
    ctx = _catalog_context(services)
    ctx.update(
        active="portfolio",
        draft=draft,
        check=check,
        comparison=comparison,
        asset_classes=[ac for ac in services.tp.classes() if ac.name != "현금"],
    )
    return render(request, "portfolio_edit.html", ctx, status_code=status_code)


@router.get("/portfolio/edit")
async def portfolio_edit(request: Request):
    services = u3(request)
    source = request.query_params.get("from", "")
    if source.isdigit():
        draft = services.tp.draft_from_recommendation(int(source))
        if draft is None:  # FAILED · CANCELLED 기록 → 추천 화면으로
            return RedirectResponse("/recommend", status_code=303)
    else:
        draft = services.tp.draft_manual()
    return _edit_page(request, draft)


@router.post("/portfolio/draft/recheck")
async def portfolio_recheck(request: Request):
    """BR-TP-03: 합계 · 위험자산 · 위반 · 비교 조각만 다시 그림 (초안은 저장하지 않음)."""
    services = u3(request)
    draft = services.tp.parse_form(_draft_form(await request.form()))
    check, comparison = services.tp.recheck(draft)
    return render(request, "draft_check.html", {"check": check, "comparison": comparison, "draft": draft})


@router.get("/portfolio/draft/row")
async def portfolio_draft_row(request: Request, code: str = ""):
    services = u3(request)
    line = services.tp.new_line(code)
    if line is None:
        raise HTTPException(status_code=404)
    classes = [ac for ac in services.tp.classes() if ac.name != "현금"]
    return render(request, "draft_row.html", {"line": line, "asset_classes": classes})


@router.get("/instruments/search")
async def instrument_search(request: Request, q: str = ""):
    results = u3(request).catalog.search_tradable(q)
    return render(request, "search_results.html", {"results": results, "q": q.strip()})


@router.post("/portfolio/confirm")
async def portfolio_confirm(request: Request):
    """BR-TP-04: 서버에서 다시 검사 → 위반이면 편집 화면 (400), 아니면 목표 포트폴리오 화면으로."""
    services = u3(request)
    draft = services.tp.parse_form(_draft_form(await request.form()))
    portfolio, _ = services.tp.confirm(draft)
    if portfolio is None:
        return _edit_page(request, draft, status_code=400)
    return RedirectResponse("/portfolio", status_code=303)


# ---------- 목표 포트폴리오 (F7) ----------


def _portfolio_page(request: Request, portfolio, *, is_current: bool):
    services = u3(request)
    return render(
        request,
        "portfolio.html",
        {
            "active": "portfolio",
            "portfolio": portfolio,
            "is_current": is_current,
            "comparison": services.tp.comparison(portfolio) if portfolio else None,
            "history": services.tp.history(),
        },
    )


@router.get("/portfolio")
async def portfolio_page(request: Request):
    return _portfolio_page(request, u3(request).tp.current(), is_current=True)


@router.get("/portfolio/{portfolio_id}")
async def portfolio_detail(request: Request, portfolio_id: int):
    services = u3(request)
    portfolio = services.tp.get(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404)
    current = services.tp.current()
    return _portfolio_page(request, portfolio, is_current=current is not None and current.id == portfolio.id)


# ---------- 설정 (F9 · F10) ----------


def _settings_context(services: RecommendationWeb, llm=None) -> dict:
    ctx = _catalog_context(services)
    ctx.update(
        active="settings",
        status=services.rec.llm_status(),
        llm=llm or services.rec.llm_settings(),
        catalog_key_set=services.catalog.key_set,
        catalog_key_text=msg.catalog_key_missing(),
        catalog_key_hint=msg.catalog_key_hint(),
        catalog_job=services.catalog.running_job(),
    )
    return ctx


@router.get("/settings")
async def settings_page(request: Request):
    return render(request, "settings.html", _settings_context(u3(request)))


CUSTOM_MODEL = "__custom__"


@router.post("/settings/llm")
async def settings_llm_save(request: Request):
    """F11 (CR-1): 제공자 · 모델 선택 저장. 값은 서비스가 검사 (BR-LLM-02), 잘못되면 400 · 저장 안 함.

    `choice` = "제공자:모델" 또는 "제공자:__custom__" (그 제공자의 직접 입력 칸 `custom_제공자` 를 씀).
    """
    services = u3(request)
    form = await request.form()
    provider, _, model = str(form.get("choice", "")).partition(":")
    if model == CUSTOM_MODEL:
        model = str(form.get(f"custom_{provider}", ""))
    view = services.rec.save_llm_selection(provider, model)
    status_code = 400 if view.error else 200
    if request.headers.get("hx-request") == "true":
        ctx = {"llm": view, "status": services.rec.llm_status()}
        return render(request, "llm_settings.html", ctx, status_code=status_code)
    return render(request, "settings.html", _settings_context(services, view), status_code=status_code)


@router.post("/settings/llm-check")
async def settings_llm_check(request: Request):
    result = await u3(request).rec.check_connection()
    return render(request, "llm_check.html", {"result": result})


@router.post("/instruments/refresh")
async def instruments_refresh(request: Request):
    try:
        job = await u3(request).catalog.start_refresh()
    except CatalogKeyMissingError:
        return render(
            request, "catalog_message.html", {"message": msg.catalog_key_missing()}, status_code=400
        )
    return render(request, "job_status.html", {"job": job})
