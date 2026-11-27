"""Couche base de données de MailFlow."""

from database.db import (
    database_is_empty,
    get_engine,
    get_session,
    init_db,
    remove_session,
    reset_database,
    session_scope,
)
from database.models import (
    AlertEvent,
    AlertRule,
    AutomationRun,
    Base,
    Email,
    EmailAccount,
    EmailCategory,
    EmailLog,
    FilterRule,
    Setting,
)

__all__ = [
    "AlertEvent",
    "AlertRule",
    "AutomationRun",
    "Base",
    "Email",
    "EmailAccount",
    "EmailCategory",
    "EmailLog",
    "FilterRule",
    "Setting",
    "database_is_empty",
    "get_engine",
    "get_session",
    "init_db",
    "remove_session",
    "reset_database",
    "session_scope",
]
