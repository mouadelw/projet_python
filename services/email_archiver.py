"""Archivage local et copie sécurisée vers un dossier IMAP.

L'archivage ne supprime JAMAIS l'email d'origine. En mode réel, une copie est
effectuée vers le dossier Archive via IMAP COPY ; en cas d'échec, l'email reste
archivé localement et l'erreur distante est signalée à l'utilisateur.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from database.db import get_session, session_scope
from database.models import Email, EmailCategory
from services import settings_service


def archive_email(email_id: int, reason: str = "manual") -> dict:
    session = get_session()
    try:
        email = session.get(Email, email_id)
        if email is None:
            return {"success": False, "message": "Email introuvable."}
        if email.is_archived:
            return {"success": True, "message": "Cet email est déjà archivé."}
        email.is_archived = True
        email.archived_at = datetime.now()
        if not email.folder or email.folder == "INBOX":
            email.folder = "Archive"
        session.commit()

        remote_note = ""
        if email.direction == "received" and email.imap_uid:
            ok, remote_message = sync_archive_to_imap(email)
            remote_note = "" if ok else f" Archivage local effectué ; copie IMAP impossible : {remote_message}"
        return {
            "success": True,
            "message": f"Email archivé ({reason}).{remote_note}",
            "email_id": email.id,
        }
    finally:
        session.close()


def restore_email(email_id: int) -> dict:
    session = get_session()
    try:
        email = session.get(Email, email_id)
        if email is None:
            return {"success": False, "message": "Email introuvable."}
        if not email.is_archived:
            return {"success": True, "message": "Cet email n'est pas archivé."}
        email.is_archived = False
        email.archived_at = None
        if email.folder == "Archive":
            email.folder = "INBOX"
        session.commit()
        return {"success": True, "message": "Email restauré dans la boîte de réception.", "email_id": email.id}
    finally:
        session.close()


def sync_archive_to_imap(email: Email) -> tuple[bool, str]:
    """Copie l'email vers le dossier Archive distant, sans suppression."""
    imap_config = settings_service.get_imap_config()
    if not imap_config.configured:
        return False, "Configuration IMAP absente."
    if not email.imap_uid:
        return False, "UID IMAP inconnu."
    try:
        from services.email_receiver import copy_to_archive_folder

        return copy_to_archive_folder(imap_config, email.imap_uid, email.folder or "INBOX")
    except Exception as exc:
        return False, f"Erreur IMAP ({type(exc).__name__})."


def archive_stats() -> dict:
    session = get_session()
    try:
        archived = session.query(Email).filter(Email.is_archived.is_(True)).all()
        today = date.today()
        today_count = sum(1 for e in archived if e.archived_at and e.archived_at.date() == today)
        week_start = datetime.now() - timedelta(days=7)
        week_count = sum(1 for e in archived if e.archived_at and e.archived_at >= week_start)
        categories: dict[str, int] = {}
        for email in archived:
            categories[email.category or "Autre"] = categories.get(email.category or "Autre", 0) + 1
        return {
            "total": len(archived),
            "today": today_count,
            "week": week_count,
            "categories": categories,
        }
    finally:
        session.close()


def list_archived(search: str = "", category: str = "", page: int = 1, per_page: int = 10) -> dict:
    session = get_session()
    try:
        query = session.query(Email).filter(Email.is_archived.is_(True))
        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(
                (Email.subject.ilike(pattern))
                | (Email.sender.ilike(pattern))
                | (Email.body_text.ilike(pattern))
            )
        if category:
            query = query.filter(Email.category == category)
        total = query.count()
        page = max(1, page)
        pages = max(1, (total + per_page - 1) // per_page)
        page = min(page, pages)
        rows = (
            query.order_by(Email.archived_at.desc(), Email.id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return {
            "items": [e.to_dict() for e in rows],
            "total": total,
            "page": page,
            "pages": pages,
            "per_page": per_page,
        }
    finally:
        session.close()


def ensure_default_categories() -> None:
    defaults = [
        ("Factures", "Factures, reçus et paiements", "#f59e0b"),
        ("Personnel", "Messages personnels et familiaux", "#ec4899"),
        ("Travail", "Échanges professionnels", "#2563eb"),
        ("Projets", "Suivi de projets et livrables", "#8b5cf6"),
        ("Notifications", "Alertes automatiques et newsletters", "#06b6d4"),
        ("Important", "Messages prioritaires", "#f43f5e"),
        ("Autre", "Messages non classés", "#64748b"),
    ]
    with session_scope() as session:
        existing = {row.name for row in session.query(EmailCategory).all()}
        for name, description, color in defaults:
            if name not in existing:
                session.add(
                    EmailCategory(
                        name=name,
                        description=description,
                        color=color,
                        is_default=True,
                    )
                )
