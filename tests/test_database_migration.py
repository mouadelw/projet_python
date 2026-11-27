import json

from sqlalchemy import text

from database.db import get_engine, get_session
from database.models import SentEmail
from database.migrations import migrate_legacy_sent_emails


def test_legacy_sent_records_are_copied_without_deleting_source_rows():
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE emails (id INTEGER PRIMARY KEY, recipients TEXT, "
                "subject TEXT, body_text TEXT, sent_at TEXT, direction TEXT, "
                "status TEXT, is_demo BOOLEAN)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO emails VALUES "
                "(11, :recipients, 'Legacy real', 'Body', '2026-01-02 10:00:00', "
                "'sent', 'sent', 0), "
                "(12, :recipients, 'Legacy demo', 'Fake', '2026-01-02 10:00:00', "
                "'sent', 'sent', 1)"
            ),
            {"recipients": json.dumps(["old@example.test"])},
        )

    assert migrate_legacy_sent_emails(engine) == 1
    assert migrate_legacy_sent_emails(engine) == 0
    session = get_session()
    try:
        saved = session.query(SentEmail).one()
        assert saved.id == 11
        assert saved.recipient == "old@example.test"
        assert saved.is_demo is False
        assert session.execute(text("SELECT count(*) FROM emails")).scalar_one() == 2
    finally:
        session.close()
