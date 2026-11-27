import smtplib

from database.db import get_session, session_scope
from database.models import Email, EmailLog
from services import email_sender, settings_service


class AcceptedSMTP:
    def __init__(self):
        self.payload = None

    def login(self, *_args):
        return None

    def send_message(self, message, **_kwargs):
        self.payload = message
        return {}

    def quit(self):
        return None


class RejectedSMTP(AcceptedSMTP):
    def send_message(self, *_args, **_kwargs):
        raise smtplib.SMTPRecipientsRefused({"person@example.com": (550, b"rejected")})


def _configure_real_smtp(monkeypatch, client):
    settings_service.set_settings(
        {
            "smtp_username": "sender@example.com",
            "smtp_password": "test-secret",
        }
    )
    monkeypatch.setattr(email_sender, "_smtp_connection", lambda _config: client)


def test_mime_message_supports_html_attachment_and_hides_bcc():
    message = email_sender.OutgoingMessage(
        to=["person@example.com"],
        cc=["copy@example.com"],
        bcc=["private@example.com"],
        subject="Hello",
        body="<p>Hello</p>",
        is_html=True,
        attachments=[email_sender.OutgoingAttachment("notes.txt", "text/plain", b"notes")],
    )

    mime = email_sender._build_mime(message, "sender@example.com")

    assert mime["To"] == "person@example.com"
    assert mime["Cc"] == "copy@example.com"
    assert mime["Bcc"] is None
    assert mime.is_multipart()
    assert any(part.get_filename() == "notes.txt" for part in mime.walk())


def test_invalid_cc_or_bcc_address_rejects_the_whole_send():
    result = email_sender.send_messages(
        [
            email_sender.OutgoingMessage(
                to=["person@example.com"],
                cc=["not-an-address"],
                subject="Invalid copy address",
                body="Body",
            )
        ]
    )

    assert not result.success
    assert "Adresse email invalide" in result.message


def test_smtp_acceptance_is_the_only_path_to_sent_status(monkeypatch):
    client = AcceptedSMTP()
    _configure_real_smtp(monkeypatch, client)
    message = email_sender.OutgoingMessage(
        to=["person@example.com"],
        subject="Accepted",
        body="Body",
        from_address="alternate@example.com",
    )

    result = email_sender.send_messages([message])

    assert result.success and result.sent_count == 1
    session = get_session()
    try:
        email = session.query(Email).filter_by(subject="Accepted").one()
        log = session.query(EmailLog).filter_by(email_id=email.id).one()
        assert email.status == "sent"
        assert log.status == "sent"
        assert email.sender == "alternate@example.com"
        assert "alternate@example.com" in client.payload["From"]
        assert client.payload["Message-ID"]
    finally:
        session.close()


def test_smtp_rejection_is_recorded_as_failed(monkeypatch):
    _configure_real_smtp(monkeypatch, RejectedSMTP())

    result = email_sender.send_single("person@example.com", "Rejected", "Body")

    assert not result.success and result.failed_count == 1
    session = get_session()
    try:
        assert session.query(Email).filter_by(subject="Rejected").count() == 0
        log = session.query(EmailLog).filter_by(subject="Rejected").one()
        assert log.email_id is None
        assert log.status == "failed"
        assert log.error_message
    finally:
        session.close()


def test_smtp_authentication_failure_records_each_attempt(monkeypatch):
    settings_service.set_settings(
        {
            "smtp_username": "sender@example.com",
            "smtp_password": "test-secret",
        }
    )

    def reject_auth(_config):
        raise smtplib.SMTPAuthenticationError(535, b"credentials rejected")

    monkeypatch.setattr(email_sender, "_smtp_connection", reject_auth)

    result = email_sender.send_single("person@example.com", "Auth failure", "Body")

    assert not result.success and result.failed_count == 1
    session = get_session()
    try:
        assert session.query(Email).filter_by(subject="Auth failure").count() == 0
        log = session.query(EmailLog).filter_by(subject="Auth failure").one()
        assert log.email_id is None
        assert log.status == "failed"
        assert "Authentification" in result.message
    finally:
        session.close()


def test_smtp_connection_failure_is_logged_without_creating_sent_email(monkeypatch):
    settings_service.set_settings(
        {"smtp_username": "sender@example.com", "smtp_password": "test-secret"}
    )

    def fail_connect(_config):
        raise OSError("network unavailable")

    monkeypatch.setattr(email_sender, "_smtp_connection", fail_connect)
    result = email_sender.send_single("person@example.com", "Connection failure", "Body")

    assert not result.success
    assert "OSError" in result.message
    session = get_session()
    try:
        assert session.query(Email).filter_by(subject="Connection failure").count() == 0
        log = session.query(EmailLog).filter_by(subject="Connection failure").one()
        assert log.status == "failed" and log.email_id is None
        assert "network unavailable" not in result.message
    finally:
        session.close()


def test_missing_smtp_credentials_never_fall_back_to_simulated_success():
    result = email_sender.send_single("person@example.com", "No credentials", "Body")

    assert not result.success
    assert result.sent_count == 0
    assert not hasattr(result, "demo")
    session = get_session()
    try:
        assert session.query(Email).filter_by(subject="No credentials").count() == 0
    finally:
        session.close()
