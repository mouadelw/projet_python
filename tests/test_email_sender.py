import smtplib

from database.db import get_session
from database.models import SentEmail
from services import email_sender


class AcceptedSMTP:
    def __init__(self):
        self.message = None

    def ehlo(self):
        return 250, b"ok"

    def starttls(self, context):
        return 220, b"ready"

    def login(self, username, password):
        return 235, b"authenticated"

    def send_message(self, message):
        self.message = message
        return {}

    def quit(self):
        return 221, b"bye"


def test_invalid_recipient_is_rejected_before_smtp(monkeypatch):
    monkeypatch.setattr(
        email_sender.smtplib,
        "SMTP",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("SMTP must not be used")),
    )

    result = email_sender.send_email("not-an-address", "Hello", "Message")

    assert not result.success
    assert "recipient" in result.message.lower()


def test_smtp_acceptance_saves_real_email_and_attachment(monkeypatch):
    client = AcceptedSMTP()
    monkeypatch.setattr(email_sender, "get_smtp_settings", lambda: {
        "host": "smtp.gmail.com",
        "port": 587,
        "username": "sender@gmail.com",
        "password": "test-app-password",
        "use_tls": True,
        "use_ssl": False,
    })
    monkeypatch.setattr(email_sender.smtplib, "SMTP", lambda *_args, **_kwargs: client)

    result = email_sender.send_email(
        "recipient@example.test",
        "Hello",
        "Message body",
        {"filename": "notes.txt", "content_type": "text/plain", "data": b"notes"},
    )

    assert result.success
    assert client.message["To"] == "recipient@example.test"
    assert any(part.get_filename() == "notes.txt" for part in client.message.walk())
    session = get_session()
    try:
        saved = session.query(SentEmail).one()
        assert saved.recipient == "recipient@example.test"
        assert saved.subject == "Hello"
        assert saved.body == "Message body"
        assert saved.sent_at is not None
        assert saved.status == "sent"
        assert saved.is_demo is False
    finally:
        session.close()


def test_smtp_refusal_does_not_save_a_sent_email(monkeypatch):
    class RefusedSMTP(AcceptedSMTP):
        def send_message(self, _message):
            raise smtplib.SMTPRecipientsRefused(
                {"recipient@example.test": (550, b"refused")}
            )

    monkeypatch.setattr(email_sender, "get_smtp_settings", lambda: {
        "host": "smtp.gmail.com",
        "port": 587,
        "username": "sender@gmail.com",
        "password": "test-app-password",
        "use_tls": True,
        "use_ssl": False,
    })
    monkeypatch.setattr(email_sender.smtplib, "SMTP", lambda *_args, **_kwargs: RefusedSMTP())

    result = email_sender.send_email("recipient@example.test", "Hello", "Message")

    assert not result.success
    session = get_session()
    try:
        assert session.query(SentEmail).count() == 0
    finally:
        session.close()


def test_missing_gmail_credentials_never_attempt_smtp(monkeypatch):
    monkeypatch.setattr(email_sender, "get_smtp_settings", lambda: {
        "host": "smtp.gmail.com",
        "port": 587,
        "username": "",
        "password": "",
        "use_tls": True,
        "use_ssl": False,
    })
    monkeypatch.setattr(
        email_sender.smtplib,
        "SMTP",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("SMTP must not be used")),
    )

    result = email_sender.send_email("recipient@example.test", "Hello", "Message")

    assert not result.success
    assert "configuration" in result.message.lower()
