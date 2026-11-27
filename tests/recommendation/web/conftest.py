"""U3 화면 테스트 픽스처 — 실제 앱 조립 (create_app) 후 LLM · 공공데이터포털만 가짜로 바꿔 끼움.

외부 호출 없음.
"""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from pension_manager.app import create_app
from pension_manager.core.adapters.settings import Settings
from pension_manager.recommendation.domain.catalog import CatalogMeta
from tests.fakes.clock import FixedClock
from tests.fakes.data import T0
from tests.fakes.instruments import PRICE_DATE, FakeInstrumentSource, instruments
from tests.fakes.llm import FakeLlm, FakeTimer

BASE = "http://127.0.0.1:8765"
FORM = {"target_risk_pct": "60", "profile": "NEUTRAL", "min_count": "3", "max_count": "8"}


def make_settings(tmp_path, **kw) -> Settings:
    values = {"gemini_api_key": None, "anthropic_api_key": None, "data_go_kr_key": None} | kw
    return Settings(_env_file=None, data_dir=tmp_path / "data", open_browser=False, **values)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return make_settings(tmp_path)


@pytest.fixture
def app(settings):
    return create_app(settings, FixedClock())


@pytest.fixture
def client(app):
    with TestClient(app, base_url=BASE, headers={"Origin": BASE}, raise_server_exceptions=False) as c:
        yield c


def u3(app):
    return app.state.recommendation


def wire(
    app, llm: FakeLlm | None = None, *, key_set=True, source: FakeInstrumentSource | None = None, catalog=True
) -> FakeLlm:
    """가짜 LLM · 가짜 공공데이터포털로 바꾸고 (선택) 종목 목록을 채움."""
    services = u3(app)
    llm = llm or FakeLlm()
    llm.timer = llm.timer or FakeTimer()
    services.rec.llm = llm
    services.rec.key_set = key_set
    services.rec.timer = llm.timer
    services.catalog.source = source
    if catalog:
        services.catalog.repo.replace_all(instruments(), CatalogMeta(T0, T0, price_date=PRICE_DATE))
    return llm


def wait_job(client, job_id: str, timeout_s: float = 5.0) -> str:
    """작업이 끝날 때까지 상태 조각을 조회 (TestClient 의 이벤트 루프에서 작업이 돔)."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        text = client.get(f"/jobs/{job_id}").text
        if "hx-trigger" not in text:
            return text
        time.sleep(0.02)
    raise AssertionError("작업이 끝나지 않았습니다")


def start_recommendation(client, app, form=FORM) -> int:
    """추천 요청 → 끝날 때까지 기다림 → 기록 ID."""
    response = client.post("/recommend", data=form, follow_redirects=False)
    assert response.status_code == 303, response.text
    with u3(app).rec.jobs.repo.db.connection() as conn:
        job_id = conn.execute("SELECT id FROM job WHERE kind = 'RECOMMEND' ORDER BY rowid DESC").fetchone()[0]
    wait_job(client, job_id)
    record = u3(app).rec.record_by_job(job_id)
    assert record is not None
    return record.id
