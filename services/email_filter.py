"""Moteur de filtrage : conditions multiples, actions et regex sécurisées.

Les expressions régulières sont exécutées avec la bibliothèque `regex`, qui
accepte un timeout. Une expression trop longue ou invalide est refusée, et une
expression catastrophique est interrompue plutôt que de bloquer le serveur.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import regex as safe_regex
from dateutil import parser as date_parser

from database.db import get_session, session_scope
from database.models import Email, FilterRule

REGEX_TIMEOUT_SECONDS = 0.15
MAX_REGEX_LENGTH = 200

FIELD_LABELS = {
    "sender": "Expéditeur",
    "recipient": "Destinataire",
    "subject": "Sujet",
    "body": "Corps du message",
    "date": "Date",
    "unread": "Non lu",
    "attachment": "Pièce jointe",
    "attachment_ext": "Type de pièce jointe",
    "regex": "Expression régulière",
}

OPERATORS = {
    "contains": "contient",
    "not_contains": "ne contient pas",
    "equals": "est égal à",
    "starts_with": "commence par",
    "ends_with": "se termine par",
    "regex": "correspond à la regex",
    "before": "avant le",
    "after": "après le",
    "is_true": "est vrai",
    "is_false": "est faux",
    "has_extension": "a l'extension",
}

ACTION_LABELS = {
    "category": "Catégorie",
    "mark_read": "Marquer comme lu",
    "mark_important": "Marquer comme important",
    "archive": "Archiver",
    "folder": "Dossier",
    "trigger_alert": "Déclencher une alerte",
}

CATEGORY_KEYWORDS = {
    "Factures": ["facture", "invoice", "paiement", "payment", "reçu", "receipt", "commande", "billing", "devis"],
    "Projets": ["projet", "project", "sprint", "deadline", "livraison", "milestone", "tâche", "github", "pull request"],
    "Travail": ["réunion", "reunion", "meeting", "rapport", "report", "équipe", "team", "bureau", "office", "contrat"],
    "Notifications": ["notification", "alerte", "alert", "système", "system", "newsletter", "mise à jour", "update", "sécurité"],
    "Personnel": ["famille", "family", "anniversaire", "birthday", "vacances", "holiday", "personnel", "ami", "week-end"],
    "Important": ["urgent", "important", "asap", "critique", "critical", "immédiat", "attention"],
}


def validate_regex(pattern: str) -> tuple[bool, str]:
    pattern = (pattern or "").strip()
    if not pattern:
        return False, "Expression régulière vide."
    if len(pattern) > MAX_REGEX_LENGTH:
        return False, f"Expression trop longue (maximum {MAX_REGEX_LENGTH} caractères)."
    try:
        safe_regex.compile(pattern)
    except safe_regex.error as exc:
        return False, f"Expression régulière invalide : {exc.msg}."
    return True, ""


def regex_search(pattern: str, text: str) -> bool:
    ok, _ = validate_regex(pattern)
    if not ok:
        return False
    try:
        return (
            safe_regex.search(
                pattern,
                text or "",
                flags=safe_regex.IGNORECASE,
                timeout=REGEX_TIMEOUT_SECONDS,
            )
            is not None
        )
    except (TimeoutError, safe_regex.error):
        return False


def _sample_value(sample: Any, field: str):
    if isinstance(sample, dict):
        getter = sample.get
    else:
        def getter(name, default=None):
            return getattr(sample, name, default)

    if field == "sender":
        name = getter("sender_name", "") or ""
        return f"{name} <{getter('sender', '')}>".strip()
    if field == "recipient":
        values = getter("recipients", []) or []
        cc = getter("cc", []) or []
        return ", ".join([str(v) for v in list(values) + list(cc)])
    if field == "body":
        return getter("body_text", "") or ""
    if field == "date":
        value = getter("sent_at", None) if getter("direction", "") == "sent" else getter("received_at", None)
        if value is None:
            value = getter("date", None)
        return value
    if field == "unread":
        return not bool(getter("is_read", True))
    if field == "attachment":
        return bool(getter("has_attachment", False)) or bool(getter("attachments", []))
    if field == "attachment_ext":
        attachments = getter("attachments", []) or []
        extensions = []
        for item in attachments:
            name = item.get("filename", "") if isinstance(item, dict) else getattr(item, "filename", "")
            if "." in name:
                extensions.append(name.rsplit(".", 1)[-1].lower())
        return extensions
    return getter(field, "")


def _as_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    try:
        return date_parser.parse(str(value))
    except (ValueError, TypeError, OverflowError):
        return None


def evaluate_condition(sample: Any, condition: dict) -> bool:
    field = (condition.get("field") or "").strip()
    operator = (condition.get("operator") or "contains").strip()
    value = condition.get("value", "")
    actual = _sample_value(sample, field)

    if operator == "is_true":
        return bool(actual)
    if operator == "is_false":
        return not bool(actual)

    if field in {"date"}:
        actual_dt = _as_datetime(actual)
        expected_dt = _as_datetime(value)
        if actual_dt is None or expected_dt is None:
            return False
        if operator == "before":
            return actual_dt < expected_dt
        if operator == "after":
            return actual_dt > expected_dt
        if operator == "equals":
            return actual_dt.date() == expected_dt.date()
        return False

    if field == "attachment_ext":
        extensions = actual if isinstance(actual, list) else []
        expected = str(value).lower().lstrip(".")
        return expected in extensions

    if operator == "regex" or field == "regex":
        target = str(actual) if field != "regex" else " ".join(
            str(_sample_value(sample, f)) for f in ("sender", "subject", "body")
        )
        return regex_search(str(value), target)

    text = str(actual or "").lower()
    expected = str(value or "").lower()
    if operator == "contains":
        return expected in text
    if operator == "not_contains":
        return expected not in text
    if operator == "equals":
        return text.strip() == expected.strip()
    if operator == "starts_with":
        return text.startswith(expected)
    if operator == "ends_with":
        return text.endswith(expected)
    return False


def conditions_match(sample: Any, conditions: list[dict]) -> bool:
    if not conditions:
        return False
    return all(evaluate_condition(sample, condition) for condition in conditions)


def conditions_to_text(conditions: list[dict]) -> str:
    if not conditions:
        return "Aucune condition"
    parts = []
    for condition in conditions:
        field = FIELD_LABELS.get(condition.get("field", ""), condition.get("field", "?"))
        operator = OPERATORS.get(condition.get("operator", ""), condition.get("operator", "?"))
        value = condition.get("value", "")
        if condition.get("operator") in {"is_true", "is_false"}:
            parts.append(f"{field} {operator}")
        else:
            parts.append(f"{field} {operator} « {value} »")
    return " ET ".join(parts)


def classify_category(subject: str, body: str = "") -> str:
    text = f"{subject or ''} {body or ''}".lower()
    scores = {category: 0 for category in CATEGORY_KEYWORDS}
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text:
                scores[category] += 2 if keyword in (subject or "").lower() else 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "Autre"


def _apply_actions(session, email: Email, actions: dict, rule: FilterRule | None = None) -> tuple[bool, bool]:
    """Applique les actions. Retourne (a_archivé, alerte_déclenchée)."""
    archived = False
    alert = False

    category = (actions.get("category") or "").strip()
    if category:
        email.category = category
    if actions.get("mark_read"):
        email.is_read = True
    if actions.get("mark_important"):
        email.is_important = True
    folder = (actions.get("folder") or "").strip()
    if folder:
        email.folder = folder

    if actions.get("archive") and not email.is_archived:
        email.is_archived = True
        email.archived_at = datetime.now()
        archived = True
        try:
            from services import email_archiver

            email_archiver.sync_archive_to_imap(email)
        except Exception:
            # L'archivage distant est best-effort : l'état local reste cohérent.
            pass

    if actions.get("trigger_alert") and rule is not None:
        try:
            from services import email_alerts

            result = email_alerts.trigger_alert_for_filter_rule(rule, email)
            alert = bool(result)
        except Exception:
            alert = False

    return archived, alert


def apply_rules_to_email(
    email: Email,
    session=None,
    rules: list[FilterRule] | None = None,
) -> dict:
    """Évalue toutes les règles actives pour un email et applique les actions."""
    owns_session = session is None
    if owns_session:
        session = get_session()

    if rules is None:
        rules = (
            session.query(FilterRule)
            .filter(FilterRule.is_active.is_(True))
            .order_by(FilterRule.priority.asc(), FilterRule.id.asc())
            .all()
        )

    matched_ids: list[int] = []
    archived = False
    alerts = 0
    category_set = False

    for rule in rules:
        if conditions_match(email, rule.conditions or []):
            actions = dict(rule.actions or {})
            if category_set:
                actions.pop("category", None)
            did_archive, did_alert = _apply_actions(session, email, actions, rule)
            archived = archived or did_archive
            alerts += 1 if did_alert else 0
            if actions.get("category"):
                category_set = True
            rule.match_count = (rule.match_count or 0) + 1
            rule.last_matched_at = datetime.now()
            matched_ids.append(rule.id)

    email.processed_at = datetime.now()
    if matched_ids:
        email.is_filtered = True
        email.matched_rules = sorted(set((email.matched_rules or []) + matched_ids))

    if owns_session:
        session.commit()
        session.close()

    return {
        "matched_rule_ids": matched_ids,
        "archived": archived,
        "alerts": alerts,
    }


def apply_rules_to_pending(limit: int = 200, include_processed: bool = False) -> dict:
    """Traite les emails reçus non encore traités (ou tous si demandé)."""
    processed = 0
    filtered = 0
    archived = 0
    alerts = 0
    with session_scope() as session:
        query = session.query(Email).filter(Email.direction == "received")
        if not include_processed:
            query = query.filter(Email.processed_at.is_(None))
        emails = query.order_by(Email.received_at.desc()).limit(limit).all()
        rules = (
            session.query(FilterRule)
            .filter(FilterRule.is_active.is_(True))
            .order_by(FilterRule.priority.asc(), FilterRule.id.asc())
            .all()
        )
        for email in emails:
            result = apply_rules_to_email(email, session=session, rules=rules)
            processed += 1
            if result["matched_rule_ids"]:
                filtered += 1
            archived += 1 if result["archived"] else 0
            alerts += result["alerts"]
    return {
        "processed": processed,
        "filtered": filtered,
        "archived": archived,
        "alerts": alerts,
    }


def test_rules_against_sample(sample: dict) -> list[dict]:
    session = get_session()
    try:
        rules = (
            session.query(FilterRule)
            .filter(FilterRule.is_active.is_(True))
            .order_by(FilterRule.priority.asc(), FilterRule.id.asc())
            .all()
        )
        results = []
        for rule in rules:
            matched = conditions_match(sample, rule.conditions or [])
            results.append(
                {
                    "id": rule.id,
                    "name": rule.name,
                    "matched": matched,
                    "conditions": conditions_to_text(rule.conditions or []),
                    "actions": rule.actions or {},
                }
            )
        return results
    finally:
        session.close()


def get_rules(active_only: bool = False) -> list[dict]:
    session = get_session()
    try:
        query = session.query(FilterRule)
        if active_only:
            query = query.filter(FilterRule.is_active.is_(True))
        rules = query.order_by(FilterRule.priority.asc(), FilterRule.id.asc()).all()
        return [rule.to_dict() for rule in rules]
    finally:
        session.close()
