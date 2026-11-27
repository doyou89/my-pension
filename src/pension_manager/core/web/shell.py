"""웹 골격 (LC-10, C13) — FastAPI 앱, 템플릿 (자동 이스케이프), 정적 파일, 전역 오류 처리, 라우터 등록.

다른 unit 은 `register_router` · `NAV_ITEMS` 로 자기 화면을 붙인다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.adapters.settings import Settings
from pension_manager.core.domain import formatting as fmt
from pension_manager.core.ports.clock import Clock, SystemClock
from pension_manager.core.services.holdings_query import HoldingsQueryService
from pension_manager.core.services.jobs import JobRunner
from pension_manager.core.services.snapshot_input import SnapshotInputService

from .middleware import OriginGuardMiddleware

WEB_DIR = Path(__file__).parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"

log = get_logger("web")


@dataclass(frozen=True)
class NavItem:
    key: str
    label: str
    href: str
    enabled: bool = True


# 메뉴 (frontend-components.md 1절). U3 · U4 메뉴는 해당 unit 이 enabled 로 바꿈
NAV_ITEMS: list[NavItem] = [
    NavItem("holdings", "현황", "/"),
    NavItem("snapshot", "잔고 입력", "/snapshot/manual"),
    NavItem("classifications", "종목 분류", "/classifications"),
    NavItem("recommend", "포트폴리오 추천", "/recommend", enabled=False),
    NavItem("plan", "매매 계획", "/plan", enabled=False),
    NavItem("settings", "설정", "/settings", enabled=False),
]


# 작업 종류 → 끝난 뒤 결과 링크 ({id} = 작업 ID) · 자동 이동 여부. 다른 unit 이 등록 (U3: 추천 · 목록 갱신)
JOB_RESULT_LINKS: dict[str, tuple[str, bool]] = {}


def enable_nav(key: str) -> None:
    """다른 unit 이 자기 메뉴를 켬 (frontend-components.md 1절)."""
    for i, item in enumerate(NAV_ITEMS):
        if item.key == key:
            NAV_ITEMS[i] = NavItem(item.key, item.label, item.href, True)


def add_nav(item: NavItem, after: str) -> None:
    """메뉴 추가 (이미 있으면 그대로)."""
    if any(i.key == item.key for i in NAV_ITEMS):
        return
    index = next((i for i, n in enumerate(NAV_ITEMS) if n.key == after), len(NAV_ITEMS) - 1)
    NAV_ITEMS.insert(index + 1, item)


@dataclass
class CoreServices:
    settings: Settings
    snapshot_input: SnapshotInputService
    holdings: HoldingsQueryService
    jobs: JobRunner
    clock: Clock = field(default_factory=SystemClock)
    features: dict[str, Any] = field(
        default_factory=dict
    )  # 다른 unit 이 쓰는 확장 자리 (예: collect_enabled)


def make_templates() -> Jinja2Templates:
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    env = templates.env
    env.autoescape = True  # NP-15: 끄는 곳 없음
    env.filters.update(
        won=fmt.format_won,
        number=fmt.format_number,
        pct=fmt.format_pct,
        pp=fmt.format_pp,
        dt=fmt.format_dt,
        source=fmt.format_source,
        kind=fmt.format_kind,
        risk=fmt.format_risk,
    )
    env.globals["nav_items"] = NAV_ITEMS
    env.globals["job_links"] = JOB_RESULT_LINKS
    return templates


def add_template_dir(templates: Jinja2Templates, directory: Path) -> None:
    """다른 unit 의 템플릿 폴더를 더함 (U1 base.html · macros.html 를 그대로 씀)."""
    from jinja2 import ChoiceLoader, FileSystemLoader

    env = templates.env
    env.loader = ChoiceLoader([env.loader, FileSystemLoader(str(directory))])


def render(
    request: Request, name: str, context: dict[str, Any] | None = None, status_code: int = 200
) -> HTMLResponse:
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(request, name, context or {}, status_code=status_code)


def _is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


def register_error_handlers(app: FastAPI, clock: Clock) -> None:
    """NP-06 · CNFR-REL-06: 화면에는 간단한 문구와 시각만, 로그에는 상세."""

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        message = "페이지를 찾을 수 없습니다" if exc.status_code == 404 else "요청을 처리할 수 없습니다"
        return render(
            request, "error.html", {"message": message, "at": clock.now()}, status_code=exc.status_code
        )

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        log.exception("처리되지 않은 오류: %s %s", request.method, request.url.path)
        template = "error_fragment.html" if _is_htmx(request) else "error.html"
        return render(
            request, template, {"message": "처리 중 오류가 발생했습니다", "at": clock.now()}, status_code=500
        )


def create_web_app(services: CoreServices) -> FastAPI:
    from .routes import router as core_router

    app = FastAPI(title="pension_manager", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.core = services
    app.state.templates = make_templates()
    app.add_middleware(OriginGuardMiddleware)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(core_router)
    register_error_handlers(app, services.clock)
    return app


def create_db_corrupt_app(latest_backup: str | None) -> FastAPI:
    """NP-03 · Q3 A: DB 손상 시 안내 화면만 제공 (다른 기능 · 백업 없음)."""
    app = FastAPI(title="pension_manager", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.templates = make_templates()
    app.add_middleware(OriginGuardMiddleware)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.api_route("/{path:path}", methods=["GET", "POST"], response_class=HTMLResponse)
    async def corrupt(request: Request, path: str = ""):
        return render(request, "db_corrupt.html", {"latest_backup": latest_backup}, status_code=503)

    return app
