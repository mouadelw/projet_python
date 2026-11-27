"""Callbacks de l'automatisation et des alertes."""

from __future__ import annotations

from datetime import datetime

import dash_bootstrap_components as dbc
from dash import ALL, Input, Output, State, ctx, html, no_update
from dateutil import parser as date_parser

from database.db import session_scope
from database.models import AlertRule
from services import (
    email_alerts,
    email_filter,
    email_scheduler,
    settings_service,
    statistics_service,
)
from utils.dates import format_date
from utils.ui import badge, empty_state, icon, status_badge, toast_payload
from utils.validation import is_valid_email

CONDITION_TYPES = [
    {"label": "Le corps contient un mot-clé", "value": "keyword"},
    {"label": "Le sujet contient", "value": "subject"},
    {"label": "L'expéditeur contient", "value": "sender"},
    {"label": "Le sujet correspond à une regex", "value": "regex"},
    {"label": "Contient une pièce jointe de type", "value": "attachment"},
]

DEFAULT_SUBJECT = "Alerte MailFlow : {{subject}}"
DEFAULT_MESSAGE = (
    "Alerte déclenchée par MailFlow.\n\nDe : {{sender_name}} <{{sender}}>\n"
    "Sujet : {{subject}}\n\n{{snippet}}"
)


def _fmt(value, with_time: bool = True) -> str:
    if not value:
        return "—"
    try:
        parsed = date_parser.parse(str(value))
    except (ValueError, TypeError, OverflowError):
        return str(value)
    return format_date(parsed, with_time=with_time)


def _condition_type(condition: dict) -> str:
    field = condition.get("field")
    operator = condition.get("operator")
    if field == "attachment_ext":
        return "attachment"
    if field == "body":
        return "keyword"
    if field == "subject":
        return "regex" if operator == "regex" else "subject"
    if field == "sender":
        return "sender"
    return "keyword"


def _build_conditions(cond_type: str, value: str, sender_filter: str) -> list[dict]:
    value = (value or "").strip()
    conditions = []
    if cond_type == "keyword":
        conditions.append({"field": "body", "operator": "contains", "value": value})
    elif cond_type == "subject":
        conditions.append({"field": "subject", "operator": "contains", "value": value})
    elif cond_type == "sender":
        conditions.append({"field": "sender", "operator": "contains", "value": value})
    elif cond_type == "regex":
        conditions.append({"field": "subject", "operator": "regex", "value": value})
    elif cond_type == "attachment":
        conditions.append(
            {"field": "attachment_ext", "operator": "has_extension", "value": (value or "pdf").lstrip(".")}
        )
    sender_filter = (sender_filter or "").strip()
    if sender_filter and cond_type != "sender":
        conditions.append({"field": "sender", "operator": "contains", "value": sender_filter})
    return conditions


def _alert_card(rule: dict):
    active = rule.get("is_active", True)
    return html.Div(
        [
            html.Div(icon("bell"), className="mf-rule-icon"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(rule.get("name") or "Alerte sans nom", className="mf-rule-name"),
                            badge("Active", "success", dot=True) if active else badge("Inactive", "neutral", dot=True),
                            badge(f"{rule.get('trigger_count', 0)} déclenchement(s)", "info"),
                        ],
                        className="mf-rule-title-row",
                    ),
                    html.Div(email_filter.conditions_to_text(rule.get("conditions") or []), className="mf-rule-conditions"),
                    html.Div(
                        [
                            html.Span([icon("envelope-at"), f" {rule.get('alert_recipient') or '—'}"]),
                            html.Span(
                                [
                                    icon("clock-history"),
                                    f" Dernière : {_fmt(rule.get('last_triggered_at'))}",
                                ]
                            ),
                        ],
                        className="mf-rule-meta",
                    ),
                ],
                className="mf-rule-main",
            ),
            html.Div(
                [
                    html.Button(
                        icon("pencil"),
                        id={"type": "alert-edit", "id": rule["id"]},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                        title="Modifier",
                    ),
                    html.Button(
                        icon("pause" if active else "play"),
                        id={"type": "alert-toggle", "id": rule["id"]},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                        title="Désactiver" if active else "Activer",
                    ),
                    html.Button(
                        icon("trash"),
                        id={"type": "alert-delete", "id": rule["id"]},
                        n_clicks=0,
                        className="btn btn-sm btn-danger-soft",
                        title="Supprimer",
                    ),
                ],
                className="mf-rule-controls",
            ),
        ],
        className=f"mf-rule-card {'is-inactive' if not active else ''}",
    )


def _events_table(events: list[dict]):
    if not events:
        return empty_state("Aucun événement", "Les alertes déclenchées apparaîtront ici.", "bell-slash", compact=True)
    rows = []
    for event in events:
        rows.append(
            html.Tr(
                [
                    html.Td(event.get("rule_name"), className="mf-cell-main"),
                    html.Td(
                        [
                            html.Div(event.get("email_subject"), className="mf-cell-main"),
                            html.Div(event.get("sender"), className="mf-cell-muted"),
                        ]
                    ),
                    html.Td(status_badge(event.get("status", "sent"))),
                    html.Td(_fmt(event.get("triggered_at"))),
                ]
            )
        )
    return dbc.Table(
        [
            html.Thead(html.Tr([html.Th("Règle"), html.Th("Email"), html.Th("Statut"), html.Th("Déclenchée le")])),
            html.Tbody(rows),
        ],
        className="mf-table",
        borderless=True,
        hover=True,
    )


def _runs_table(runs: list[dict]):
    if not runs:
        return empty_state("Aucune exécution", "Lancez l'automatisation pour créer un historique.", "clock-history", compact=True)
    rows = []
    tones = {"success": "success", "partial": "warning", "failed": "danger", "running": "info"}
    for run in runs:
        rows.append(
            html.Tr(
                [
                    html.Td(_fmt(run.get("started_at"))),
                    html.Td(run.get("trigger", "—")),
                    html.Td(badge(run.get("status", "—"), tones.get(run.get("status"), "neutral"), dot=True)),
                    html.Td(str(run.get("synced", 0))),
                    html.Td(str(run.get("filtered", 0))),
                    html.Td(str(run.get("archived", 0))),
                    html.Td(str(run.get("alerts", 0))),
                ]
            )
        )
    return dbc.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Démarrée"),
                        html.Th("Déclencheur"),
                        html.Th("Statut"),
                        html.Th("Synchro"),
                        html.Th("Filtrés"),
                        html.Th("Archivés"),
                        html.Th("Alertes"),
                    ]
                )
            ),
            html.Tbody(rows),
        ],
        className="mf-table",
        borderless=True,
        hover=True,
    )


def register(app):
    @app.callback(
        Output("auto-state-dot", "className"),
        Output("auto-state-text", "children"),
        Output("auto-state-badge", "children"),
        Output("auto-last-run", "children"),
        Output("auto-next-run", "children"),
        Output("auto-interval-display", "children"),
        Output("auto-mode-display", "children"),
        Output("auto-stat-processed", "children"),
        Output("auto-stat-filtered", "children"),
        Output("auto-stat-archived", "children"),
        Output("auto-stat-alerts", "children"),
        Input("auto-interval-tick", "n_intervals"),
        Input("auto-refresh", "data"),
        Input("url", "pathname"),
    )
    def update_scheduler(_tick, _refresh, _path):
        status = email_scheduler.scheduler_status()
        running = bool(status.get("running"))
        last_run = status.get("last_run") or {}
        automation = statistics_service.automation_stats()
        alerts = email_alerts.alert_stats()
        return (
            f"mf-status-dot {'is-running' if running else 'is-stopped'}",
            "En marche" if running else "Arrêté",
            badge("Planificateur actif", "success", dot=True)
            if running
            else badge("Planificateur arrêté", "neutral", dot=True),
            _fmt(last_run.get("started_at")),
            _fmt(status.get("next_run")),
            f"{status.get('interval', 0)} min",
            "Gmail (SMTP + IMAP SSL)",
            str(automation.get("processed", 0)),
            str(automation.get("filtered", 0)),
            str(automation.get("archived", 0)),
            str(alerts.get("total", 0)),
        )

    @app.callback(
        Output("alert-rules-list", "children"),
        Input("auto-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_alert_rules(_refresh, _path):
        rules = email_alerts.list_alert_rules()
        if not rules:
            return empty_state(
                "Aucune règle d'alerte",
                "Créez une alerte pour être prévenu des emails importants.",
                "bell",
                compact=True,
            )
        return html.Div([_alert_card(rule) for rule in rules], className="mf-rule-list")

    @app.callback(
        Output("alert-events-table", "children"),
        Input("auto-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_alert_events(_refresh, _path):
        return _events_table(email_alerts.list_alert_events(20))

    @app.callback(
        Output("auto-runs-table", "children"),
        Input("auto-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_runs(_refresh, _path):
        return _runs_table(email_scheduler.last_runs(8))

    @app.callback(
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("auto-start", "n_clicks"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def start_automation(_n, refresh):
        status = email_scheduler.start_scheduler()
        return (refresh or 0) + 1, toast_payload(
            f"Planificateur démarré (intervalle {status.get('interval')} min).",
            "success",
            "Automatisation",
        )

    @app.callback(
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("auto-stop", "n_clicks"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def stop_automation(_n, refresh):
        email_scheduler.stop_scheduler()
        return (refresh or 0) + 1, toast_payload("Planificateur arrêté.", "warning", "Automatisation")

    @app.callback(
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("auto-save-interval", "n_clicks"),
        State("auto-interval", "value"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def save_interval(_n, interval, refresh):
        try:
            value = max(1, min(1440, int(interval or 15)))
        except (TypeError, ValueError):
            return no_update, toast_payload("Intervalle invalide (1 à 1440 minutes).", "danger")
        settings_service.set_settings({"sync_interval_minutes": value})
        if email_scheduler.scheduler_status().get("running"):
            email_scheduler.start_scheduler(value)
        return (refresh or 0) + 1, toast_payload(
            f"Intervalle enregistré : {value} minute(s).", "success", "Automatisation"
        )

    @app.callback(
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("auto-run-now", "n_clicks"),
        Input("auto-run-now-top", "n_clicks"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def run_now(_n, _n_top, refresh):
        result = email_scheduler.run_automation(trigger="manual")
        kind = "success" if result.get("success") else ("warning" if result.get("busy") else "danger")
        return (refresh or 0) + 1, toast_payload(result.get("message", ""), kind, "Automatisation")

    # ---- Éditeur d'alerte ----
    @app.callback(
        Output("alert-modal", "is_open"),
        Output("alert-name", "value"),
        Output("alert-recipient", "value"),
        Output("alert-cond-type", "value"),
        Output("alert-cond-value", "value"),
        Output("alert-sender-filter", "value"),
        Output("alert-subject", "value"),
        Output("alert-message", "value"),
        Output("alert-active", "value"),
        Output("alert-edit-id", "data"),
        Input("alert-new", "n_clicks"),
        Input({"type": "alert-edit", "id": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def open_alert_editor(_new, _edits):
        triggered = ctx.triggered_id
        if triggered == "alert-new" or not isinstance(triggered, dict):
            return (
                True,
                "",
                settings_service.default_account(),
                "keyword",
                "",
                "",
                DEFAULT_SUBJECT,
                DEFAULT_MESSAGE,
                True,
                None,
            )
        rule = next((item for item in email_alerts.list_alert_rules() if item["id"] == int(triggered["id"])), None)
        if rule is None:
            return (no_update,) * 10
        conditions = rule.get("conditions") or []
        sender_condition = next((c for c in conditions if c.get("field") == "sender"), None)
        main_condition = next((c for c in conditions if c is not sender_condition), conditions[0] if conditions else {})
        if not main_condition:
            main_condition = sender_condition or {}
        cond_type = _condition_type(main_condition) if main_condition else "keyword"
        sender_filter = ""
        if sender_condition and cond_type != "sender":
            sender_filter = sender_condition.get("value", "")
        return (
            True,
            rule.get("name", ""),
            rule.get("alert_recipient", ""),
            cond_type,
            main_condition.get("value", "") if main_condition else "",
            sender_filter,
            rule.get("alert_subject") or DEFAULT_SUBJECT,
            rule.get("alert_message") or DEFAULT_MESSAGE,
            bool(rule.get("is_active", True)),
            rule["id"],
        )

    @app.callback(
        Output("alert-modal", "is_open", allow_duplicate=True),
        Input("alert-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_alert_editor(_n):
        return False

    @app.callback(
        Output("alert-modal", "is_open", allow_duplicate=True),
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("alert-save", "n_clicks"),
        State("alert-edit-id", "data"),
        State("alert-name", "value"),
        State("alert-recipient", "value"),
        State("alert-cond-type", "value"),
        State("alert-cond-value", "value"),
        State("alert-sender-filter", "value"),
        State("alert-subject", "value"),
        State("alert-message", "value"),
        State("alert-active", "value"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def save_alert(
        _n,
        edit_id,
        name,
        recipient,
        cond_type,
        cond_value,
        sender_filter,
        subject,
        message,
        active,
        refresh,
    ):
        name = (name or "").strip()
        if not name:
            return True, no_update, toast_payload("Le nom de l'alerte est obligatoire.", "danger")
        cond_value = (cond_value or "").strip()
        if cond_type != "attachment" and not cond_value:
            return True, no_update, toast_payload("Renseignez la valeur de la condition.", "danger")
        if cond_type == "regex":
            ok, error = email_filter.validate_regex(cond_value)
            if not ok:
                return True, no_update, toast_payload(error, "danger")
        recipient = (recipient or "").strip() or settings_service.default_account()
        if not is_valid_email(recipient):
            return True, no_update, toast_payload("L'adresse du destinataire de l'alerte est invalide.", "danger")
        conditions = _build_conditions(cond_type, cond_value, sender_filter)
        if not conditions:
            return True, no_update, toast_payload("Ajoutez une condition valide.", "danger")

        with session_scope() as session:
            if edit_id:
                rule = session.get(AlertRule, int(edit_id))
                if rule is None:
                    return True, no_update, toast_payload("Règle d'alerte introuvable.", "danger")
            else:
                rule = AlertRule()
                session.add(rule)
            rule.name = name[:160]
            rule.conditions = conditions
            rule.alert_recipient = recipient
            rule.alert_subject = (subject or DEFAULT_SUBJECT)[:255]
            rule.alert_message = message or DEFAULT_MESSAGE
            rule.is_active = bool(active)
            if edit_id is None:
                rule.is_system = False

        return False, (refresh or 0) + 1, toast_payload(f"Alerte « {name} » enregistrée.", "success")

    @app.callback(
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input({"type": "alert-toggle", "id": ALL}, "n_clicks"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def toggle_alert(_clicks, refresh):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        with session_scope() as session:
            rule = session.get(AlertRule, int(triggered["id"]))
            if rule is None:
                return no_update, toast_payload("Règle d'alerte introuvable.", "danger")
            rule.is_active = not rule.is_active
            state = "activée" if rule.is_active else "désactivée"
            name = rule.name
        return (refresh or 0) + 1, toast_payload(f"Alerte « {name} » {state}.", "success")

    @app.callback(
        Output("alert-delete-dialog", "displayed"),
        Output("alert-delete-id", "data"),
        Input({"type": "alert-delete", "id": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_delete_alert(_clicks):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        return True, int(triggered["id"])

    @app.callback(
        Output("alert-delete-dialog", "displayed", allow_duplicate=True),
        Output("auto-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Output("alert-delete-id", "data", allow_duplicate=True),
        Input("alert-delete-dialog", "submit_n_clicks"),
        State("alert-delete-id", "data"),
        State("auto-refresh", "data"),
        prevent_initial_call=True,
    )
    def delete_alert(_n, rule_id, refresh):
        if not rule_id:
            return False, no_update, no_update, None
        with session_scope() as session:
            rule = session.get(AlertRule, int(rule_id))
            if rule is not None and not rule.is_system:
                session.delete(rule)
        return False, (refresh or 0) + 1, toast_payload("Règle d'alerte supprimée.", "success"), None
