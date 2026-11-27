"""U1 화면 · API (C13) — frontend-components.md 4절 엔드포인트.

상태를 바꾸는 요청은 POST 만 (OriginGuard 대상). 최종 검증은 서비스 (BR-IN · BR-CL).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response

from pension_manager.core.domain.models import Risk, Snapshot, Violation
from pension_manager.core.domain.validation import RawHoldingRow
from pension_manager.core.services.csv_parser import MAX_BYTES
from pension_manager.core.services.holdings_query import HoldingsQueryService
from pension_manager.core.services.snapshot_input import CsvPreview, SnapshotInputService

from .shell import CoreServices, _is_htmx, render

router = APIRouter()

_ROW_FIELDS = ("code", "name", "kind", "quantity", "avg_price", "price", "eval_amount", "cost_amount")
KIND_OPTIONS = ("ETF", "주식", "채권", "예금")


def core(request: Request) -> CoreServices:
    return request.app.state.core


def _holdings(request: Request) -> HoldingsQueryService:
    return core(request).holdings


def _input(request: Request) -> SnapshotInputService:
    return core(request).snapshot_input


# ---------- 현황 (US-06, US-08) ----------


@router.get("/")
async def holdings_page(request: Request):
    svc = _holdings(request)
    features = core(request).features
    # U2 가 등록한 수집 결과 조회 (`/?collected={작업 ID}` — 방금 끝난 수집으로 이동했을 때만 알림)
    notice_of = features.get("collect_notice")
    collected = request.query_params.get("collected")
    return render(
        request,
        "holdings.html",
        {
            "active": "holdings",
            "view": svc.current_view(),
            "history": svc.snapshot_history(),
            "collect_enabled": features.get("collect_enabled", False),
            "collect_notice": notice_of(collected) if notice_of and collected else None,
        },
    )


# ---------- 직접 입력 (US-04) ----------


def _manual_context(
    rows: list[RawHoldingRow],
    cash: str,
    violations: list[Violation] | None = None,
    collect_enabled: bool = False,
) -> dict:
    bad_rows = {int(v.target.split(":")[0]) for v in violations or [] if v.target.split(":")[0].isdigit()}
    for v in violations or []:  # 중복 (BR-IN-06) 은 "2,5" 처럼 여러 행
        if v.rule == "BR-IN-06":
            bad_rows.update(int(x) for x in v.target.split(",") if x.isdigit())
    return {
        "active": "snapshot",
        "collect_enabled": collect_enabled,
        "rows": rows,
        "cash": cash,
        "violations": violations or [],
        "bad_rows": bad_rows,
        "cash_error": any(v.target == "cash" for v in violations or []),
        "kind_options": KIND_OPTIONS,
    }


@router.get("/snapshot/manual")
async def manual_page(request: Request):
    form = _input(request).prefill()
    enabled = core(request).features.get("collect_enabled", False)
    return render(request, "manual.html", _manual_context(form.rows, form.cash, collect_enabled=enabled))


@router.get("/snapshot/manual/row")
async def manual_row(request: Request, n: int = 1):
    return render(
        request,
        "manual_row.html",
        {"row": RawHoldingRow(row_no=n), "kind_options": KIND_OPTIONS, "bad": False},
    )


@router.post("/snapshot/manual")
async def manual_save(request: Request):
    form = await request.form()
    columns = {f: [str(v) for v in form.getlist(f)] for f in _ROW_FIELDS}
    count = max((len(v) for v in columns.values()), default=0)
    rows = [
        RawHoldingRow(
            row_no=i + 1, **{f: (columns[f][i] if i < len(columns[f]) else "") for f in _ROW_FIELDS}
        )
        for i in range(count)
    ]
    cash = str(form.get("cash", ""))
    result = _input(request).save_manual(rows, cash)
    if isinstance(result, Snapshot):
        return RedirectResponse("/", status_code=303)
    return render(
        request,
        "manual.html",
        _manual_context(rows or [RawHoldingRow(1)], cash, result.violations),
        status_code=400,
    )


# ---------- CSV (US-05) ----------


@router.get("/snapshot/csv")
async def csv_page(request: Request):
    return render(request, "csv.html", {"active": "snapshot", "preview": None})


@router.get("/snapshot/csv/template")
async def csv_template(request: Request):
    return Response(
        content=_input(request).csv_template(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="pension-manager-sample.csv"'},
    )


@router.post("/snapshot/csv")
async def csv_upload(request: Request, file: Annotated[UploadFile, File()]):
    data = await file.read(MAX_BYTES + 1)
    preview = _input(request).parse_csv(data)
    return render(
        request,
        "csv.html",
        {"active": "snapshot", "preview": preview},
        status_code=200 if preview.ok else 400,
    )


@router.post("/snapshot/csv/{preview_id}/confirm")
async def csv_confirm(request: Request, preview_id: str):
    result = _input(request).save_csv(preview_id)
    if isinstance(result, Snapshot):
        return RedirectResponse("/", status_code=303)
    if isinstance(result, CsvPreview):
        return render(request, "csv.html", {"active": "snapshot", "preview": result}, status_code=400)
    return render(
        request,
        "csv.html",
        {
            "active": "snapshot",
            "preview": None,
            "notice": "미리보기가 만료되었습니다. 파일을 다시 올려 주세요",
        },
        status_code=409,
    )


# ---------- 종목 분류 (US-07) ----------


def _classification_context(request: Request, violations: list[Violation] | None = None) -> dict:
    svc = _holdings(request)
    return {
        "active": "classifications",
        "rows": svc.list_classifications(),
        "asset_classes": svc.list_asset_classes(),
        "violations": violations or [],
    }


@router.get("/classifications")
async def classifications_page(request: Request):
    return render(request, "classifications.html", _classification_context(request))


def _row_response(request: Request, code: str, violations: list[Violation]):
    svc = _holdings(request)
    if _is_htmx(request):
        row = svc.classification_row(code)
        if row is None:
            raise HTTPException(status_code=404)
        return render(
            request,
            "classification_row.html",
            {"row": row, "asset_classes": svc.list_asset_classes(), "row_violations": violations},
            status_code=400 if violations else 200,
        )
    if violations:
        return render(
            request, "classifications.html", _classification_context(request, violations), status_code=400
        )
    return RedirectResponse("/classifications", status_code=303)


@router.post("/classifications/{code}")
async def classification_save(request: Request, code: str):
    form = await request.form()
    try:
        asset_class_id = int(str(form.get("asset_class_id", "")))
    except ValueError:
        asset_class_id = -1
    risk_text = str(form.get("risk", ""))
    risk = Risk(risk_text) if risk_text in Risk.__members__ else None
    violations = _holdings(request).update_classification(code, asset_class_id, risk)
    return _row_response(request, code, violations)


@router.post("/classifications/{code}/reset")
async def classification_reset(request: Request, code: str):
    _holdings(request).reset_classification(code)
    return _row_response(request, code, [])


@router.post("/asset-classes")
async def asset_class_add(request: Request):
    form = await request.form()
    risk_text = str(form.get("default_risk", "RISK"))
    risk = Risk(risk_text) if risk_text in Risk.__members__ else Risk.RISK
    result = _holdings(request).add_asset_class(str(form.get("name", "")), risk)
    if isinstance(result, list):
        return render(
            request, "classifications.html", _classification_context(request, result), status_code=400
        )
    return RedirectResponse("/classifications", status_code=303)


@router.post("/asset-classes/{asset_class_id}/delete")
async def asset_class_delete(request: Request, asset_class_id: int):
    violations = _holdings(request).delete_asset_class(asset_class_id)
    if violations:
        return render(
            request, "classifications.html", _classification_context(request, violations), status_code=400
        )
    return RedirectResponse("/classifications", status_code=303)


# ---------- 작업 상태 (JobStatusPanel, BR-JOB-07) ----------


@router.get("/jobs/{job_id}")
async def job_status(request: Request, job_id: str):
    job = core(request).jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404)
    return render(request, "job_status.html", {"job": job})


@router.post("/jobs/{job_id}/cancel")
async def job_cancel(request: Request, job_id: str):
    """BR-JOB-05: 진행 중인 작업 취소 → 상태 조각."""
    jobs = core(request).jobs
    if jobs.get(job_id) is None:
        raise HTTPException(status_code=404)
    await jobs.cancel(job_id)
    return render(request, "job_status.html", {"job": jobs.get(job_id)})
