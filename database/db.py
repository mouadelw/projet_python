from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from config import config
from database.models import Base

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def init_db(url: str | None = None) -> Engine:
    global _engine, _session_factory
    database_url = url or config.DATABASE_URL
    parsed_url = make_url(database_url)
    if parsed_url.drivername.startswith("sqlite") and parsed_url.database not in {None, "", ":memory:"}:
        Path(parsed_url.database).parent.mkdir(parents=True, exist_ok=True)
    if _engine is not None:
        _engine.dispose()
    engine_options = {}
    if parsed_url.drivername.startswith("sqlite"):
        engine_options["connect_args"] = {"check_same_thread": False}
        if parsed_url.database in {None, "", ":memory:"}:
            engine_options["poolclass"] = StaticPool
    _engine = create_engine(database_url, future=True, **engine_options)
    _session_factory = sessionmaker(bind=_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        return init_db()
    return _engine


def get_session() -> Session:
    if _session_factory is None:
        init_db()
    return _session_factory()


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
