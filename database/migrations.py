from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from database.db import get_engine
from database.models import SentEmail


def migrate_legacy_sent_emails(engine: Engine | None = None) -> int:
    engine = engine or get_engine()
    inspector = inspect(engine)
    if "emails" not in inspector.get_table_names():
        return 0

    columns = {column["name"] for column in inspector.get_columns("emails")}
    required = {"id", "recipients", "subject", "body_text", "sent_at", "direction", "status"}
    if not required.issubset(columns):
        return 0

    selected = ["id", "recipients", "subject", "body_text", "sent_at"]
    demo_filter = " AND is_demo = 0" if "is_demo" in columns else ""
    statement = text(
        "SELECT "
        + ", ".join(selected)
        + " FROM emails WHERE direction = 'sent' AND status = 'sent'"
        + demo_filter
    )
    with engine.connect() as connection:
        rows = connection.execute(statement).mappings().all()

    migrated = 0
    with Session(engine, expire_on_commit=False) as session:
        for row in rows:
            if session.get(SentEmail, row["id"]) is not None:
                continue
            recipients = row["recipients"]
            if isinstance(recipients, str):
                try:
                    recipients = json.loads(recipients)
                except json.JSONDecodeError:
                    recipients = [recipients]
            if not isinstance(recipients, list):
                recipients = []
            recipient = ", ".join(str(value) for value in recipients if value)
            if not recipient:
                continue
            sent_at = row["sent_at"]
            if isinstance(sent_at, str):
                try:
                    sent_at = datetime.fromisoformat(sent_at)
                except ValueError:
                    sent_at = None
            session.add(
                SentEmail(
                    id=row["id"],
                    recipient=recipient,
                    subject=row["subject"] or "",
                    body=row["body_text"] or "",
                    sent_at=sent_at,
                    status="sent",
                    is_demo=False,
                )
            )
            migrated += 1
        session.commit()
    return migrated
