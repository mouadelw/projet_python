"""Fixtures de base isolée pour les tests MailFlow."""

from __future__ import annotations

import pytest

from config import config
from database.db import init_db, remove_session
from services.email_archiver import ensure_default_categories
from services.settings_service import set_settings


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Chaque test utilise sa propre base SQLite temporaire."""
    for key in (
        "SMTP_USERNAME",
        "SMTP_PASSWORD",
        "IMAP_USERNAME",
        "IMAP_PASSWORD",
    ):
        monkeypatch.setenv(key, "")
    database_path = tmp_path / "mailflow-test.db"
    init_db(f"sqlite:///{database_path.as_posix()}")
    ensure_default_categories()
    yield
    remove_session()
    init_db(config.DATABASE_URL)
    remove_session()
