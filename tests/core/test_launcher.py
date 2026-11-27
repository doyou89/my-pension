"""실행기 · 조립 — US-06-AC1 (127.0.0.1), CNFR-USE-01 · 02, CNFR-PERF-03, NP-03 (DB 손상)."""

from __future__ import annotations

import socket
import time

from fastapi.testclient import TestClient

from pension_manager import app as app_module
from pension_manager.app import create_app, find_port, main
from pension_manager.core.adapters.settings import HOST, Settings
from tests.fakes.clock import FixedClock

BASE = "http://127.0.0.1:8765"


def test_us06_ac1_binds_loopback_only(monkeypatch, tmp_path):
    """US-06-AC1: 서버는 127.0.0.1 에만 바인딩, 브라우저는 그 주소로 열림."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PM_DATA_DIR", str(tmp_path / "data"))
    calls = {}

    def fake_run(app, host, port, **kw):
        calls.update(host=host, port=port)

    opened = []
    monkeypatch.setattr("uvicorn.run", fake_run)
    monkeypatch.setattr(
        app_module.threading,
        "Timer",
        lambda delay, fn, args: type("T", (), {"start": lambda self: opened.append(args[0])})(),
    )
    main([])
    assert HOST == "127.0.0.1" and calls["host"] == "127.0.0.1"
    assert opened == [f"http://127.0.0.1:{calls['port']}/"]


def test_help_flag(capsys):
    main(["--help"])
    assert "사용법" in capsys.readouterr().out


def test_find_port_falls_back_when_busy():
    """NP-18 · CNFR-USE-02."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as busy:
        busy.bind((HOST, 0))
        busy.listen()
        taken = busy.getsockname()[1]
        other = find_port(taken)
        assert other != taken and other > 0
    free = find_port(0)
    assert free > 0


def test_startup_creates_schema_backup_and_cleans_jobs(tmp_path, monkeypatch):
    """NP-03: 스키마 → 백업 (두 번째 시작부터 DB 가 있으므로 생성) → 작업 정리, 5초 이내 (CNFR-PERF-03)."""
    monkeypatch.chdir(tmp_path)
    settings = Settings(data_dir=tmp_path / "data", open_browser=False)
    start = time.perf_counter()
    create_app(settings, FixedClock())
    assert time.perf_counter() - start < 5
    assert settings.db_path.exists()
    create_app(settings, FixedClock())
    assert (settings.backup_dir / "pension-20261126.db").exists()
    assert (settings.log_dir / "pension-manager.log").exists()


def test_corrupt_db_shows_guide_and_skips_backup(tmp_path, monkeypatch):
    """Q3 A (NFR Design): 손상 DB → 안내 화면만, 백업 안 함."""
    monkeypatch.chdir(tmp_path)
    settings = Settings(data_dir=tmp_path / "data", open_browser=False)
    settings.data_dir.mkdir(parents=True)
    settings.db_path.write_bytes(b"broken" * 1000)
    app = create_app(settings, FixedClock())
    with TestClient(app, base_url=BASE, headers={"Origin": BASE}) as c:
        r = c.get("/")
        assert r.status_code == 503 and "DB 파일이 손상되었습니다" in r.text and "최근 백업: 없음" in r.text
        assert c.post("/snapshot/manual").status_code == 503
    assert not settings.backup_dir.exists()
