from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime, timezone

from services.email_parser import parse_email
from utils.validation import is_valid_email, safe_filename


def test_parse_multipart_email_headers_bodies_and_attachment():
    message = EmailMessage()
    message["From"] = "Élodie Martin <elodie@example.com>"
    message["To"] = "user@example.com"
    message["Cc"] = "team@example.com"
    message["Subject"] = "=?utf-8?b?RmFjdHVyZSDigJMgSmFudmllcg==?="
    message["Date"] = format_datetime(datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc))
    message["Message-ID"] = "<fixture-1@example.com>"
    message.set_content("Bonjour, voici votre facture.")
    message.add_alternative(
        '<html><body><p>Bonjour <strong>client</strong>.</p><script>alert("x")</script></body></html>',
        subtype="html",
    )
    message.add_attachment(b"PDF test", maintype="application", subtype="pdf", filename="facture.pdf")

    parsed = parse_email(message.as_bytes())

    assert parsed.sender == "elodie@example.com"
    assert parsed.sender_name == "Élodie Martin"
    assert parsed.recipients == ["user@example.com"]
    assert parsed.cc == ["team@example.com"]
    assert parsed.subject == "Facture – Janvier"
    assert parsed.message_id == "<fixture-1@example.com>"
    assert "facture" in parsed.body_text.lower()
    assert "<script" not in parsed.body_html.lower()
    assert parsed.has_attachment
    assert parsed.attachments[0].filename == "facture.pdf"
    assert parsed.attachments[0].size == len(b"PDF test")


def test_parse_missing_date_and_message_id_uses_safe_fallbacks():
    parsed = parse_email(b"From: sender@example.com\nTo: me@example.com\nSubject: Hello\n\nBody", fallback_message_id="local-1")

    assert parsed.message_id == "local-1"
    assert parsed.date is not None
    assert parsed.body_text == "Body"


def test_email_validation_and_filename_sanitization():
    assert is_valid_email("student@example.edu")
    assert not is_valid_email("not-an-address")
    assert safe_filename("../../invoice.pdf") == "invoice.pdf"
