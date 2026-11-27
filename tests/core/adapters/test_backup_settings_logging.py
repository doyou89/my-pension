"""백업 (CNFR-REL-02 · 03), 설정 마스킹 (CNFR-SEC-05), 로그 가림 · 회전 (CNFR-LOG-01 · 03)."""

from __future__ import annotations

import logging
import sqlite3

from pension_manager.core.adapters.backup import BackupManager
from pension_manager.core.adapters.logging_setup import MaskingFilter, mask_text, setup_logging
from pension_manager.core.adapters.settings import HOST, Settings


def test_daily_backup_once_and_keeps_7(db, clock, tmp_path):
    mgr = BackupManager(db.path, tmp_path / "backup", clock)
    first = mgr.run_daily()
    assert first is not None and first.name == "pension-20261126.db"
    assert mgr.run_daily() is None  # 오늘 백업 있음
    conn = sqlite3.connect(first)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("SELECT COUNT(*) FROM asset_class").fetchone()[0] == 8
    conn.close()
    for _ in range(9):
        clock.advance(days=1)
        mgr.run_daily()
    assert len(mgr.backups()) == 7
    assert mgr.latest_backup_date() == "2026-12-05"


def test_backup_skips_missing_db_and_survives_error(tmp_path, clock):
    assert BackupManager(tmp_path / "none.db", tmp_path / "b", clock).run_daily() is None
    assert BackupManager(tmp_path / "none.db", tmp_path / "b", clock).latest_backup_date() is None
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"x" * 4096)
    assert BackupManager(broken, tmp_path / "b2", clock).run_daily() is None
    assert not list((tmp_path / "b2").glob("*.tmp"))


def test_settings_defaults_and_secret_masking(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # .env 영향 제거
    for name in (
        "GEMINI_API_KEY",
        "ANTHROPIC_API_KEY",
        "PM_LLM_PROVIDER",
        "PM_LLM_MODEL",
        "PM_DATA_GO_KR_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "gm-test-456")
    s = Settings()
    assert s.llm_provider == "gemini" and s.resolved_llm_model() == "gemini-4-hydrogen"
    assert HOST == "127.0.0.1" and s.port == 8765 and s.recommend_timeout_s == 180
    assert s.db_path.name == "pension.db" and s.backup_dir.name == "backup" and s.log_dir.name == "logs"
    assert "gm-test-456" not in repr(s) and "gm-test-456" not in str(s.llm_api_key())
    assert s.has_api_key() and s.secret_values() == ["gm-test-456"]
    # 제공자를 claude 로 바꾸면 Claude 키만 봄. 로그 가림은 설정된 키 전부
    monkeypatch.setenv("PM_LLM_PROVIDER", "claude")
    assert not Settings().has_api_key()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-123")
    c = Settings()
    assert c.has_api_key() and c.llm_api_key().get_secret_value() == "sk-ant-test-123"
    assert c.resolved_llm_model() == "claude-opus-5-5" and "sk-ant-test-123" not in repr(c)
    assert sorted(c.secret_values()) == ["gm-test-456", "sk-ant-test-123"]
    monkeypatch.setenv("PM_LLM_MODEL", "claude-haiku-5-5")
    assert Settings().resolved_llm_model() == "claude-haiku-5-5"
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert not Settings().has_api_key()


def test_mask_text():
    """CNFR-LOG-03: 비밀 값 · 계좌번호 (끝 2자리 외) 가림."""
    out = mask_text("key=sk-1 acct 1234567890-28 amount 1,000", ["sk-1"])
    assert out == "key=***** acct **********-28 amount 1,000"


def test_logging_masks_messages_and_exceptions(tmp_path):
    logger = setup_logging(tmp_path / "logs", secrets=["SECRET-KEY"])
    logger.info("계좌 %s 키 %s", "1234567890-28", "SECRET-KEY")
    try:
        raise RuntimeError("boom SECRET-KEY")
    except RuntimeError:
        logger.exception("실패")
    for h in logger.handlers:
        h.flush()
    text = (tmp_path / "logs" / "pension-manager.log").read_text("utf-8")
    assert "SECRET-KEY" not in text and "1234567890" not in text
    assert "**********-28" in text and "boom *****" in text
    assert len(logger.handlers) == 2
    setup_logging(tmp_path / "logs")  # 다시 불러도 핸들러가 쌓이지 않음
    assert len(logging.getLogger("pension_manager").handlers) == 2
    file_handler = logging.getLogger("pension_manager").handlers[1]
    assert file_handler.backupCount == 14
    setup_logging(None)


def test_masking_filter_passthrough():
    f = MaskingFilter()
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, "plain %s", ("text",), None)
    assert f.filter(rec) and rec.getMessage() == "plain text"


def test_logging_without_dir_falls_back_to_console(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    logger = setup_logging(blocker / "logs")
    assert len(logger.handlers) == 1
    setup_logging(None)


def test_settings_catalog_key_masked_with_encoded_form(monkeypatch, tmp_path):
    """RNP-12: 공공데이터포털 인증키는 주소에 들어가므로 주소 인코딩 모양도 가림 목록에."""
    monkeypatch.chdir(tmp_path)
    for name in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PM_DATA_GO_KR_KEY", "abc+def/ghi==")
    s = Settings()
    assert s.catalog_key() == "abc+def/ghi==" and "abc+def" not in repr(s)
    assert s.secret_values() == ["abc+def/ghi==", "abc%2Bdef%2Fghi%3D%3D"]
    monkeypatch.setenv("PM_DATA_GO_KR_KEY", "")
    assert Settings().catalog_key() is None
