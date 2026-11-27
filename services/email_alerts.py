"""Alertes email : évaluation, anti-doublon et journalisation.

Chaque alerte est liée à un email et à une règle. La contrainte unique
(rule_id, email_id) empêche d'envoyer deux fois la même alerte pour un email.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from database.db import get_session, session_scope
from database.models import AlertEvent, AlertRule, Email
from services import email_sender, settings_service
from services.email_filter import conditions_match, conditions_to_text
from utils.dates import format_date
from utils.validation import is_valid_email, sanitize_subject

_TEMPLATE_RE = re.compile(r"{{\s*([a-zA-Z_]+)\s*}}")

DEFAULT_SUBJECT = "Alerte MailFlow : {{subject}}"
DEFAULT_MESSAGE = """Une nouvelle alerte a été déclenchée par MailFlow.

Règle : {{rule_name}}
De : {{sender_name}} <{{sender}}>
Sujet : {{subject}}
Date : {{date}}
Catégorie : {{category}}

Extrait :
{{snippet}}
"""


def _email_variables(email: Email, rule: AlertRule, extra: str = "") -> dict:
    return {
        "rule_name": rule.name,
        "sender": email.sender or "",
        "sender_name": email.sender_name or email.sender or "",
        "subject": email.subject or "(Sans objet)",
        "date": format_date(email.received_at or email.sent_at, with_time=True),
        "category": email.category or "Autre",
        "snippet": email.snippet or "",
        "recipient": settings_service.default_account(),
        "detail": extra,
    }


def render_template(template: str, variables: dict) -> str:
    def replace(match: re.Match) -> str:
        key = match.group(1)
        return str(variables.get(key, match.group(0)))

    return _TEMPLATE_RE.sub(replace, template or "")


def get_or_create_system_rule(session) -> AlertRule:
    rule = session.query(AlertRule).filter(AlertRule.is_system.is_(True)).first()
    if rule is None:
        rule = AlertRule(
            name="Alertes issues des filtres",
            conditions=[],
            alert_recipient=settings_service.default_account(),
            alert_subject=DEFAULT_SUBJECT,
            alert_message=DEFAULT_MESSAGE,
            is_active=False,
            is_system=True,
        )
        session.add(rule)
        session.flush()
    return rule


def _deliver(rule: AlertRule, email: Email, session, detail: str = "") -> AlertEvent | None:
    existing = (
        session.query(AlertEvent)
        .filter(AlertEvent.rule_id == rule.id, AlertEvent.email_id == email.id)
        .first()
    )
    if existing is not None:
        return None

    recipient = (rule.alert_recipient or settings_service.default_account()).strip()
    variables = _email_variables(email, rule, detail)
    subject = sanitize_subject(render_template(rule.alert_subject or DEFAULT_SUBJECT, variables))
    body = render_template(rule.alert_message or DEFAULT_MESSAGE, variables)
    if detail:
        body = f"{body}\n\nDétail : {detail}"

    if not is_valid_email(recipient):
        event = AlertEvent(
            rule_id=rule.id,
            email_id=email.id,
            triggered_at=datetime.now(),
            status="failed",
            detail="Adresse de destination de l'alerte invalide.",
        )
        session.add(event)
        session.flush()
        return event

    # Libère le verrou SQLite avant l'ouverture d'une session d'envoi distincte.
    session.commit()

    result = email_sender.send_single(
        to=[recipient],
        subject=subject,
        body=body,
        is_html=False,
        category="Notifications",
    )
    status = "sent" if result.success else "failed"

    event = AlertEvent(
        rule_id=rule.id,
        email_id=email.id,
        triggered_at=datetime.now(),
        status=status,
        detail=detail or f"Destinataire : {recipient}",
    )
    session.add(event)
    if result.success:
        rule.trigger_count = (rule.trigger_count or 0) + 1
        rule.last_triggered_at = datetime.now()
    session.flush()
    return event


def trigger_alert_for_filter_rule(filter_rule, email: Email) -> bool:
    """Déclenche une alerte système lorsqu'une règle de filtrage le demande."""
    session = get_session()
    try:
        rule = get_or_create_system_rule(session)
        event = _deliver(rule, email, session, detail=f"Filtre « {filter_rule.name} »")
        session.commit()
        return event is not None and event.status != "failed"
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def evaluate_email_alerts(email: Email, session=None) -> int:
    """Évalue toutes les règles d'alerte actives pour un email. Retourne le nombre déclenché."""
    owns_session = session is None
    if owns_session:
        session = get_session()
    triggered = 0
    try:
        rules = (
            session.query(AlertRule)
            .filter(AlertRule.is_active.is_(True), AlertRule.is_system.is_(False))
            .all()
        )
        for rule in rules:
            if not conditions_match(email, rule.conditions or []):
                continue
            event = _deliver(rule, email, session)
            if event is not None:
                triggered += 1
        if owns_session:
            session.commit()
        return triggered
    except Exception:
        if owns_session:
            session.rollback()
        return triggered
    finally:
        if owns_session:
            session.close()


def process_pending_alerts(limit: int = 100) -> int:
    session = get_session()
    total = 0
    try:
        emails = (
            session.query(Email)
            .filter(Email.direction == "received")
            .order_by(Email.received_at.desc())
            .limit(limit)
            .all()
        )
        for email in emails:
            total += evaluate_email_alerts(email, session=session)
        session.commit()
        return total
    except Exception:
        session.rollback()
        return total
    finally:
        session.close()


def test_alert_rule(rule: dict, sample: dict) -> dict:
    matched = conditions_match(sample, rule.get("conditions") or [])
    return {
        "matched": matched,
        "description": conditions_to_text(rule.get("conditions") or []),
    }


def list_alert_rules(include_system: bool = False) -> list[dict]:
    session = get_session()
    try:
        query = session.query(AlertRule)
        if not include_system:
            query = query.filter(AlertRule.is_system.is_(False))
        rules = query.order_by(AlertRule.created_at.desc()).all()
        return [rule.to_dict() for rule in rules]
    finally:
        session.close()


def list_alert_events(limit: int = 25) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(AlertEvent, AlertRule, Email)
            .join(AlertRule, AlertEvent.rule_id == AlertRule.id)
            .join(Email, AlertEvent.email_id == Email.id)
            .order_by(AlertEvent.triggered_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": event.id,
                "rule_name": rule.name,
                "email_subject": email.subject or "(Sans objet)",
                "sender": email.sender,
                "triggered_at": event.triggered_at.isoformat() if event.triggered_at else None,
                "status": event.status,
                "detail": event.detail,
            }
            for event, rule, email in rows
        ]
    finally:
        session.close()


def alert_stats() -> dict:
    session = get_session()
    try:
        events = session.query(AlertEvent).all()
        today = datetime.now().date()
        week_start = datetime.now() - timedelta(days=7)
        return {
            "total": len(events),
            "today": sum(1 for e in events if e.triggered_at and e.triggered_at.date() == today),
            "week": sum(1 for e in events if e.triggered_at and e.triggered_at >= week_start),
            "failed": sum(1 for e in events if e.status == "failed"),
            "rules": session.query(AlertRule)
            .filter(AlertRule.is_system.is_(False), AlertRule.is_active.is_(True))
            .count(),
        }
    finally:
        session.close()
