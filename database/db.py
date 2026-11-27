"""Initialisation SQLAlchemy / SQLite.

Le module expose une session *scoped* (une session par thread), ce qui est
nécessaire car le planificateur APScheduler exécute les synchronisations dans
un thread séparé des callbacks Dash.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, scoped_session, sessionmaker

from config import config
from database.models import Base

_engine: Engine | None = None
_Session = scoped_session(sessionmaker(expire_on_commit=False, autoflush=False))


def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


def init_db(url: str | None = None, echo: bool = False) -> Engine:
    """Crée le moteur et toutes les tables. Idempotent."""
    global _engine
    url = url or config.DATABASE_URL
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False, "timeout": 30}

    if _engine is not None:
        _Session.remove()
        _engine.dispose()

    _engine = create_engine(url, echo=echo, future=True, connect_args=connect_args)
    if url.startswith("sqlite"):
        event.listen(_engine, "connect", _sqlite_pragmas)

    _Session.configure(bind=_engine)
    Base.metadata.create_all(_engine)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        return init_db()
    return _engine


def get_session() -> Session:
    if _engine is None:
        init_db()
    return _Session()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Session transactionnelle avec commit / rollback automatique."""
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        _Session.remove()


def remove_session() -> None:
    _Session.remove()


def reset_database() -> None:
    """Supprime puis recrée toutes les tables (mode démonstration uniquement)."""
    engine = get_engine()
    _Session.remove()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def database_is_empty() -> bool:
    from database.models import Email

    session = get_session()
    try:
        return session.query(Email.id).first() is None
    finally:
        _Session.remove()
