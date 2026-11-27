from __future__ import annotations

import mimetypes
import re
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from sqlalchemy.exc import SQLAlchemyError

from config import config
from database.db import session_scope
from database.models import SentEmail

_EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


@dataclass(frozen=True)
class SendResult:
    success: bool
    message: str
    record_saved: bool = False


def get_smtp_settings() -> dict:
    return {
        "host": config.SMTP_HOST,
        "port": config.SMTP_PORT,
        "username": config.SMTP_USERNAME,
        "password": config.SMTP_PASSWORD,
        "use_tls": config.SMTP_USE_TLS,
        "use_ssl": config.SMTP_USE_SSL,
    }


def _valid_email(value: str) -> bool:
    return len(value) <= 254 and bool(_EMAIL_PATTERN.fullmatch(value))


def _attachment_details(attachment: dict) -> tuple[str, str, bytes]:
    if not isinstance(attachment, dict):
        raise ValueError("Attachment data is invalid.")
    filename = str(attachment.get("filename") or "").replace("\\", "/").split("/")[-1].strip()
    content_type = str(attachment.get("content_type") or "").split(";", 1)[0].strip()
    data = attachment.get("data")
    if not filename or len(filename) > 255 or any(char in filename for char in "\r\n"):
        raise ValueError("Attachment filename is invalid.")
    if not isinstance(data, bytes):
        raise ValueError("Attachment data is invalid.")
    if len(data) > config.MAX_ATTACHMENT_BYTES:
        raise ValueError("Attachment exceeds the configured size limit.")
    if "/" not in content_type or any(char in content_type for char in "\r\n"):
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return filename, content_type, data


def _build_message(
    recipient: str,
    subject: str,
    body: str,
    attachment: dict | None,
    sender: str,
) -> EmailMessage:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    if attachment is not None:
        filename, content_type, data = _attachment_details(attachment)
        maintype, subtype = content_type.split("/", 1)
        message.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return message


def _connect(settings: dict):
    context = ssl.create_default_context()
    if settings["use_ssl"]:
        return smtplib.SMTP_SSL(
            settings["host"],
            settings["port"],
            timeout=20,
            context=context,
        )
    client = smtplib.SMTP(settings["host"], settings["port"], timeout=20)
    if settings["use_tls"]:
        client.ehlo()
        client.starttls(context=context)
        client.ehlo()
    return client


def send_email(
    recipient: str,
    subject: str,
    body: str,
    attachment: dict | None = None,
) -> SendResult:
    recipient = recipient.strip() if isinstance(recipient, str) else ""
    subject = subject if isinstance(subject, str) else ""
    body = body if isinstance(body, str) else ""
    if not _valid_email(recipient):
        return SendResult(False, "Enter a valid recipient email address.")
    if not subject.strip() or any(char in subject for char in "\r\n"):
        return SendResult(False, "Enter a subject without line breaks.")
    if not body.strip():
        return SendResult(False, "Enter an email message.")
    if attachment is not None:
        try:
            _attachment_details(attachment)
        except ValueError as exc:
            return SendResult(False, str(exc))

    settings = get_smtp_settings()
    username = str(settings["username"] or "").strip()
    password = str(settings["password"] or "")
    if not username or not password or not _valid_email(username):
        return SendResult(False, "Gmail SMTP configuration is missing. Set SMTP_USERNAME and SMTP_PASSWORD.")
    try:
        message = _build_message(recipient, subject, body, attachment, username)
    except (TypeError, ValueError):
        return SendResult(False, "The email or attachment could not be prepared.")

    client = None
    try:
        client = _connect(settings)
        client.login(username, password)
        refused = client.send_message(message)
        if refused:
            return SendResult(False, "Gmail refused the recipient. Check the email address and try again.")
    except smtplib.SMTPAuthenticationError:
        return SendResult(False, "Gmail authentication failed. Check the app password in your local configuration.")
    except smtplib.SMTPRecipientsRefused:
        return SendResult(False, "Gmail refused the recipient. Check the email address and try again.")
    except (smtplib.SMTPException, OSError, ssl.SSLError):
        return SendResult(False, "Could not send through Gmail SMTP. Check the connection and settings.")
    finally:
        if client is not None:
            try:
                client.quit()
            except (smtplib.SMTPException, OSError):
                try:
                    client.close()
                except OSError:
                    pass

    try:
        with session_scope() as session:
            session.add(
                SentEmail(
                    recipient=recipient,
                    subject=subject,
                    body=body,
                    sent_at=datetime.now(),
                    status="sent",
                    is_demo=False,
                )
            )
    except SQLAlchemyError:
        return SendResult(
            True,
            "Gmail accepted the email, but MailFlow could not save its history record.",
            False,
        )
    return SendResult(True, "Gmail accepted the email for sending.", True)
