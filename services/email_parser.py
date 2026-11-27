"""Parsing robuste des emails MIME (en-têtes, corps, pièces jointes)."""

from __future__ import annotations

import mimetypes
import re
import uuid
from dataclasses import dataclass, field
from email import message_from_bytes, policy
from email.header import decode_header, make_header
from email.message import Message
from email.utils import getaddresses, parsedate_to_datetime
from pathlib import Path

from config import BASE_DIR, config
from utils.dates import to_local_naive
from utils.sanitizer import html_to_text, make_snippet, sanitize_html, text_to_html
from utils.validation import safe_filename, sanitize_subject


@dataclass
class ParsedAttachment:
    filename: str
    content_type: str
    size: int
    stored_path: str = ""
    data: bytes | None = field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "filename": self.filename,
            "content_type": self.content_type,
            "size": self.size,
            "stored_path": self.stored_path,
        }


@dataclass
class ParsedEmail:
    message_id: str
    sender: str
    sender_name: str
    recipients: list[str]
    cc: list[str]
    subject: str
    date: object
    body_text: str
    body_html: str
    snippet: str
    attachments: list[ParsedAttachment] = field(default_factory=list)

    @property
    def has_attachment(self) -> bool:
        return bool(self.attachments)

    def attachment_dicts(self) -> list[dict]:
        return [a.to_dict() for a in self.attachments]


def _decode_header(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(str(value))))
    except (UnicodeDecodeError, LookupError, ValueError):
        return str(value)


def _decode_payload(part: Message, payload: bytes) -> str:
    charsets = []
    if part.get_content_charset():
        charsets.append(part.get_content_charset())
    charsets.extend(["utf-8", "latin-1"])
    for charset in charsets:
        try:
            return payload.decode(charset, errors="strict")
        except (UnicodeDecodeError, LookupError):
            continue
    return payload.decode("utf-8", errors="replace")


def _addresses(header_value: str | None) -> list[tuple[str, str]]:
    if not header_value:
        return []
    try:
        pairs = getaddresses([str(header_value)])
    except Exception:
        return []
    result: list[tuple[str, str]] = []
    seen = set()
    for name, address in pairs:
        name = _decode_header(name).strip()
        address = (address or "").strip().lower()
        if not address or address in seen:
            continue
        seen.add(address)
        result.append((name, address))
    return result


def _iter_body_parts(message: Message):
    if message.is_multipart():
        for part in message.walk():
            if part.is_multipart():
                continue
            yield part
    else:
        yield message


def _is_attachment(part: Message) -> bool:
    disposition = (part.get_content_disposition() or "").lower()
    filename = part.get_filename()
    content_type = (part.get_content_type() or "").lower()
    if disposition == "attachment":
        return True
    if filename and not content_type.startswith("text/"):
        return True
    return False


def _save_attachment(part: Message, payload: bytes, content_type: str) -> ParsedAttachment:
    filename = safe_filename(_decode_header(part.get_filename()) or "piece-jointe")
    ext = Path(filename).suffix.lower()
    if not ext:
        guessed = mimetypes.guess_extension(content_type or "") or ".bin"
        filename += guessed
    stored_path = ""
    if len(payload) <= config.MAX_ATTACHMENT_BYTES:
        target_dir = Path(config.UPLOAD_DIR)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{uuid.uuid4().hex[:12]}_{filename}"
        try:
            target.write_bytes(payload)
            stored_path = str(target.relative_to(BASE_DIR))
        except OSError:
            stored_path = ""
    return ParsedAttachment(
        filename=filename,
        content_type=content_type or "application/octet-stream",
        size=len(payload),
        stored_path=stored_path,
    )


def parse_email(
    raw: bytes | str,
    save_attachments: bool = False,
    fallback_message_id: str | None = None,
) -> ParsedEmail:
    """Parse un message brut RFC 822 sans jamais exécuter son contenu."""
    if isinstance(raw, str):
        raw_bytes = raw.encode("utf-8", errors="replace")
    else:
        raw_bytes = raw

    try:
        message = message_from_bytes(raw_bytes, policy=policy.default)
    except Exception:
        message = message_from_bytes(raw_bytes, policy=policy.compat32)

    sender_name = ""
    sender = ""
    from_pairs = _addresses(message.get("From"))
    if from_pairs:
        sender_name, sender = from_pairs[0]

    recipients = [address for _, address in _addresses(message.get("To"))]
    cc = [address for _, address in _addresses(message.get("Cc"))]

    subject = sanitize_subject(_decode_header(message.get("Subject")))
    message_id = (message.get("Message-ID") or "").strip() or (fallback_message_id or "")

    try:
        date_header = message.get("Date")
        parsed_date = parsedate_to_datetime(str(date_header)) if date_header else None
        date = to_local_naive(parsed_date)
    except (TypeError, ValueError, OverflowError):
        date = None
    if date is None:
        from datetime import datetime

        date = datetime.now()

    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[ParsedAttachment] = []

    for part in _iter_body_parts(message):
        content_type = (part.get_content_type() or "").lower()
        if _is_attachment(part):
            payload = part.get_payload(decode=True)
            if payload is None:
                payload = b""
            if len(payload) > config.MAX_ATTACHMENT_BYTES:
                # On conserve la métadonnée mais on ne télécharge pas le contenu.
                attachments.append(
                    ParsedAttachment(
                        filename=safe_filename(_decode_header(part.get_filename()) or "piece-jointe"),
                        content_type=content_type,
                        size=len(payload),
                    )
                )
            elif save_attachments:
                attachments.append(_save_attachment(part, payload, content_type))
            else:
                attachments.append(
                    ParsedAttachment(
                        filename=safe_filename(_decode_header(part.get_filename()) or "piece-jointe"),
                        content_type=content_type,
                        size=len(payload),
                    )
                )
            continue

        if content_type not in {"text/plain", "text/html"}:
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        text = _decode_payload(part, payload)
        if not text.strip():
            continue
        if content_type == "text/plain":
            plain_parts.append(text)
        else:
            html_parts.append(text)

    body_text = "\n\n".join(p.strip() for p in plain_parts if p.strip()).strip()
    raw_html = "\n".join(html_parts).strip()
    body_html = sanitize_html(raw_html) if raw_html else ""

    if not body_text and raw_html:
        body_text = html_to_text(raw_html)
    if not body_html and body_text:
        body_html = text_to_html(body_text)
    if not body_text:
        body_text = "(Message vide)"

    return ParsedEmail(
        message_id=message_id,
        sender=sender,
        sender_name=sender_name,
        recipients=recipients,
        cc=cc,
        subject=subject,
        date=date,
        body_text=body_text,
        body_html=body_html,
        snippet=make_snippet(body_text),
        attachments=attachments,
    )


def parse_uploaded_eml(contents: bytes, save_attachments: bool = False) -> ParsedEmail:
    return parse_email(contents, save_attachments=save_attachments)
