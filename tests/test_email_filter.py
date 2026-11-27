from datetime import datetime

from database.db import session_scope
from database.models import Email
from services import email_archiver, email_filter


def test_multiple_filter_conditions_match_case_insensitively():
    sample = {
        "sender": "billing@example.com",
        "recipients": ["me@example.com"],
        "subject": "URGENT invoice for January",
        "body_text": "Please review the attached invoice.",
        "is_read": False,
        "has_attachment": True,
        "attachments": [{"filename": "invoice.PDF"}],
        "received_at": datetime(2026, 1, 15, 9, 0),
    }
    conditions = [
        {"field": "sender", "operator": "contains", "value": "BILLING"},
        {"field": "subject", "operator": "contains", "value": "invoice"},
        {"field": "unread", "operator": "is_true", "value": ""},
        {"field": "attachment_ext", "operator": "has_extension", "value": "pdf"},
        {"field": "date", "operator": "after", "value": "2026-01-01"},
    ]

    assert email_filter.conditions_match(sample, conditions)
    assert not email_filter.conditions_match(sample, conditions + [{"field": "body", "operator": "contains", "value": "missing"}])


def test_regex_validation_and_search_are_bounded():
    assert email_filter.validate_regex(r"invoice\s+\d+")[0]
    assert not email_filter.validate_regex("(")[0]
    assert not email_filter.regex_search("x" * (email_filter.MAX_REGEX_LENGTH + 1), "anything")
    assert email_filter.regex_search("urgent", "URGENT message")


def test_archive_and_restore_update_local_metadata_without_remote_delete():
    with session_scope() as session:
        email = Email(
            message_id="<archive-test@example.com>",
            sender="sender@example.com",
            subject="Archive me",
            direction="received",
            status="received",
            received_at=datetime.now(),
            is_demo=True,
            category="Autre",
        )
        session.add(email)
        session.flush()
        email_id = email.id

    archived = email_archiver.archive_email(email_id)
    assert archived["success"]
    record = email_archiver.list_archived(search="Archive me")
    assert record["total"] == 1
    assert record["items"][0]["is_archived"] is True

    restored = email_archiver.restore_email(email_id)
    assert restored["success"]
    assert email_archiver.list_archived()["total"] == 0
