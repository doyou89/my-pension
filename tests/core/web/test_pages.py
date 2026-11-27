"""화면 · API 테스트 — US-04 ~ US-08 (화면 AC), CNFR-SEC-06 · 07, CNFR-REL-06, data-testid."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from tests.core.web.conftest import BASE, EXAMPLE1, manual_form


def save_example1(client):
    r = client.post("/snapshot/manual", data=manual_form(EXAMPLE1, "1,000,000"), follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"


# ---------- US-06 현황 ----------


def test_us06_ac4_empty_state(client):
    """US-06-AC4: 스냅샷 없음 → 안내 + 잔고 수집 (U2) · 직접 입력 · CSV 버튼."""
    html = client.get("/").text
    assert "아직 잔고가 없습니다" in html
    assert (
        'data-testid="holdings-empty-manual-link"' in html and 'data-testid="holdings-empty-csv-link"' in html
    )
    assert 'data-testid="collect-start-button"' in html and 'hx-post="/collect"' in html


def test_us06_ac2_ac3_ac5_holdings_numbers(client):
    """US-06-AC2 · AC3 · AC5: 예시 1 숫자, 기준 시각 · 출처, 원 · % 형식, 한국어."""
    save_example1(client)
    html = client.get("/").text
    for expected in (
        'data-testid="holdings-eval-ETFA">5,000,000원',
        'data-testid="holdings-pnl-ETFA">500,000원',
        'data-testid="holdings-return-ETFA">11.11%',
        'data-testid="holdings-weight-ETFA">50.00%',
        'data-testid="holdings-eval-KRB">4,000,000원',
        'data-testid="holdings-pnl-KRB">0원',
        'data-testid="holdings-return-KRB">0.00%',
        'data-testid="holdings-weight-KRB">40.00%',
        'data-testid="holdings-eval-cash">1,000,000원',
        'data-testid="holdings-weight-cash">10.00%',
        'data-testid="total-value">10,000,000원',
        'data-testid="snapshot-taken-at">2026-11-26 21:00',
        'data-testid="snapshot-source-badge">직접 입력',
    ):
        assert expected in html, expected
    assert '<html lang="ko">' in html


# ---------- US-08 위험자산 ----------


def test_us08_ac1_ac2_ac4_risk_warning_and_class_weights(client):
    """US-08-AC1 · AC2 · AC4: 자산군 비중, 75.00% 경고 (5.00%p), 계산식 도움말."""
    rows = [
        {"code": "DOM", "name": "국내", "kind": "ETF", "quantity": "100", "price": "50000"},
        {"code": "OVS", "name": "해외", "kind": "ETF", "quantity": "100", "price": "25000"},
        {"code": "KRB", "name": "국채", "kind": "채권", "quantity": "2000000", "price": "10000"},
    ]
    client.post("/snapshot/manual", data=manual_form(rows, "500000"))
    client.post("/classifications/OVS", data={"asset_class_id": "2", "risk": "RISK"})
    html = client.get("/").text
    assert 'data-testid="risk-ratio-value">75.00%' in html
    assert "위험자산 한도 초과 (5.00%p)" in html and 'data-testid="risk-exceeded-warning"' in html
    for name, pct in (
        ("국내주식 ETF", "50.00%"),
        ("해외주식 ETF", "25.00%"),
        ("국채", "20.00%"),
        ("현금", "5.00%"),
    ):
        assert f'data-testid="asset-class-weight-{name}">{pct}' in html
    assert "위험자산 비중 = 위험 종목 평가금액 합계 ÷ 총 적립금 (평가금액 합계 + 현금)" in html


def test_us08_ac3_no_warning_at_70(client):
    rows = [
        {"code": "A", "name": "A", "kind": "ETF", "quantity": "70", "price": "100000"},
        {"code": "B", "name": "B", "kind": "채권", "quantity": "3000000", "price": "10000"},
    ]
    client.post("/snapshot/manual", data=manual_form(rows, "0"))
    html = client.get("/").text
    assert 'data-testid="risk-ratio-value">70.00%' in html and "risk-exceeded-warning" not in html


# ---------- US-04 직접 입력 ----------


def test_us04_ac1_manual_prefill_and_history(client):
    """US-04-AC1: 저장 후 다시 열면 최근 값으로 미리 채움, 이전 스냅샷 목록."""
    html = client.get("/snapshot/manual").text
    assert 'data-testid="manual-row-1"' in html and 'data-testid="manual-entry-save-button"' in html
    save_example1(client)
    html = client.get("/snapshot/manual").text
    assert 'value="ETFA"' in html and 'value="KRB"' in html and 'value="1000000"' in html
    save_example1(client)
    assert 'data-testid="snapshot-history"' in client.get("/").text


def test_us04_ac3_errors_shown_and_not_saved(client):
    """US-04-AC3: 수량 -5 · 현재가 빈칸 → 두 행 오류 표시, 입력값 유지, 저장 안 됨."""
    rows = [
        {"code": "A", "name": "A", "kind": "ETF", "quantity": "-5", "price": "100"},
        {"code": "B", "name": "B", "kind": "ETF", "quantity": "1", "price": ""},
    ]
    r = client.post("/snapshot/manual", data=manual_form(rows, "0"))
    assert r.status_code == 400
    assert "1행: 수량은 0 이상 정수입니다" in r.text and "2행: 현재가는 필수입니다" in r.text
    assert r.text.count('class="row-error"') == 2 and 'value="-5"' in r.text
    assert "아직 잔고가 없습니다" in client.get("/").text


def test_manual_add_row_fragment(client):
    html = client.get("/snapshot/manual/row?n=3").text
    assert 'data-testid="manual-row-3"' in html and "<html" not in html


# ---------- US-05 CSV ----------


def test_us05_ac1_template_download(client):
    r = client.get("/snapshot/csv/template")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert r.content.decode("utf-8-sig").startswith(
        "종목코드,종목명,종류,수량,평균매입가,현재가,평가금액,매입금액"
    )


def test_us05_ac2_upload_and_confirm(client):
    data = "종목코드,종목명,종류,수량,현재가\r\nA,에이,ETF,10,1000\r\nCASH,,,,500\r\n".encode("cp949")
    r = client.post("/snapshot/csv", files={"file": ("a.csv", data, "text/csv")})
    assert r.status_code == 200 and 'data-testid="csv-preview-row-1"' in r.text and "500원" in r.text
    preview_id = re.search(r"/snapshot/csv/([0-9a-f]{32})/confirm", r.text).group(1)
    r = client.post(f"/snapshot/csv/{preview_id}/confirm", follow_redirects=False)
    assert r.status_code == 303
    assert 'data-testid="snapshot-source-badge">CSV 업로드' in client.get("/").text
    expired = client.post(f"/snapshot/csv/{preview_id}/confirm")
    assert expired.status_code == 409 and "미리보기가 만료" in expired.text


def test_us05_ac3_bad_row_disables_confirm(client):
    data = "종목코드,종목명,종류,수량,현재가\r\nA,A,ETF,1,1\r\nB,B,ETF,abc,1\r\nC,C,ETF,1,1\r\n".encode()
    r = client.post("/snapshot/csv", files={"file": ("a.csv", data, "text/csv")})
    assert r.status_code == 400 and "2행: 수량이 숫자가 아닙니다" in r.text
    assert 'data-testid="csv-preview-row-2" class="row-error"' in r.text
    assert 'data-testid="csv-confirm-button" disabled' in r.text
    preview_id = re.search(r"/snapshot/csv/([0-9a-f]{32})/confirm", r.text).group(1)
    assert client.post(f"/snapshot/csv/{preview_id}/confirm").status_code == 400


# ---------- US-07 분류 ----------


def test_us07_classification_page_and_htmx_row(client):
    """US-07-AC1 · AC2 · AC3: 기본값 표시, 행 저장 (htmx 조각), 도움말, 기본값으로 되돌리기."""
    save_example1(client)
    html = client.get("/classifications").text
    assert 'data-testid="classification-row-ETFA-status">기본값' in html
    assert "채권형 등 안전자산으로 인정되는 ETF 는 직접 &#39;안전&#39; 으로 바꿔 주세요" in html
    r = client.post(
        "/classifications/ETFA", data={"asset_class_id": "3", "risk": "SAFE"}, headers={"HX-Request": "true"}
    )
    assert r.status_code == 200 and "<html" not in r.text and "저장됨" in r.text
    assert "안전" in client.get("/").text.split('data-testid="holdings-row-ETFA"')[1].split("</tr>")[0]
    r = client.post("/classifications/ETFA/reset", headers={"HX-Request": "true"})
    assert "기본값" in r.text
    r = client.post(
        "/classifications/ETFA", data={"asset_class_id": "8", "risk": "SAFE"}, headers={"HX-Request": "true"}
    )
    assert r.status_code == 400 and "현금 자산군은 예수금 전용" in r.text
    assert client.post("/classifications/NOPE/reset", headers={"HX-Request": "true"}).status_code == 404


def test_classification_without_htmx_redirects_or_errors(client):
    save_example1(client)
    ok = client.post(
        "/classifications/ETFA", data={"asset_class_id": "2", "risk": "x"}, follow_redirects=False
    )
    assert ok.status_code == 303
    bad = client.post("/classifications/ETFA", data={"asset_class_id": "abc"})
    assert bad.status_code == 400 and "존재하지 않는 자산군" in bad.text
    assert client.post("/classifications/ETFA/reset", follow_redirects=False).status_code == 303


def test_asset_class_add_delete(client):
    r = client.post("/asset-classes", data={"name": "리츠", "default_risk": "SAFE"}, follow_redirects=False)
    assert r.status_code == 303
    html = client.get("/classifications").text
    assert "리츠" in html and 'data-testid="asset-class-9-delete-button"' in html
    dup = client.post("/asset-classes", data={"name": "리츠", "default_risk": "zzz"})
    assert dup.status_code == 400 and "이미 있는 자산군" in dup.text
    assert client.post("/asset-classes/1/delete").status_code == 400
    assert client.post("/asset-classes/9/delete", follow_redirects=False).status_code == 303
    assert "리츠" not in client.get("/classifications").text


# ---------- 작업 상태 ----------


def test_job_status_fragment(client, app):
    from pension_manager.core.domain.models import Job, JobKind, JobStatus
    from tests.fakes.data import T0

    app.state.core.jobs.repo.save(Job("j1", JobKind.RECOMMEND, JobStatus.RUNNING, "웹 검색 중", T0, 10))
    html = client.get("/jobs/j1").text
    assert "웹 검색 중" in html and 'hx-trigger="load delay:1.5s"' in html
    app.state.core.jobs.repo.save(
        Job(
            "j1",
            JobKind.RECOMMEND,
            JobStatus.FAILED,
            "실패",
            T0,
            10,
            error_code="TIMEOUT",
            error_message="응답 시간 초과",
        )
    )
    html = client.get("/jobs/j1").text
    assert "응답 시간 초과" in html and "hx-trigger" not in html
    assert client.get("/jobs/none").status_code == 404


# ---------- 보안 · 오류 (CNFR-SEC-06 · 07, CNFR-REL-06) ----------


def test_origin_guard(app):
    """NP-12: 다른 출처 POST 403, Origin 없으면 Referer 로 판단, 허용 안 된 Host 403."""
    with TestClient(app, base_url=BASE) as c:
        assert (
            c.post(
                "/asset-classes", data={"name": "x"}, headers={"Origin": "http://evil.example"}
            ).status_code
            == 403
        )
        assert c.post("/asset-classes", data={"name": "x"}).status_code == 403
        ok = c.post(
            "/asset-classes",
            data={"name": "x1"},
            headers={"Referer": f"{BASE}/classifications"},
            follow_redirects=False,
        )
        assert ok.status_code == 303
        assert c.get("/").status_code == 200
    with TestClient(app, base_url="http://evil.example:8765") as c:
        assert c.get("/").status_code == 403


def test_script_in_name_is_escaped(client):
    """NP-15: 종목명 <script> 는 문자로 표시."""
    rows = [
        {"code": "X1", "name": "<script>alert(1)</script>", "kind": "ETF", "quantity": "1", "price": "10"}
    ]
    client.post("/snapshot/manual", data=manual_form(rows, "0"))
    html = client.get("/").text
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_unexpected_error_page_hides_details(client, app, monkeypatch):
    """CNFR-REL-06: 화면에는 간단한 문구 · 시각만, 내부 정보 없음."""

    def boom():
        raise RuntimeError("secret internal path C:\\x")

    monkeypatch.setattr(app.state.core.holdings, "current_view", boom)
    r = client.get("/")
    assert (
        r.status_code == 500 and "처리 중 오류가 발생했습니다" in r.text and "secret internal" not in r.text
    )
    r = client.get("/", headers={"HX-Request": "true"})
    assert r.status_code == 500 and "<html" not in r.text
    nf = client.get("/no/such/page")
    assert nf.status_code == 404 and "페이지를 찾을 수 없습니다" in nf.text


def test_static_assets_local(client):
    """CNFR-USE-06 · NP-19: htmx · CSS 를 앱에서 제공 (CDN 없음)."""
    assert client.get("/static/htmx.min.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200
    html = client.get("/").text
    assert 'src="/static/htmx.min.js"' in html and "https://" not in html


def test_data_testids_on_interactive_elements(client):
    """자동화 친화 규칙: 주요 상호작용 요소에 data-testid."""
    save_example1(client)
    for path in ("/", "/snapshot/manual", "/snapshot/csv", "/classifications"):
        html = client.get(path).text
        for tag in ("<button", "<select"):
            chunks = html.split(tag)[1:]
            assert all("data-testid=" in c.split(">")[0] for c in chunks), (path, tag)
