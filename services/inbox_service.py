"""Requêtes de la boîte de réception (pagination, recherche, lecture)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import or_

from database.db import get_session
from database.models import Email
from services import email_receiver


def list_emails(
    search: str = "",
    category: str = "",
    unread_only: bool = False,
    important_only: bool = False,
    page: int = 1,
    per_page: int = 10,
    include_archived: bool = False,
) -> dict:
    session = get_session()
    try:
        query = session.query(Email).filter(Email.direction == "received")
        if not include_archived:
            query = query.filter(Email.is_archived.is_(False))
        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Email.subject.ilike(pattern),
                    Email.sender.ilike(pattern),
                    Email.sender_name.ilike(pattern),
                    Email.body_text.ilike(pattern),
                )
            )
        if category:
            query = query.filter(Email.category == category)
        if unread_only:
            query = query.filter(Email.is_read.is_(False))
        if important_only:
            query = query.filter(Email.is_important.is_(True))

        total = query.count()
        page = max(1, int(page or 1))
        pages = max(1, (total + per_page - 1) // per_page)
        page = min(page, pages)
        rows = (
            query.order_by(Email.received_at.desc(), Email.id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        unread = (
            session.query(Email)
            .filter(
                Email.direction == "received",
                Email.is_read.is_(False),
                Email.is_archived.is_(False),
            )
            .count()
        )
        return {
            "items": [row.to_dict() for row in rows],
            "total": total,
            "unread": unread,
            "page": page,
            "pages": pages,
            "per_page": per_page,
        }
    finally:
        session.close()


def get_email(email_id: int) -> dict | None:
    session = get_session()
    try:
        email = session.get(Email, email_id)
        return email.to_dict() if email else None
    finally:
        session.close()


def mark_read(email_id: int, is_read: bool = True) -> dict:
    session = get_session()
    try:
        email = session.get(Email, email_id)
        if email is None:
            return {"success": False, "message": "Email introuvable."}
        email.is_read = is_read
        session.commit()
        warning = ""
        if email.direction == "received":
            ok, message = email_receiver.set_remote_read_status(email, is_read)
            if not ok:
                warning = f" Statut local mis à jour ; {message}"
        return {
            "success": True,
            "message": ("Email marqué comme lu." if is_read else "Email marqué comme non lu.") + warning,
        }
    finally:
        session.close()


def toggle_important(email_id: int) -> dict:
    session = get_session()
    try:
        email = session.get(Email, email_id)
        if email is None:
            return {"success": False, "message": "Email introuvable."}
        email.is_important = not email.is_important
        session.commit()
        return {
            "success": True,
            "message": "Email marqué comme important." if email.is_important else "Marque importante retirée.",
            "is_important": email.is_important,
        }
    finally:
        session.close()


def unread_count() -> int:
    session = get_session()
    try:
        return (
            session.query(Email)
            .filter(
                Email.direction == "received",
                Email.is_read.is_(False),
                Email.is_archived.is_(False),
            )
            .count()
        )
    finally:
        session.close()


def latest_unread(limit: int = 5) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(Email)
            .filter(
                Email.direction == "received",
                Email.is_read.is_(False),
                Email.is_archived.is_(False),
            )
            .order_by(Email.received_at.desc())
            .limit(limit)
            .all()
        )
        return [row.to_dict() for row in rows]
    finally:
        session.close()


def inbox_summary() -> dict:
    session = get_session()
    try:
        base = session.query(Email).filter(Email.direction == "received")
        return {
            "received": base.count(),
            "unread": base.filter(Email.is_read.is_(False), Email.is_archived.is_(False)).count(),
            "archived": base.filter(Email.is_archived.is_(True)).count(),
            "today": base.filter(Email.received_at >= datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)).count(),
        }
    finally:
        session.close()


def delete_draft(email_id: int) -> dict:
    """Les brouillons peuvent être supprimés ; les emails reçus ne le sont jamais."""
    session = get_session()
    try:
        email = session.get(Email, email_id)
        if email is None:
            return {"success": False, "message": "Brouillon introuvable."}
        if email.status != "draft":
            return {"success": False, "message": "Seuls les brouillons peuvent être supprimés."}
        session.delete(email)
        session.commit()
        return {"success": True, "message": "Brouillon supprimé."}
    finally:
        session.close()


def list_drafts(limit: int = 8) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(Email)
            .filter(Email.status == "draft")
            .order_by(Email.created_at.desc())
            .limit(limit)
            .all()
        )
        return [row.to_dict() for row in rows]
    finally:
        session.close()
