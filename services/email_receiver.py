"""Réception IMAP et synchronisation de la boîte de réception.

En mode démonstration, la synchronisation génère des emails locaux réalistes
et n'ouvre aucune connexion réseau.
"""

from __future__ import annotations

import imaplib
import re
import ssl
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from database.db import get_session, session_scope
from database.models import Email
from services import settings_service
from services.email_filter import classify_category
from services.email_parser import parse_email
from services.settings_service import IMAPConfig

_FLAGS_RE = re.compile(rb"FLAGS \(([^)]*)\)", re.IGNORECASE)


def _connect(config: IMAPConfig):
    if not config.configured:
        raise ValueError("Configuration Gmail IMAP incomplète ou invalide.")
    return imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=25)


def test_imap_connection(config: IMAPConfig | None = None) -> tuple[bool, str]:
    config = config or settings_service.get_imap_config()
    if not config.configured:
        return False, "Configuration Gmail IMAP incomplète : adresse et mot de passe d'application requis."
    client = None
    try:
        client = _connect(config)
        client.login(config.username, config.password)
        status, _ = client.select("INBOX", readonly=True)
        if status != "OK":
            return False, "Connexion IMAP réussie mais dossier INBOX inaccessible."
        return True, "Connexion Gmail IMAP SSL réussie et dossier INBOX accessible."
    except imaplib.IMAP4.error:
        return False, "Authentification Gmail IMAP refusée. Vérifiez l'adresse et le mot de passe d'application."
    except (OSError, ssl.SSLError) as exc:
        return False, f"Connexion IMAP impossible ({type(exc).__name__})."
    finally:
        if client is not None:
            try:
                client.logout()
            except Exception:
                pass


def _extract_message_data(response) -> tuple[bytes | None, str]:
    """Extrait le contenu brut et les flags d'une réponse FETCH IMAP."""
    raw = None
    flags = ""
    if not response or response[0] != "OK":
        return None, flags
    for item in response[1] or []:
        if isinstance(item, tuple) and len(item) >= 2:
            header, body = item[0], item[1]
            if isinstance(header, bytes):
                match = _FLAGS_RE.search(header)
                if match:
                    flags = match.group(1).decode("ascii", errors="ignore")
            if isinstance(body, bytes):
                raw = body
        elif isinstance(item, bytes):
            match = _FLAGS_RE.search(item)
            if match:
                flags = match.group(1).decode("ascii", errors="ignore")
    return raw, flags


def _upsert_email(parsed, uid: str, flags: str, folder: str = "INBOX") -> int | None:
    message_id = parsed.message_id or f"<imap-{uid}-{int(datetime.now().timestamp())}@mailflow.local>"
    session = get_session()
    try:
        existing = session.query(Email).filter(Email.message_id == message_id).first()
        if existing is not None:
            return None
        email = Email(
            message_id=message_id,
            sender=parsed.sender,
            sender_name=parsed.sender_name,
            recipients=parsed.recipients,
            cc=parsed.cc,
            subject=parsed.subject or "(Sans objet)",
            body_text=parsed.body_text,
            body_html=parsed.body_html,
            snippet=parsed.snippet,
            received_at=parsed.date,
            direction="received",
            status="received",
            is_read="\\Seen" in flags,
            category=classify_category(parsed.subject, parsed.body_text),
            has_attachment=parsed.has_attachment,
            attachments=parsed.attachment_dicts(),
            folder=folder,
            imap_uid=str(uid),
        )
        session.add(email)
        session.commit()
        return email.id
    except IntegrityError:
        session.rollback()
        return None
    finally:
        session.close()


def _update_existing_read_flag(uid: str, flags: str, folder: str = "INBOX") -> None:
    session = get_session()
    try:
        email = (
            session.query(Email)
            .filter(Email.imap_uid == uid, Email.folder == folder, Email.direction == "received")
            .first()
        )
        if email is not None:
            email.is_read = "\\Seen" in flags
            session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def sync_inbox(max_messages: int = 20) -> dict:
    config = settings_service.get_imap_config()
    if not config.configured:
        return {
            "success": False,
            "fetched": 0,
            "message": "Configuration Gmail IMAP absente. Renseignez l'adresse et le mot de passe d'application.",
        }

    client = None
    created = 0
    try:
        client = _connect(config)
        client.login(config.username, config.password)
        status, _ = client.select("INBOX")
        if status != "OK":
            return {"success": False, "fetched": 0, "message": "Dossier Gmail INBOX inaccessible."}

        status, data = client.uid("SEARCH", None, "ALL")
        if status != "OK":
            return {"success": False, "fetched": 0, "message": "Recherche IMAP refusée par Gmail."}
        uids = (data[0] or b"").split()
        uids = uids[-max(1, min(max_messages, 100)):]

        candidate_uids = [uid.decode("ascii", errors="ignore") for uid in uids]
        session = get_session()
        try:
            existing_uids = {
                uid
                for (uid,) in session.query(Email.imap_uid)
                .filter(Email.imap_uid.in_(candidate_uids))
                .all()
                if uid
            } if candidate_uids else set()
        finally:
            session.close()

        for uid in reversed(uids):
            uid_str = uid.decode("ascii", errors="ignore")
            if uid_str in existing_uids:
                try:
                    status, response = client.uid("FETCH", uid, "(FLAGS)")
                    _raw, flags = _extract_message_data((status, response))
                    if flags:
                        _update_existing_read_flag(uid_str, flags)
                except (imaplib.IMAP4.error, OSError):
                    continue
                continue
            try:
                status, response = client.uid("FETCH", uid, "(BODY.PEEK[] FLAGS)")
                raw, flags = _extract_message_data((status, response))
                if not raw:
                    continue
                parsed = parse_email(raw, save_attachments=True, fallback_message_id=f"<imap-{uid_str}@mailflow.local>")
                if _upsert_email(parsed, uid_str, flags):
                    created += 1
            except (imaplib.IMAP4.error, OSError):
                continue
        return {
            "success": True,
            "fetched": created,
            "message": f"{created} nouvel(x) email(s) récupéré(s) depuis IMAP."
            if created
            else "Aucun nouvel email à récupérer.",
        }
    except imaplib.IMAP4.error:
        return {
            "success": False,
            "fetched": 0,
            "message": "Authentification ou opération Gmail IMAP refusée. Vérifiez l'adresse et le mot de passe d'application.",
        }
    except (OSError, ssl.SSLError) as exc:
        return {
            "success": False,
            "fetched": 0,
            "message": f"Connexion à Gmail IMAP impossible ({type(exc).__name__}).",
        }
    except Exception as exc:
        return {
            "success": False,
            "fetched": created,
            "message": f"Erreur lors de l'enregistrement ou du traitement IMAP ({type(exc).__name__}).",
        }
    finally:
        if client is not None:
            try:
                client.logout()
            except Exception:
                pass


def set_remote_read_status(email: Email, is_read: bool) -> tuple[bool, str]:
    if not email.imap_uid:
        return True, ""
    config = settings_service.get_imap_config()
    if not config.configured:
        return False, "Configuration Gmail IMAP absente."
    client = None
    try:
        client = _connect(config)
        client.login(config.username, config.password)
        client.select(email.folder or "INBOX")
        operation = "+FLAGS" if is_read else "-FLAGS"
        status, _ = client.uid("STORE", email.imap_uid, operation, "(\\Seen)")
        return status == "OK", "" if status == "OK" else "Le serveur IMAP a refusé la mise à jour."
    except (imaplib.IMAP4.error, OSError, ssl.SSLError) as exc:
        return False, f"Impossible de mettre à jour le statut distant ({type(exc).__name__})."
    finally:
        if client is not None:
            try:
                client.logout()
            except Exception:
                pass


def copy_to_archive_folder(config: IMAPConfig, uid: str, source_folder: str = "INBOX") -> tuple[bool, str]:
    """Copie vers Archive sans supprimer l'original (workflow sûr)."""
    client = None
    try:
        client = _connect(config)
        client.login(config.username, config.password)
        status, _ = client.select(source_folder or "INBOX")
        if status != "OK":
            return False, "Dossier source inaccessible."
        status, _ = client.uid("COPY", uid, "Archive")
        if status == "OK":
            return True, "Copie IMAP effectuée vers Archive."
        try:
            client.create("Archive")
            status, _ = client.uid("COPY", uid, "Archive")
            if status == "OK":
                return True, "Dossier Archive créé et copie effectuée."
        except imaplib.IMAP4.error:
            pass
        return False, "Le serveur IMAP ne permet pas la copie vers Archive."
    except (imaplib.IMAP4.error, OSError, ssl.SSLError) as exc:
        return False, f"Erreur IMAP ({type(exc).__name__})."
    finally:
        if client is not None:
            try:
                client.logout()
            except Exception:
                pass


def demo_incoming_payload() -> dict:
    """Petit générateur utilisé par le mode démo (sans dépendance circulaire)."""
    return {
        "message_id": make_msgid(domain="demo.mailflow.app"),
        "received_at": datetime.now(),
        "date_label": format_short_date(datetime.now()),
    }
