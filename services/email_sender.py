"""Service d'envoi SMTP (smtplib) avec mode démonstration.

Aucun mot de passe n'est journalisé. Un email n'est marqué « envoyé » que si
le serveur SMTP a accepté le message (ou si le mode démo est explicitement
actif, auquel cas le statut est clairement identifié comme simulé).
"""

from __future__ import annotations

import mimetypes
import smtplib
import ssl
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path

from config import BASE_DIR, config
from database.db import session_scope
from database.models import Email, EmailLog
from services import settings_service
from utils.sanitizer import make_snippet
from utils.validation import (
    has_header_injection,
    invalid_recipients,
    is_valid_email,
    parse_recipients,
    safe_filename,
    sanitize_subject,
    validate_attachment,
)


@dataclass
class OutgoingAttachment:
    filename: str
    content_type: str
    data: bytes


@dataclass
class OutgoingMessage:
    to: list[str] | str
    subject: str
    body: str
    is_html: bool = False
    cc: list[str] | str = field(default_factory=list)
    bcc: list[str] | str = field(default_factory=list)
    attachments: list[OutgoingAttachment] = field(default_factory=list)
    category: str = "Autre"
    from_address: str = ""


@dataclass
class SendResult:
    success: bool
    message: str
    sent_count: int = 0
    failed_count: int = 0
    email_ids: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "message": self.message,
            "sent_count": self.sent_count,
            "failed_count": self.failed_count,
            "email_ids": self.email_ids,
            "errors": self.errors,
        }


def _validate_outgoing(msg: OutgoingMessage) -> tuple[bool, str]:
    invalid = invalid_recipients(msg.to) + invalid_recipients(msg.cc) + invalid_recipients(msg.bcc)
    if invalid:
        return False, f"Adresse email invalide : {', '.join(invalid[:5])}"
    to = parse_recipients(msg.to)
    cc = parse_recipients(msg.cc)
    bcc = parse_recipients(msg.bcc)
    if not to:
        return False, "Ajoutez au moins un destinataire valide."
    if len(to) + len(cc) + len(bcc) > config.MAX_RECIPIENTS_PER_SEND:
        return False, f"Maximum {config.MAX_RECIPIENTS_PER_SEND} destinataires par envoi."
    if not msg.subject.strip():
        return False, "Le sujet est obligatoire."
    if has_header_injection(msg.subject):
        return False, "Le sujet contient des caractères interdits."
    if not msg.body.strip():
        return False, "Le corps du message est vide."
    if msg.from_address and not is_valid_email(msg.from_address):
        return False, "L'adresse de l'expéditeur est invalide."
    for address in to + cc + bcc:
        if not is_valid_email(address):
            return False, f"Adresse email invalide : {address}"
    total_size = 0
    for attachment in msg.attachments:
        total_size += len(attachment.data)
        ok, error = validate_attachment(attachment.filename, len(attachment.data), total_size - len(attachment.data))
        if not ok:
            return False, error
    return True, ""


def _build_mime(
    msg: OutgoingMessage,
    from_address: str,
    from_name: str = "MailFlow",
    message_id: str | None = None,
) -> EmailMessage:
    mime = EmailMessage()
    mime["Subject"] = sanitize_subject(msg.subject)
    mime["From"] = formataddr((from_name, from_address))
    mime["To"] = ", ".join(parse_recipients(msg.to))
    cc = parse_recipients(msg.cc)
    if cc:
        mime["Cc"] = ", ".join(cc)
    mime["Date"] = formatdate(localtime=True)
    mime["Message-ID"] = message_id or make_msgid(domain="mailflow.local")
    mime["X-Mailer"] = "MailFlow/1.0"

    if msg.is_html:
        plain_fallback = "Ce message contient du HTML. Utilisez un client compatible."
        mime.set_content(plain_fallback)
        mime.add_alternative(msg.body, subtype="html")
    else:
        mime.set_content(msg.body)

    for attachment in msg.attachments:
        content_type = attachment.content_type or "application/octet-stream"
        maintype, _, subtype = content_type.partition("/")
        mime.add_attachment(
            attachment.data,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=safe_filename(attachment.filename),
        )
    return mime


def _persist_attachments(attachments: list[OutgoingAttachment]) -> list[dict]:
    metadata: list[dict] = []
    target_dir = Path(config.UPLOAD_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    for attachment in attachments:
        filename = safe_filename(attachment.filename)
        target = target_dir / f"{uuid.uuid4().hex[:12]}_{filename}"
        stored_path = ""
        try:
            target.write_bytes(attachment.data)
            stored_path = str(target.relative_to(BASE_DIR))
        except OSError:
            stored_path = ""
        metadata.append(
            {
                "filename": filename,
                "content_type": attachment.content_type,
                "size": len(attachment.data),
                "stored_path": stored_path,
            }
        )
    return metadata


def _rate_limit_exceeded(additional: int) -> bool:
    since = datetime.now() - timedelta(minutes=1)
    with session_scope() as session:
        recent = (
            session.query(EmailLog)
            .filter(EmailLog.sent_at >= since, EmailLog.status != "draft")
            .count()
        )
    return recent + additional > config.SEND_RATE_LIMIT_PER_MINUTE


def _smtp_connection(smtp_config: settings_service.SMTPConfig):
    if not smtp_config.configured:
        raise ValueError("Configuration Gmail SMTP incomplète ou invalide.")
    client = smtplib.SMTP("smtp.gmail.com", 587, timeout=20)
    try:
        client.ehlo()
        client.starttls(context=ssl.create_default_context())
        client.ehlo()
        return client
    except Exception:
        try:
            client.close()
        except Exception:
            pass
        raise


def test_smtp_connection(smtp_config: settings_service.SMTPConfig | None = None) -> tuple[bool, str]:
    smtp_config = smtp_config or settings_service.get_smtp_config()
    if not smtp_config.configured:
        return False, "Configuration Gmail SMTP incomplète : adresse et mot de passe d'application requis."
    client = None
    try:
        client = _smtp_connection(smtp_config)
        client.login(smtp_config.username, smtp_config.password)
        return True, "Connexion Gmail SMTP réussie via STARTTLS."
    except smtplib.SMTPAuthenticationError:
        return False, "Authentification Gmail refusée. Vérifiez l'adresse et le mot de passe d'application."
    except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
        return False, f"Connexion SMTP impossible : {type(exc).__name__}."
    finally:
        if client is not None:
            try:
                client.quit()
            except Exception:
                try:
                    client.close()
                except Exception:
                    pass


def _record_message(
    msg: OutgoingMessage,
    status: str,
    error: str = "",
    mode: str = "smtp",
    category: str | None = None,
    attachment_metadata: list[dict] | None = None,
) -> int:
    recipients = parse_recipients(msg.to)
    cc = parse_recipients(msg.cc)
    bcc = parse_recipients(msg.bcc)
    body_text = msg.body if not msg.is_html else make_snippet(msg.body, 2000)
    body_html = msg.body if msg.is_html else ""
    with session_scope() as session:
        email = Email(
            message_id=make_msgid(domain="mailflow.local"),
            sender=msg.from_address or settings_service.get_smtp_config().from_address,
            sender_name="Moi",
            recipients=recipients,
            cc=cc,
            bcc=bcc,
            subject=sanitize_subject(msg.subject),
            body_text=body_text,
            body_html=body_html,
            snippet=make_snippet(body_text),
            sent_at=datetime.now(),
            direction="sent",
            status=status,
            is_read=True,
            category=category or msg.category or "Autre",
            has_attachment=bool(attachment_metadata),
            attachments=attachment_metadata or [],
            processed_at=datetime.now(),
        )
        session.add(email)
        session.flush()
        for recipient in recipients + cc + bcc:
            session.add(
                EmailLog(
                    email_id=email.id,
                    recipient=recipient,
                    subject=sanitize_subject(msg.subject),
                    status=status,
                    sent_at=datetime.now(),
                    error_message=error,
                    mode=mode,
                )
            )
        return email.id


def _record_failed_attempt(message: OutgoingMessage, recipients: list[str], error: str) -> None:
    with session_scope() as session:
        for recipient in recipients:
            session.add(
                EmailLog(
                    email_id=None,
                    recipient=recipient,
                    subject=sanitize_subject(message.subject),
                    status="failed",
                    sent_at=datetime.now(),
                    error_message=error,
                    mode="smtp",
                )
            )


def _record_failed_messages(messages: list[OutgoingMessage], error: str) -> None:
    for message in messages:
        recipients = parse_recipients(message.to) + parse_recipients(message.cc) + parse_recipients(message.bcc)
        _record_failed_attempt(message, recipients, error)


def send_messages(messages: list[OutgoingMessage], category: str | None = None) -> SendResult:
    """Envoie une liste de messages (un message = un destinataire pour la personnalisation)."""
    if not messages:
        return SendResult(False, "Aucun message à envoyer.")

    for message in messages:
        ok, error = _validate_outgoing(message)
        if not ok:
            return SendResult(False, error)

    total_recipients = sum(
        len(parse_recipients(m.to)) + len(parse_recipients(m.cc)) + len(parse_recipients(m.bcc))
        for m in messages
    )
    if total_recipients > config.MAX_RECIPIENTS_PER_SEND:
        return SendResult(
            False,
            f"Maximum {config.MAX_RECIPIENTS_PER_SEND} destinataires par envoi. "
            "Découpez votre liste en plusieurs lots.",
        )
    if _rate_limit_exceeded(total_recipients):
        return SendResult(
            False,
            f"Limite d'envoi atteinte ({config.SEND_RATE_LIMIT_PER_MINUTE}/minute). "
            "Patientez avant de réessayer.",
        )

    smtp_config = settings_service.get_smtp_config()
    if not smtp_config.configured:
        error = "Configuration Gmail incomplète : renseignez une adresse Gmail et un mot de passe d'application."
        _record_failed_messages(messages, error)
        return SendResult(
            False,
            error,
            failed_count=len(messages),
            errors=[error],
        )

    sent_count = 0
    failed_count = 0
    email_ids: list[int] = []
    errors: list[str] = []
    client = None

    try:
        client = _smtp_connection(smtp_config)
        client.login(smtp_config.username, smtp_config.password)
    except smtplib.SMTPAuthenticationError:
        error = "Authentification Gmail refusée. Vérifiez l'adresse et le mot de passe d'application."
        _record_failed_messages(messages, error)
        return SendResult(
            False,
            error,
            failed_count=len(messages),
            errors=[error],
        )
    except (smtplib.SMTPException, OSError, ssl.SSLError, ValueError) as exc:
        error = f"Connexion à Gmail impossible ({type(exc).__name__}). Vérifiez votre connexion et la configuration."
        _record_failed_messages(messages, error)
        return SendResult(
            False,
            error,
            failed_count=len(messages),
            errors=[error],
        )

    try:
        for message in messages:
            recipients = parse_recipients(message.to)
            cc = parse_recipients(message.cc)
            bcc = parse_recipients(message.bcc)
            envelope = recipients + cc + bcc
            try:
                from_address = message.from_address or smtp_config.from_address
                mime = _build_mime(message, from_address)
                refused = client.send_message(mime, from_addr=from_address, to_addrs=envelope) or {}
                refused_addresses = {address.strip().lower() for address in refused}
                accepted_to = [address for address in recipients if address.lower() not in refused_addresses]
                accepted_cc = [address for address in cc if address.lower() not in refused_addresses]
                accepted_bcc = [address for address in bcc if address.lower() not in refused_addresses]
                failed_recipients = [address for address in envelope if address.lower() in refused_addresses]

                if accepted_to:
                    accepted_message = replace(
                        message,
                        to=accepted_to,
                        cc=accepted_cc,
                        bcc=accepted_bcc,
                    )
                    email_id = _record_message(
                        accepted_message,
                        "sent",
                        mode="smtp",
                        category=category,
                        attachment_metadata=_persist_attachments(message.attachments),
                    )
                    email_ids.append(email_id)
                    sent_count += 1
                if failed_recipients:
                    error = "Gmail a refusé un ou plusieurs destinataires. Vérifiez les adresses."
                    _record_failed_attempt(message, failed_recipients, error)
                    failed_count += 1
                    errors.append(error)
            except (smtplib.SMTPException, OSError) as exc:
                error = f"Gmail n'a pas accepté ce message ({type(exc).__name__})."
                _record_failed_attempt(message, envelope, error)
                failed_count += 1
                errors.append(error)
    finally:
        if client is not None:
            try:
                client.quit()
            except Exception:
                try:
                    client.close()
                except Exception:
                    pass

    if sent_count and not failed_count:
        message_text = (
            f"Gmail a accepté {sent_count} message(s) pour envoi. "
            "Cela ne confirme pas leur livraison dans la boîte du destinataire."
        )
        return SendResult(True, message_text, sent_count, failed_count, email_ids, errors)
    if sent_count and failed_count:
        return SendResult(
            False,
            f"{sent_count} message(s) accepté(s) par Gmail et {failed_count} échec(s). La livraison n'est pas garantie.",
            sent_count,
            failed_count,
            email_ids,
            errors,
        )
    return SendResult(
        False,
        "L'envoi a échoué. Consultez le détail des erreurs.",
        sent_count,
        failed_count,
        email_ids,
        errors or ["Erreur SMTP inconnue."],
    )


def send_single(
    to: list[str] | str,
    subject: str,
    body: str,
    is_html: bool = False,
    cc: list[str] | str | None = None,
    bcc: list[str] | str | None = None,
    attachments: list[OutgoingAttachment] | None = None,
    category: str = "Autre",
) -> SendResult:
    message = OutgoingMessage(
        to=to,
        cc=cc or [],
        bcc=bcc or [],
        subject=subject,
        body=body,
        is_html=is_html,
        attachments=attachments or [],
        category=category,
    )
    return send_messages([message], category=category)


def save_draft(
    to: list[str] | str,
    subject: str,
    body: str,
    is_html: bool = False,
    cc: list[str] | str | None = None,
    bcc: list[str] | str | None = None,
    attachments: list[OutgoingAttachment] | None = None,
    from_address: str = "",
) -> int:
    message = OutgoingMessage(
        to=parse_recipients(to),
        cc=parse_recipients(cc),
        bcc=parse_recipients(bcc),
        subject=subject or "(Sans objet)",
        body=body or "",
        is_html=is_html,
        attachments=attachments or [],
        from_address=from_address,
    )
    return _record_message(
        message,
        "draft",
        "",
        mode="draft",
        attachment_metadata=_persist_attachments(message.attachments),
    )


def attachment_from_upload(filename: str, content_type: str, data: bytes) -> OutgoingAttachment:
    content_type = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return OutgoingAttachment(filename=safe_filename(filename), content_type=content_type, data=data)
