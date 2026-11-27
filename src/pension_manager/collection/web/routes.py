"""U2 화면 (KLC-08, C13 의 U2 부분) — 수집 시작 · 로그인 완료. 새 페이지는 없고 U1 화면에 조각을 붙인다.

- `POST /collect` → 수집 작업 시작, 상태 조각 (#job-panel)
- `POST /collect/{job_id}/logged-in` → 대기 중인 작업에 "로그인 완료" 신호
- 진행 조회 · 취소는 U1 의 `/jobs/{id}` · `/jobs/{id}/cancel` 그대로 (COLLECT 작업은 U2 조각으로 그림)
상태를 바꾸는 요청은 POST 만 (U1 OriginGuard 대상).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request

from pension_manager.collection.services.collection import LOGIN_STAGES, CollectionService
from pension_manager.core.domain.models import Job, JobKind, JobStatus
from pension_manager.core.ports.clock import Clock
from pension_manager.core.web.shell import add_template_dir, render

WEB_DIR = Path(__file__).parent
router = APIRouter()

# U1 작업 실행기가 붙이는 원인 (TIMEOUT · CANCELLED) 의 수집용 문구 (domain-entities 5절)
RUNNER_MESSAGES = {
    "TIMEOUT": "수집 시간이 초과되었습니다",
    "CANCELLED": "수집을 취소했습니다",
    "APP_RESTART": "앱이 다시 시작되어 수집이 중단되었습니다",
}
CLOSE_HINT = "사용이 끝나면 수집용 브라우저 창을 닫으세요"


@dataclass
class CollectionWeb:
    service: CollectionService
    clock: Clock


def collect_view(job: Job, web: CollectionWeb) -> dict[str, Any]:
    """COLLECT 작업 → 상태 조각이 그릴 값 (BR-CUI-02, KNFR-USA-01 · 02)."""
    if job.status is JobStatus.RUNNING:
        if job.stage_message in LOGIN_STAGES:
            elapsed = (web.clock.now() - job.started_at).total_seconds()
            remaining = max(0, int(web.service.login_timeout_s - elapsed))
            return {"phase": "login", "remaining_min": -(-remaining // 60)}
        return {"phase": "progress"}
    if job.status is JobStatus.DONE:
        return {"phase": "done"}
    text = RUNNER_MESSAGES.get(job.error_code or "") or job.error_message or "수집에 실패했습니다"
    return {"phase": "failed", "failure_text": text}


def install_collection(app: FastAPI, web: CollectionWeb) -> None:
    """U2 화면을 U1 앱에 붙임: 라우터 · 템플릿 폴더 · 수집 버튼 켜기 · 성공 알림."""
    app.state.collection = web
    templates = app.state.templates
    add_template_dir(templates, WEB_DIR / "templates")
    templates.env.globals.update(
        collect_view=lambda job: collect_view(job, web), collect_close_hint=CLOSE_HINT
    )
    features = app.state.core.features
    features["collect_enabled"] = True
    features["collect_notice"] = web.service.result_of  # 현황 화면 `/?collected={job}` (BR-CUI-03)
    app.include_router(router)


def _web(request: Request) -> CollectionWeb:
    return request.app.state.collection


@router.post("/collect")
async def collect_start(request: Request):
    """US-01-AC1: 수집 시작 (이미 수집 중이면 그 작업의 상태)."""
    job = await _web(request).service.start_collection()
    return render(request, "job_status.html", {"job": job})


@router.post("/collect/{job_id}/logged-in")
async def collect_logged_in(request: Request, job_id: str):
    """BR-LOGIN-04: 사용자가 로그인을 마쳤다고 알림. 대기 중인 작업이 아니면 상태만 다시 보여 줌."""
    web = _web(request)
    job = web.service.jobs.get(job_id)
    if job is None or job.kind is not JobKind.COLLECT:
        raise HTTPException(status_code=404)
    web.service.confirm_login(job_id)
    return render(request, "job_status.html", {"job": web.service.jobs.get(job_id)})
