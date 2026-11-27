"""공용 픽스처 — 임시 폴더 SQLite (스키마 적용), 고정 시계."""

from __future__ import annotations

import pytest

from pension_manager.core.adapters.db import Database
from pension_manager.core.adapters.schema import SchemaMigrator
from tests.fakes.clock import FixedClock


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "data" / "pension.db")
    migrator = SchemaMigrator(database)
    migrator.register_core()
    migrator.apply()
    return database


@pytest.fixture
def clock():
    return FixedClock()
