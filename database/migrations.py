"""Migrations de compatibilité non destructives pour les anciennes versions."""

from __future__ import annotations

from database.db import session_scope
from database.models import AlertEvent, AutomationRun, Email, EmailAccount, EmailLog, Setting


def remove_legacy_demo_records() -> int:
    """Retire uniquement les enregistrements explicitement marqués comme synthétiques.

    Les emails réels, leurs règles et les réglages Gmail ne sont pas supprimés.
    Retourne le nombre d'emails synthétiques retirés.
    """
    removed = 0
    with session_scope() as session:
        demo_ids = [
            email_id
            for (email_id,) in session.query(Email.id).filter(Email.is_demo.is_(True)).all()
        ]
        if demo_ids:
            session.query(AlertEvent).filter(AlertEvent.email_id.in_(demo_ids)).delete(
                synchronize_session=False
            )
            session.query(EmailLog).filter(EmailLog.email_id.in_(demo_ids)).delete(
                synchronize_session=False
            )
            removed = (
                session.query(Email)
                .filter(Email.id.in_(demo_ids), Email.is_demo.is_(True))
                .delete(synchronize_session=False)
            )

        # Nettoie aussi les anciennes lignes simulées qui ne sont pas rattachées
        # à un email (ex. un refus d'authentification enregistré par l'ancien mode).
        session.query(EmailLog).filter(EmailLog.mode == "demo").delete(synchronize_session=False)
        session.query(AlertEvent).filter(AlertEvent.status == "simulated").delete(
            synchronize_session=False
        )
        session.query(AutomationRun).filter(
            AutomationRun.detail.ilike("%démonstration%")
        ).delete(synchronize_session=False)
        session.query(EmailAccount).filter(EmailAccount.provider == "demo").delete(
            synchronize_session=False
        )
        session.query(Setting).filter(Setting.key == "demo_mode").delete(synchronize_session=False)
        session.query(Setting).filter(
            Setting.key == "default_account", Setting.value == ""
        ).delete(synchronize_session=False)
    return removed
