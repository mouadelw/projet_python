from __future__ import annotations

import os

os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest

from config import config
from database.db import init_db


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    database_path = tmp_path / "mailflow-test.db"
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{database_path.as_posix()}")
    engine = init_db(config.DATABASE_URL)
    yield
    engine.dispose()
