from datetime import datetime
from email.message import EmailMessage

from database.db import get_session
from database.models import Email
from services import email_receiver, settings_service
from services.settings_service import IMAPConfig


class FakeIMAP:
    def __init__(self, raw_message):
        self.raw_message = raw_message
        self.commands = []

    def login(self, *_args):
        return "OK", []

    def select(self, *_args, **_kwargs):
        return "OK", [b"1"]

    def uid(self, command, *args):
        self.commands.append((command, args))
        if command == "SEARCH":
            return "OK", [b"42"]
        if command == "FETCH":
            return "OK", [(b"42 (FLAGS (\\Seen))", self.raw_message)]
        if command == "COPY":
            return "OK", [b"COPY completed"]
        raise AssertionError(f"Unexpected IMAP command: {command}")

    def logout(self):
        return "BYE", []


def _raw_email():
    message = EmailMessage()
    message["From"] = "Sender <sender@example.com>"
    message["To"] = "me@example.com"
    message["Subject"] = "IMAP import"
    message["Date"] = datetime.now().astimezone().strftime("%a, %d %b %Y %H:%M:%S %z")
    message["Message-ID"] = "<imap-test@example.com>"
    message.set_content("Retrieved from fake IMAP")
    return message.as_bytes()


def test_sync_inbox_parses_and_persists_fetched_message(monkeypatch):
    settings_service.set_settings(
        {
            "imap_username": "me@example.com",
            "imap_password": "test-secret",
        }
    )
    fake = FakeIMAP(_raw_email())
    monkeypatch.setattr(email_receiver, "_connect", lambda _config: fake)

    result = email_receiver.sync_inbox(max_messages=5)

    assert result["success"] and result["fetched"] == 1
    second_result = email_receiver.sync_inbox(max_messages=5)
    assert second_result["success"] and second_result["fetched"] == 0
    assert sum(command == "FETCH" and "BODY.PEEK" in str(args) for command, args in fake.commands) == 1
    session = get_session()
    try:
        imported = session.query(Email).filter_by(message_id="<imap-test@example.com>").one()
        assert imported.sender == "sender@example.com"
        assert imported.is_read is True
        assert imported.imap_uid == "42"
    finally:
        session.close()


def test_imap_archive_uses_copy_without_delete(monkeypatch):
    fake = FakeIMAP(b"")
    monkeypatch.setattr(email_receiver, "_connect", lambda _config: fake)
    config = IMAPConfig("imap.example.com", 993, "me@example.com", "secret", True)

    success, message = email_receiver.copy_to_archive_folder(config, "42")

    assert success
    assert [command for command, _ in fake.commands] == ["COPY"]
