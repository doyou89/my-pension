"""화면 테스트 픽스처 — 임시 data 폴더로 실제 앱 조립 (create_app) + TestClient."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pension_manager.app import create_app
from pension_manager.core.adapters.settings import Settings
from tests.fakes.clock import FixedClock

BASE = "http://127.0.0.1:8765"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return Settings(data_dir=tmp_path / "data", open_browser=False)


@pytest.fixture
def app(settings):
    return create_app(settings, FixedClock())


@pytest.fixture
def client(app):
    with TestClient(app, base_url=BASE, headers={"Origin": BASE}, raise_server_exceptions=False) as c:
        yield c


def manual_form(rows: list[dict], cash: str) -> dict[str, list[str] | str]:
    """같은 이름의 칸이 행마다 반복되는 폼 (httpx 는 dict 의 list 값을 반복 칸으로 보냄)."""
    fields = ("code", "name", "kind", "quantity", "avg_price", "price", "eval_amount", "cost_amount")
    data: dict[str, list[str] | str] = {f: [row.get(f, "") for row in rows] for f in fields}
    data["cash"] = cash
    return data


EXAMPLE1 = [
    {
        "code": "ETFA",
        "name": "ETF A",
        "kind": "ETF",
        "quantity": "100",
        "avg_price": "45,000",
        "price": "50,000",
    },
    {
        "code": "KRB",
        "name": "국채 B",
        "kind": "채권",
        "quantity": "40",
        "eval_amount": "4000000",
        "cost_amount": "4000000",
    },
]
