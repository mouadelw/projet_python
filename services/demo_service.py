"""Mode démonstration : jeu de données réaliste, sans aucun envoi réel."""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta

from database.db import get_session, reset_database, session_scope
from database.models import (
    AlertEvent,
    AlertRule,
    AutomationRun,
    Email,
    EmailAccount,
    EmailCategory,
    EmailLog,
    FilterRule,
)
from services import email_archiver, settings_service
from services.email_filter import classify_category, conditions_match
from utils.sanitizer import make_snippet, text_to_html

DEMO_ACCOUNT = "demo@mailflow.app"

CONTACTS = [
    ("Camille Martin", "camille.martin@atelier-nova.fr", "Travail"),
    ("Lucas Bernard", "lucas.bernard@technosprint.io", "Projets"),
    ("Sophie Dubois", "sophie.dubois@compta-expert.fr", "Factures"),
    ("Nadia El Amrani", "nadia.elamrani@mailflow.app", "Travail"),
    ("Thomas Leroy", "thomas.leroy@devstudio.fr", "Projets"),
    ("Inès Moreau", "ines.moreau@universite.fr", "Personnel"),
    ("Hugo Petit", "hugo.petit@cloudops.io", "Notifications"),
    ("Emma Laurent", "emma.laurent@agence-lumen.fr", "Projets"),
    ("Yassine Benali", "yassine.benali@dataforge.ma", "Travail"),
    ("Clara Fontaine", "clara.fontaine@freelance.fr", "Personnel"),
    ("Service GitHub", "notifications@github.com", "Notifications"),
    ("Facturation OVH", "facturation@ovh.com", "Factures"),
    ("Mairie de Rabat", "contact@ville-rabat.ma", "Personnel"),
    ("Atlassian", "no-reply@atlassian.net", "Notifications"),
]

SUBJECTS = {
    "Factures": [
        "Facture n°2026-{n} – abonnement mensuel",
        "Reçu de paiement – commande #{n}",
        "Votre facture de services cloud",
        "Rappel : facture en attente de règlement",
        "Devis pour la prestation de conseil",
    ],
    "Travail": [
        "Réunion d'équipe – ordre du jour",
        "Compte-rendu de la réunion produit",
        "Validation du budget trimestriel",
        "Point hebdomadaire avec la direction",
        "Nouveau contrat à relire",
    ],
    "Projets": [
        "Sprint {n} – point d'avancement",
        "Livraison du module analytics",
        "Revue de projet : tableau de bord MailFlow",
        "Tâche assignée : intégration IMAP",
        "Deadline approchante pour la recette",
    ],
    "Notifications": [
        "Alerte sécurité : nouvelle connexion détectée",
        "Votre rapport hebdomadaire est disponible",
        "Mise à jour de la plateforme",
        "Pull request #142 en attente de revue",
        "Notification de déploiement réussi",
    ],
    "Personnel": [
        "Anniversaire de Clara samedi",
        "Week-end prolongé à Essaouira ?",
        "Photos des vacances",
        "Déjeuner en famille dimanche",
        "Petite question rapide",
    ],
    "Important": [
        "URGENT : validation requise avant 18h",
        "Action immédiate : renouvellement du certificat",
        "Important – décision à prendre aujourd'hui",
        "ASAP : accès serveur bloqué",
    ],
    "Autre": [
        "Question rapide à propos du document",
        "Document partagé avec vous",
        "Invitation à un webinaire",
        "Votre avis nous intéresse",
    ],
}

BODIES = {
    "Factures": [
        "Bonjour,\n\nVeuillez trouver ci-joint la facture correspondant à votre abonnement du mois. Le règlement est attendu sous 30 jours.\n\nMerci de votre confiance.",
        "Bonjour,\n\nNous confirmons la bonne réception de votre paiement. Vous trouverez le reçu en pièce jointe.\n\nCordialement,",
        "Bonjour,\n\nSauf erreur de notre part, la facture référencée ci-dessous reste en attente. Merci de procéder au règlement ou de nous contacter.",
    ],
    "Travail": [
        "Bonjour,\n\nJe vous transmets l'ordre du jour de la réunion de demain. Merci de préparer vos points d'avancement et vos éventuels blocages.\n\nÀ demain,",
        "Bonjour,\n\nVoici le compte-rendu de notre échange. Les décisions sont reprises en fin de document, avec les responsables et les échéances.\n\nBonne journée,",
        "Bonjour,\n\nLe budget trimestriel doit être validé avant la fin de semaine. Pouvez-vous vérifier les lignes marquées en jaune ?\n\nMerci,",
    ],
    "Projets": [
        "Bonjour,\n\nLe sprint avance conformément au planning. Deux points restent à clarifier : l'authentification et l'export CSV.\n\nProchaine revue vendredi à 10h.",
        "Bonjour,\n\nLe module analytics est prêt pour la recette. Les tests de non-régression sont au vert et la documentation a été mise à jour.\n\nBonne journée,",
        "Bonjour,\n\nLa deadline de recette approche. Merci de remonter aujourd'hui les anomalies bloquantes afin que nous puissions ajuster le planning.",
    ],
    "Notifications": [
        "Une nouvelle connexion a été détectée sur votre compte. Si vous êtes à l'origine de cette activité, aucune action n'est requise.",
        "Votre rapport hebdomadaire est prêt. Il contient 12 nouveaux messages, 3 factures et 2 alertes de sécurité.",
        "Une nouvelle version de la plateforme a été déployée. Consultez les notes de version pour découvrir les changements.",
        "La pull request #142 attend votre revue. Deux commentaires ont été ajoutés par l'équipe.",
    ],
    "Personnel": [
        "Salut,\n\nOn organise un déjeuner dimanche à la maison. Dis-moi si tu peux venir, ça ferait plaisir de te voir.\n\nÀ très vite !",
        "Bonjour,\n\nJe t'envoie les photos du week-end. N'hésite pas à les partager avec les autres.\n\nBises,",
        "Salut,\n\nTu es libre samedi pour fêter l'anniversaire de Clara ? On pensait commencer vers 19h.\n\nÀ bientôt,",
    ],
    "Important": [
        "Bonjour,\n\nCe message est urgent : le certificat SSL expire demain à 18h. Merci de valider le renouvellement immédiatement afin d'éviter une interruption de service.\n\nMerci de votre réactivité.",
        "Bonjour,\n\nUne action immédiate est requise. L'accès au serveur de production est bloqué et l'équipe ne peut plus déployer.\n\nMerci de traiter ce point en priorité.",
        "Bonjour,\n\nDécision importante à prendre aujourd'hui concernant le prestataire. Un retard entraînerait des pénalités.\n\nCordialement,",
    ],
    "Autre": [
        "Bonjour,\n\nUne question rapide : peux-tu confirmer que le document partagé est bien la dernière version ?\n\nMerci d'avance.",
        "Bonjour,\n\nJe vous partage un document de travail. N'hésitez pas à me faire vos retours avant vendredi.\n\nBonne journée,",
        "Bonjour,\n\nNous organisons un webinaire sur l'automatisation des emails jeudi prochain. Inscription gratuite via le lien ci-dessous.",
    ],
}

SENT_SUBJECTS = [
    "Point sur le projet MailFlow",
    "Transmission du rapport mensuel",
    "Disponibilités pour une réunion",
    "Validation de la maquette du dashboard",
    "Suivi de la facture et du paiement",
    "Retour sur la démonstration",
    "Organisation du prochain sprint",
    "Documents pour la soutenance",
]

SENT_BODIES = [
    "Bonjour,\n\nJe vous transmets le point d'avancement du projet. Les prochaines étapes sont détaillées dans le document joint.\n\nCordialement,\nL'équipe MailFlow",
    "Bonjour,\n\nMerci pour votre retour. Je confirme que nous pouvons avancer sur la validation de la maquette cette semaine.\n\nBonne journée,\nL'équipe MailFlow",
    "Bonjour,\n\nVoici le rapport mensuel consolidé. N'hésitez pas à me signaler toute anomalie avant vendredi.\n\nCordialement,\nL'équipe MailFlow",
    "Bonjour,\n\nSeriez-vous disponible jeudi à 14h pour une revue rapide du dashboard ? La démonstration devrait durer 30 minutes.\n\nÀ bientôt,\nL'équipe MailFlow",
]

RECIPIENTS = [
    "camille.martin@atelier-nova.fr",
    "lucas.bernard@technosprint.io",
    "sophie.dubois@compta-expert.fr",
    "nadia.elamrani@mailflow.app",
    "thomas.leroy@devstudio.fr",
    "ines.moreau@universite.fr",
    "hugo.petit@cloudops.io",
    "emma.laurent@agence-lumen.fr",
    "yassine.benali@dataforge.ma",
    "clara.fontaine@freelance.fr",
]

ATTACHMENTS = [
    {"filename": "facture-2026-042.pdf", "content_type": "application/pdf", "size": 184320, "stored_path": ""},
    {"filename": "rapport-mensuel.pdf", "content_type": "application/pdf", "size": 524288, "stored_path": ""},
    {"filename": "budget-Q1.xlsx", "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "size": 96256, "stored_path": ""},
    {"filename": "maquette-dashboard.png", "content_type": "image/png", "size": 342016, "stored_path": ""},
    {"filename": "notes-reunion.docx", "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "size": 45120, "stored_path": ""},
]


def _month_label(offset: int = 0) -> str:
    from utils.dates import MONTHS_FR

    return MONTHS_FR[(datetime.now().month - 1 - offset) % 12]


def _pick(rng: random.Random, values: list):
    return values[rng.randrange(len(values))]


def _build_received(rng: random.Random, index: int, now: datetime) -> Email:
    name, address, category = _pick(rng, CONTACTS)
    if rng.random() < 0.08:
        category = "Important"
    subjects = SUBJECTS.get(category, SUBJECTS["Autre"])
    subject = _pick(rng, subjects).format(n=100 + index, month=_month_label(index % 4))
    body = _pick(rng, BODIES.get(category, BODIES["Autre"]))
    days_ago = int((rng.random() ** 1.5) * 96)
    hour = rng.randint(7, 20)
    minute = rng.randint(0, 59)
    received_at = now - timedelta(days=days_ago, hours=rng.randint(0, 5), minutes=minute)
    received_at = received_at.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if received_at > now:
        received_at = now - timedelta(minutes=rng.randint(5, 180))

    has_attachment = category in {"Factures", "Projets"} and rng.random() < 0.55 or rng.random() < 0.12
    attachments = [dict(_pick(rng, ATTACHMENTS))] if has_attachment else []
    is_read = days_ago > 4 or rng.random() < 0.55
    if index >= 135:
        is_read = False
    archived = days_ago > 12 and (rng.random() < 0.2 or (category == "Factures" and rng.random() < 0.5))
    important = category == "Important" or rng.random() < 0.08
    processed = days_ago > 1 and rng.random() < 0.82
    filtered = processed and rng.random() < 0.5
    matched_rules = [1] if category == "Factures" and filtered else ([2] if important and filtered else [])

    body_html = text_to_html(body)
    return Email(
        message_id=f"<demo-received-{index}-{uuid.uuid4().hex[:10]}@mailflow.app>",
        sender=address,
        sender_name=name,
        recipients=[DEMO_ACCOUNT],
        cc=[],
        bcc=[],
        subject=subject,
        body_text=body,
        body_html=body_html,
        snippet=make_snippet(body),
        received_at=received_at,
        sent_at=None,
        created_at=received_at,
        direction="received",
        status="received",
        is_read=is_read,
        is_important=important,
        is_archived=archived,
        archived_at=received_at + timedelta(hours=3) if archived else None,
        category=category,
        has_attachment=has_attachment,
        attachments=attachments,
        folder="Archive" if archived else "INBOX",
        processed_at=received_at + timedelta(minutes=4) if processed else None,
        is_filtered=filtered,
        matched_rules=matched_rules,
        is_demo=True,
    )


def _build_sent(rng: random.Random, index: int, now: datetime) -> tuple[Email, str]:
    days_ago = int((rng.random() ** 1.35) * 80)
    sent_at = now - timedelta(days=days_ago, hours=rng.randint(0, 8), minutes=rng.randint(0, 59))
    if index < 6:
        sent_at = now - timedelta(hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
    subject = _pick(rng, SENT_SUBJECTS)
    body = _pick(rng, SENT_BODIES)
    recipients = [rng.choice(RECIPIENTS)]
    if rng.random() < 0.25:
        recipients.append(rng.choice([r for r in RECIPIENTS if r not in recipients]))
    cc = [rng.choice(RECIPIENTS)] if rng.random() < 0.12 else []
    has_attachment = rng.random() < 0.24
    attachments = [dict(_pick(rng, ATTACHMENTS))] if has_attachment else []
    status = "sent"
    error = ""
    if index % 19 == 0:
        status = "failed"
        error = "Refus simulé du serveur SMTP (adresse destinataire invalide)."
    elif index % 31 == 0:
        status = "pending"
    elif index % 37 == 0:
        status = "draft"
    category = classify_category(subject, body)

    email = Email(
        message_id=f"<demo-sent-{index}-{uuid.uuid4().hex[:10]}@mailflow.app>",
        sender=DEMO_ACCOUNT,
        sender_name="Moi",
        recipients=recipients,
        cc=cc,
        bcc=[],
        subject=subject,
        body_text=body,
        body_html=text_to_html(body),
        snippet=make_snippet(body),
        sent_at=sent_at,
        received_at=None,
        created_at=sent_at,
        direction="sent",
        status=status,
        is_read=True,
        category=category,
        has_attachment=has_attachment,
        attachments=attachments,
        folder="Sent",
        processed_at=sent_at,
        is_filtered=False,
        is_demo=True,
    )
    return email, error


def seed_default_rules() -> None:
    with session_scope() as session:
        if session.query(FilterRule).count() == 0:
            session.add_all(
                [
                    FilterRule(
                        name="Archiver les factures",
                        conditions=[{"field": "subject", "operator": "contains", "value": "facture"}],
                        actions={"category": "Factures", "archive": True, "folder": "Factures"},
                        priority=10,
                    ),
                    FilterRule(
                        name="Prioriser les urgences",
                        conditions=[{"field": "subject", "operator": "regex", "value": "urgent|asap|immédiat"}],
                        actions={
                            "category": "Important",
                            "mark_read": True,
                            "mark_important": True,
                            "trigger_alert": True,
                        },
                        priority=5,
                    ),
                    FilterRule(
                        name="Classer les projets",
                        conditions=[{"field": "subject", "operator": "regex", "value": "projet|sprint|deadline"}],
                        actions={"category": "Projets"},
                        priority=20,
                    ),
                    FilterRule(
                        name="Notifications GitHub",
                        conditions=[{"field": "sender", "operator": "contains", "value": "github.com"}],
                        actions={"category": "Notifications", "mark_read": True},
                        priority=30,
                    ),
                ]
            )
        if session.query(AlertRule).filter(AlertRule.is_system.is_(False)).count() == 0:
            session.add_all(
                [
                    AlertRule(
                        name="Mots-clés urgents",
                        conditions=[{"field": "subject", "operator": "regex", "value": "urgent|asap|immédiat"}],
                        alert_recipient=DEMO_ACCOUNT,
                        alert_subject="🚨 Urgent : {{subject}}",
                        alert_message="Un email urgent vient d'arriver.\n\nDe : {{sender_name}} <{{sender}}>\nSujet : {{subject}}\n\n{{snippet}}",
                    ),
                    AlertRule(
                        name="Nouvelle facture",
                        conditions=[{"field": "subject", "operator": "contains", "value": "facture"}],
                        alert_recipient=DEMO_ACCOUNT,
                        alert_subject="Nouvelle facture : {{subject}}",
                        alert_message="Une facture a été reçue de {{sender_name}}.\n\nSujet : {{subject}}\nCatégorie : {{category}}",
                    ),
                    AlertRule(
                        name="Expéditeur VIP",
                        conditions=[{"field": "sender", "operator": "contains", "value": "camille.martin"}],
                        alert_recipient=DEMO_ACCOUNT,
                        alert_subject="Message de Camille : {{subject}}",
                        alert_message="Camille Martin vous a écrit.\n\n{{snippet}}",
                    ),
                    AlertRule(
                        name="Pièce jointe PDF",
                        conditions=[{"field": "attachment_ext", "operator": "has_extension", "value": "pdf"}],
                        alert_recipient=DEMO_ACCOUNT,
                        alert_subject="PDF reçu : {{subject}}",
                        alert_message="Un email avec une pièce jointe PDF est arrivé de {{sender}}.\n\n{{snippet}}",
                    ),
                ]
            )


def seed_alert_events(emails: list[Email]) -> None:
    with session_scope() as session:
        rules = (
            session.query(AlertRule)
            .filter(AlertRule.is_active.is_(True), AlertRule.is_system.is_(False))
            .all()
        )
        received = [email for email in emails if email.direction == "received"]
        for rule in rules:
            matches = [email for email in received if conditions_match(email, rule.conditions or [])]
            for email in matches[:3]:
                exists = (
                    session.query(AlertEvent)
                    .filter(AlertEvent.rule_id == rule.id, AlertEvent.email_id == email.id)
                    .first()
                )
                if exists:
                    continue
                triggered = (email.received_at or datetime.now()) + timedelta(minutes=2)
                session.add(
                    AlertEvent(
                        rule_id=rule.id,
                        email_id=email.id,
                        triggered_at=triggered,
                        status="simulated",
                        detail=f"Destinataire : {DEMO_ACCOUNT} (démo)",
                    )
                )
                rule.trigger_count = (rule.trigger_count or 0) + 1
                rule.last_triggered_at = triggered


def seed_automation_runs() -> None:
    now = datetime.now()
    with session_scope() as session:
        if session.query(AutomationRun).count() > 0:
            return
        for index in range(6):
            started = now - timedelta(hours=index * 3 + 1, minutes=12)
            session.add(
                AutomationRun(
                    started_at=started,
                    finished_at=started + timedelta(seconds=8 + index),
                    status="success",
                    trigger="scheduler" if index else "manual",
                    synced=2 + index,
                    filtered=3 + index,
                    archived=1 + (index % 2),
                    alerts=1 + (index % 3),
                    detail="Exécution de démonstration.",
                )
            )


def seed_demo_data(reset: bool = False) -> dict:
    if reset:
        with session_scope() as session:
            session.query(AlertEvent).delete()
            session.query(EmailLog).delete()
            session.query(AutomationRun).delete()
            session.query(Email).delete()
            session.query(FilterRule).delete()
            session.query(AlertRule).delete()
    else:
        session = get_session()
        try:
            existing = session.query(Email.id).first()
            if existing is not None:
                email_archiver.ensure_default_categories()
                seed_default_rules()
                return {"success": True, "message": "Les données de démonstration sont déjà chargées.", "created": 0}
        finally:
            session.close()

    email_archiver.ensure_default_categories()
    with session_scope() as session:
        account = session.query(EmailAccount).filter(EmailAccount.email_address == DEMO_ACCOUNT).first()
        if account is None:
            session.add(
                EmailAccount(
                    email_address=DEMO_ACCOUNT,
                    display_name="Compte démonstration",
                    provider="demo",
                    is_default=True,
                )
            )
    seed_default_rules()

    rng = random.Random(20261127)
    now = datetime.now()
    emails: list[Email] = []
    with session_scope() as session:
        for index in range(170):
            if rng.random() < 0.64:
                emails.append(_build_received(rng, index, now))
            else:
                email, _error = _build_sent(rng, index, now)
                emails.append(email)
        session.add_all(emails)
        session.flush()

        # Les logs d'envoi sont créés après l'attribution des identifiants.
        for email in emails:
            if email.direction != "sent" or email.status == "draft":
                continue
            for recipient in email.recipients or []:
                session.add(
                    EmailLog(
                        email_id=email.id,
                        recipient=recipient,
                        subject=email.subject,
                        status=email.status,
                        sent_at=email.sent_at or now,
                        error_message="Refus simulé du serveur SMTP."
                        if email.status == "failed"
                        else "",
                        mode="demo",
                        created_at=email.sent_at or now,
                    )
                )

        # Garantit une boîte de réception vivante pour la démonstration.
        latest_received = (
            session.query(Email)
            .filter(Email.direction == "received")
            .order_by(Email.received_at.desc())
            .limit(7)
            .all()
        )
        for email in latest_received:
            email.is_read = False
            email.is_archived = False
            email.archived_at = None
            email.folder = "INBOX"

    seed_alert_events(emails)
    seed_automation_runs()
    return {"success": True, "message": "Jeu de démonstration chargé (170 emails).", "created": len(emails)}


def simulate_incoming_emails(count: int | None = None) -> int:
    """Ajoute 1 à 2 emails simulés, comme le ferait une synchronisation IMAP."""
    if not settings_service.demo_mode_enabled():
        return 0
    rng = random.Random()
    now = datetime.now()
    count = count or rng.choice([1, 1, 2])
    created = 0
    with session_scope() as session:
        for _ in range(count):
            name, address, category = _pick(rng, CONTACTS)
            if rng.random() < 0.1:
                category = "Important"
            subject = _pick(rng, SUBJECTS.get(category, SUBJECTS["Autre"])).format(
                n=rng.randint(200, 999), month=_month_label(rng.randint(0, 3))
            )
            body = _pick(rng, BODIES.get(category, BODIES["Autre"]))
            has_attachment = rng.random() < 0.18
            session.add(
                Email(
                    message_id=f"<demo-sync-{uuid.uuid4().hex}@mailflow.app>",
                    sender=address,
                    sender_name=name,
                    recipients=[DEMO_ACCOUNT],
                    cc=[],
                    bcc=[],
                    subject=subject,
                    body_text=body,
                    body_html=text_to_html(body),
                    snippet=make_snippet(body),
                    received_at=now - timedelta(minutes=rng.randint(0, 40)),
                    created_at=now,
                    direction="received",
                    status="received",
                    is_read=False,
                    category=category,
                    has_attachment=has_attachment,
                    attachments=[dict(_pick(rng, ATTACHMENTS))] if has_attachment else [],
                    folder="INBOX",
                    is_demo=True,
                )
            )
            created += 1
    return created


def demo_status() -> dict:
    session = get_session()
    try:
        return {
            "demo_mode": settings_service.demo_mode_enabled(),
            "emails": session.query(Email).count(),
            "received": session.query(Email).filter(Email.direction == "received").count(),
            "sent": session.query(Email).filter(Email.direction == "sent").count(),
            "rules": session.query(FilterRule).count(),
            "alerts": session.query(AlertRule).filter(AlertRule.is_system.is_(False)).count(),
        }
    finally:
        session.close()


def reset_demo_data() -> dict:
    result = seed_demo_data(reset=True)
    from services import statistics_service

    statistics_service.invalidate_cache()
    return result
