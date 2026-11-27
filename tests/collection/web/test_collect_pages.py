"""U2 화면 — 수집 버튼 · 로그인 대기 · 진행 · 실패 안내 · 성공 알림.

근거: BR-CUI, US-01-AC1 · AC4, US-02-AC1 · AC3 · AC4.

실제 앱 조립 (create_app) 에 가짜 P1 (FakeCollector) 을 넣어 브라우저 없이 검사한다.
"""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from pension_manager.app import create_app
from pension_manager.core.adapters.settings import Settings
from pension_manager.core.domain.models import JobStatus
from tests.collection.helpers import load
from tests.fakes.broker import FakeBrokerSession, FakeCollector
from tests.fakes.clock import FixedClock

BASE = "http://127.0.0.1:8765"


def make_client(tmp_path, monkeypatch, collector, **settings):
    monkeypatch.chdir(tmp_path)
    cfg = Settings(data_dir=tmp_path / "data", open_browser=False, **settings)
    clock = FixedClock()
    app = create_app(cfg, clock, collector=collector)
    return TestClient(app, base_url=BASE, headers={"Origin": BASE}, raise_server_exceptions=False), app, clock


@pytest.fixture
def rig(tmp_path, monkeypatch):
    session = FakeBrokerSession(load("normal.html"))
    client, app, clock = make_client(tmp_path, monkeypatch, FakeCollector(session))
    with client:
        yield client, app, session, clock


def _job_id(html: str) -> str:
    return html.split('data-testid="job-status-')[1].split('"')[0]


def _wait_finished(client, app, job_id: str):
    for _ in range(100):
        client.get(f"/jobs/{job_id}")  # 요청을 처리하는 동안 작업이 진행됨
        job = app.state.core.jobs.get(job_id)
        if job.status.finished:
            return job
        time.sleep(0.02)
    raise AssertionError("작업이 끝나지 않음")


def test_collect_button_on_holdings_and_manual_pages(rig):
    """BR-CUI-01: 현황 (빈 상태 · 스냅샷 머리) · 직접 입력 화면의 "잔고 수집" 버튼 (POST)."""
    client, *_ = rig
    for path in ("/", "/snapshot/manual"):
        html = client.get(path).text
        assert 'data-testid="collect-start-button"' in html and 'hx-post="/collect"' in html
        assert 'href="/collect"' not in html  # GET 으로 시작하지 않음


def test_start_shows_login_wait_with_buttons_and_remaining_time(rig):
    """US-01-AC1 · KNFR-USA-01."""
    client, app, session, clock = rig
    html = client.post("/collect").text
    job_id = _job_id(html)
    assert "브라우저에서 직접 로그인한 뒤 &#39;로그인 완료&#39; 를 누르세요" in html
    assert (
        'data-testid="collect-login-done-button"' in html and f'hx-post="/collect/{job_id}/logged-in"' in html
    )
    assert 'data-testid="collect-cancel-button"' in html and f'hx-post="/jobs/{job_id}/cancel"' in html
    assert 'data-testid="collect-login-remaining">(남은 시간 약 5분)' in html
    assert f'hx-get="/jobs/{job_id}"' in html and "data-auto-redirect" not in html
    clock.advance(seconds=200)
    assert "(남은 시간 약 2분)" in client.get(f"/jobs/{job_id}").text
    assert _job_id(client.post("/collect").text) == job_id  # 다시 눌러도 같은 작업 (BR-JOB-01)
    assert client.get("/").text.count("collect-success-notice") == 0
    client.post(f"/jobs/{job_id}/cancel")


def test_login_done_then_success_redirect_and_notice(rig):
    """US-01-AC4 · BR-CUI-03: 성공 → 현황으로 이동 + 한 줄 요약."""
    client, app, session, clock = rig
    job_id = _job_id(client.post("/collect").text)
    assert client.post(f"/collect/{job_id}/logged-in").status_code == 200
    job = _wait_finished(client, app, job_id)
    assert job.status is JobStatus.DONE
    html = client.get(f"/jobs/{job_id}").text
    assert f'data-auto-redirect="/?collected={job_id}"' in html and "hx-get" not in html
    page = client.get(f"/?collected={job_id}").text
    assert 'data-testid="collect-success-notice"' in page
    assert "삼성증권에서 잔고를 수집했습니다 (종목 6개, 예수금 300,000원)" in page
    assert "사용이 끝나면 수집용 브라우저 창을 닫으세요" in page
    assert 'data-testid="holdings-row-A111110"' in page and "자동 수집" in page or "AUTO" in page
    assert "collect-success-notice" not in client.get("/").text  # 방금 끝난 수집으로 왔을 때만
    assert "collect-success-notice" not in client.get("/?collected=unknown").text


def test_login_not_confirmed_keeps_waiting(tmp_path, monkeypatch):
    """BR-LOGIN-04."""
    session = FakeBrokerSession(load("normal.html"), logged_in=[False, True])
    client, app, _ = make_client(tmp_path, monkeypatch, FakeCollector(session))
    with client:
        job_id = _job_id(client.post("/collect").text)
        client.post(f"/collect/{job_id}/logged-in")
        html = ""
        for _ in range(50):
            html = client.get(f"/jobs/{job_id}").text
            if "확인되지 않았습니다" in html:
                break
            time.sleep(0.02)
        assert "삼성증권 로그인이 확인되지 않았습니다. 로그인한 뒤 다시 누르세요" in html
        assert 'data-testid="collect-login-done-button"' in html
        client.post(f"/collect/{job_id}/logged-in")
        assert _wait_finished(client, app, job_id).status is JobStatus.DONE


def test_failure_shows_reason_and_manual_csv_links(tmp_path, monkeypatch):
    """US-02-AC1 · AC3: 항목 이름이 든 문구 + 직접 입력 · CSV 버튼. 저장된 잔고는 그대로."""
    session = FakeBrokerSession(load("column_renamed.html"))
    client, app, _ = make_client(tmp_path, monkeypatch, FakeCollector(session))
    with client:
        job_id = _job_id(client.post("/collect").text)
        client.post(f"/collect/{job_id}/logged-in")
        assert _wait_finished(client, app, job_id).status is JobStatus.FAILED
        html = client.get(f"/jobs/{job_id}").text
        assert 'data-testid="collect-failure-text"' in html and "매입원금 항목을 읽지 못했습니다" in html
        assert 'data-testid="collect-manual-link"' in html and 'href="/snapshot/manual"' in html
        assert 'data-testid="collect-csv-link"' in html and 'href="/snapshot/csv"' in html
        assert "hx-get" not in html and "data-auto-redirect" not in html
        assert "아직 잔고가 없습니다" in client.get("/").text  # US-02-AC2


def test_cancel_and_login_timeout_messages(tmp_path, monkeypatch):
    """US-02-AC4 · BR-LOGIN-05."""
    client, app, _ = make_client(
        tmp_path, monkeypatch, FakeCollector(FakeBrokerSession(load("normal.html"))), login_timeout_s=1
    )
    with client:
        job_id = _job_id(client.post("/collect").text)
        html = client.post(f"/jobs/{job_id}/cancel").text
        assert "수집을 취소했습니다" in html and 'data-testid="collect-manual-link"' in html
        job_id = _job_id(client.post("/collect").text)
        job = _wait_finished(client, app, job_id)
        assert job.error_code == "LOGIN_TIMEOUT"
        assert "로그인이 완료되지 않아 수집을 취소했습니다" in client.get(f"/jobs/{job_id}").text
        assert "아직 잔고가 없습니다" in client.get("/").text


def test_no_browser_message(tmp_path, monkeypatch):
    """KNFR-USA-03."""
    client, app, _ = make_client(tmp_path, monkeypatch, FakeCollector(error="NO_BROWSER"))
    with client:
        job_id = _job_id(client.post("/collect").text)
        _wait_finished(client, app, job_id)
        html = client.get(f"/jobs/{job_id}").text
        assert "Edge 를 찾지 못했습니다 — 직접 입력 · CSV 를 쓰세요" in html


def test_posts_need_same_origin_and_known_job(rig):
    """U1 OriginGuard: 다른 출처의 POST 는 수집을 시작하지 못함."""
    client, app, session, _ = rig
    assert client.post("/collect", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/collect/unknown/logged-in").status_code == 404
    assert client.get("/collect").status_code in (404, 405)  # GET 으로는 시작하지 않음


def test_default_app_uses_real_collector_but_does_not_launch_on_start(tmp_path, monkeypatch):
    """KLC-09: 시작 때 브라우저를 띄우지 않음, 포트는 설정값. 앱 종료 때 하는 일도 없음."""
    client, app, _ = make_client(tmp_path, monkeypatch, None, browser_debug_port=9555)
    with client:
        launcher = app.state.collection.service.collector.launcher
        assert launcher.port == 9555 and launcher.just_launched is False
        assert launcher.profile_dir == tmp_path / "data" / "browser-profile"
        assert not launcher.profile_dir.exists()
        assert 'data-testid="collect-start-button"' in client.get("/").text
