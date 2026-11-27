import smtplib

from services import email_receiver, email_sender, settings_service


def test_gmail_endpoints_and_tls_settings_are_fixed(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("IMAP_HOST", "imap.example.com")
    settings_service.set_settings(
        {"smtp_username": "student@gmail.com", "imap_username": "student@gmail.com"}
    )

    smtp = settings_service.get_smtp_config()
    imap = settings_service.get_imap_config()

    assert (smtp.host, smtp.port, smtp.use_tls, smtp.use_ssl) == (
        "smtp.gmail.com", 587, True, False
    )
    assert (imap.host, imap.port, imap.use_ssl) == ("imap.gmail.com", 993, True)
    assert smtp.username == imap.username == "student@gmail.com"


def test_smtp_connection_runs_ehlo_starttls_ehlo(monkeypatch):
    events = []

    class FakeSMTP:
        def ehlo(self):
            events.append("ehlo")

        def starttls(self, context):
            events.append(("starttls", context.check_hostname, context.verify_mode))

    monkeypatch.setattr(smtplib, "SMTP", lambda host, port, timeout: (events.append((host, port, timeout)) or FakeSMTP()))
    smtp = settings_service.SMTPConfig(
        "smtp.gmail.com", 587, "student@gmail.com", "test-app-password", True, False, "student@gmail.com"
    )

    email_sender._smtp_connection(smtp)

    assert events[0][:2] == ("smtp.gmail.com", 587)
    assert [event for event in events if event == "ehlo"] == ["ehlo", "ehlo"]
    tls_event = next(event for event in events if isinstance(event, tuple) and event[0] == "starttls")
    assert tls_event == ("starttls", True, 2)


def test_imap_connection_uses_gmail_ssl_endpoint(monkeypatch):
    calls = []

    class FakeIMAP:
        pass

    monkeypatch.setattr(
        email_receiver.imaplib,
        "IMAP4_SSL",
        lambda host, port, timeout: (calls.append((host, port, timeout)) or FakeIMAP()),
    )
    config = settings_service.IMAPConfig("imap.gmail.com", 993, "student@gmail.com", "secret", True)

    assert isinstance(email_receiver._connect(config), FakeIMAP)
    assert calls == [("imap.gmail.com", 993, 25)]
