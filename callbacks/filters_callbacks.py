"""Callbacks des règles de filtrage (CRUD, test, application)."""

from __future__ import annotations

from datetime import datetime

import dash_bootstrap_components as dbc
from dash import ALL, Input, Output, State, ctx, dcc, html, no_update

from database.db import get_session, session_scope
from database.models import Email, FilterRule
from services import email_filter, statistics_service
from utils.dates import format_date
from utils.ui import badge, empty_state, icon, toast_payload

FIELD_OPTIONS = [
    {"label": "Expéditeur", "value": "sender"},
    {"label": "Destinataire", "value": "recipient"},
    {"label": "Sujet", "value": "subject"},
    {"label": "Corps du message", "value": "body"},
    {"label": "Date", "value": "date"},
    {"label": "Non lu", "value": "unread"},
    {"label": "Pièce jointe", "value": "attachment"},
    {"label": "Extension de pièce jointe", "value": "attachment_ext"},
    {"label": "Regex globale", "value": "regex"},
]

OPERATOR_OPTIONS = [
    {"label": "contient", "value": "contains"},
    {"label": "ne contient pas", "value": "not_contains"},
    {"label": "est égal à", "value": "equals"},
    {"label": "commence par", "value": "starts_with"},
    {"label": "se termine par", "value": "ends_with"},
    {"label": "correspond à la regex", "value": "regex"},
    {"label": "avant le", "value": "before"},
    {"label": "après le", "value": "after"},
    {"label": "est vrai", "value": "is_true"},
    {"label": "est faux", "value": "is_false"},
    {"label": "a l'extension", "value": "has_extension"},
]

ACTION_LABELS = {
    "category": "Catégorie",
    "mark_read": "Marquer lu",
    "mark_important": "Important",
    "archive": "Archiver",
    "folder": "Dossier",
    "trigger_alert": "Alerte",
}


def _condition_row(condition: dict, index: int):
    return html.Div(
        [
            html.Div(
                [
                    html.Label("Champ", className="form-label"),
                    dbc.Select(
                        id={"type": "filter-cond-field", "index": index},
                        options=FIELD_OPTIONS,
                        value=condition.get("field", "subject"),
                    ),
                ]
            ),
            html.Div(
                [
                    html.Label("Opérateur", className="form-label"),
                    dbc.Select(
                        id={"type": "filter-cond-operator", "index": index},
                        options=OPERATOR_OPTIONS,
                        value=condition.get("operator", "contains"),
                    ),
                ]
            ),
            html.Div(
                [
                    html.Label("Valeur", className="form-label"),
                    dcc.Input(
                        type="text",
                        id={"type": "filter-cond-value", "index": index},
                        value=condition.get("value", ""),
                        className="form-control mf-cond-value",
                        placeholder="Ex. facture, urgent, pdf…",
                    ),
                ]
            ),
            html.Button(
                icon("x-lg"),
                id={"type": "filter-cond-remove", "index": index},
                n_clicks=0,
                className="mf-condition-remove",
                title="Retirer cette condition",
            ),
        ],
        className="mf-condition-row",
    )


def _rule_actions(actions: dict) -> list:
    chips = []
    if actions.get("category"):
        chips.append(badge(f"→ {actions['category']}", "info"))
    if actions.get("folder"):
        chips.append(badge(f"Dossier : {actions['folder']}", "neutral"))
    if actions.get("mark_read"):
        chips.append(badge("Lu", "success"))
    if actions.get("mark_important"):
        chips.append(badge("Important", "danger"))
    if actions.get("archive"):
        chips.append(badge("Archivage", "warning"))
    if actions.get("trigger_alert"):
        chips.append(badge("Alerte", "danger"))
    return chips or [badge("Aucune action", "neutral")]


def _rule_card(rule: dict):
    active = rule.get("is_active", True)
    last = rule.get("last_matched_at")
    try:
        last_label = format_date(datetime.fromisoformat(last), with_time=True) if last else "Jamais"
    except Exception:
        last_label = "Jamais"
    return html.Div(
        [
            html.Div(icon("funnel"), className="mf-rule-icon"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(rule.get("name") or "Règle sans nom", className="mf-rule-name"),
                            badge("Active", "success", dot=True) if active else badge("Inactive", "neutral", dot=True),
                            badge(f"Priorité {rule.get('priority', 100)}", "neutral"),
                        ],
                        className="mf-rule-title-row",
                    ),
                    html.Div(email_filter.conditions_to_text(rule.get("conditions") or []), className="mf-rule-conditions"),
                    html.Div(_rule_actions(rule.get("actions") or {}), className="mf-rule-actions"),
                    html.Div(
                        [
                            html.Span([icon("check2-circle"), f" {rule.get('match_count', 0)} correspondance(s)"]),
                            html.Span([icon("clock-history"), f" Dernière : {last_label}"]),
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
                        id={"type": "filter-edit", "id": rule["id"]},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                        title="Modifier",
                    ),
                    html.Button(
                        icon("pause" if active else "play"),
                        id={"type": "filter-toggle", "id": rule["id"]},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                        title="Désactiver" if active else "Activer",
                    ),
                    html.Button(
                        icon("trash"),
                        id={"type": "filter-delete", "id": rule["id"]},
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


def _sample_from_test(sender, subject, attachment, body, unread):
    has_attachment = attachment == "pdf"
    return {
        "sender": sender or "",
        "sender_name": (sender or "").split("@")[0],
        "subject": subject or "",
        "body_text": body or "",
        "has_attachment": has_attachment,
        "attachments": [{"filename": "document.pdf", "content_type": "application/pdf"}]
        if has_attachment
        else [],
        "is_read": not bool(unread),
        "received_at": datetime.now().isoformat(),
        "direction": "received",
    }


def register(app):
    @app.callback(
        Output("filters-active-count", "children"),
        Output("filters-total-matches", "children"),
        Output("filters-total-rules", "children"),
        Output("filters-archived", "children"),
        Input("filters-refresh", "data"),
        Input("url", "pathname"),
    )
    def update_stats(_refresh, _path):
        rules = email_filter.get_rules()
        session = get_session()
        try:
            archived = (
                session.query(Email)
                .filter(Email.is_archived.is_(True), Email.is_filtered.is_(True))
                .count()
            )
        finally:
            session.close()
        return (
            str(sum(1 for rule in rules if rule.get("is_active"))),
            str(sum(int(rule.get("match_count") or 0) for rule in rules)),
            str(len(rules)),
            str(archived),
        )

    @app.callback(
        Output("filters-list", "children"),
        Input("filters-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_rules(_refresh, _path):
        rules = email_filter.get_rules()
        if not rules:
            return empty_state(
                "Aucune règle de filtrage",
                "Créez votre première règle pour classer et archiver vos emails automatiquement.",
                "funnel",
                compact=True,
            )
        return html.Div([_rule_card(rule) for rule in rules], className="mf-rule-list")

    @app.callback(
        Output("filter-modal", "is_open"),
        Output("filter-name", "value"),
        Output("filter-priority", "value"),
        Output("filter-action-category", "value"),
        Output("filter-action-folder", "value"),
        Output("filter-action-read", "value"),
        Output("filter-action-important", "value"),
        Output("filter-action-archive", "value"),
        Output("filter-action-alert", "value"),
        Output("filter-conditions-store", "data", allow_duplicate=True),
        Output("filter-edit-id", "data"),
        Input("filters-new", "n_clicks"),
        Input({"type": "filter-edit", "id": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def open_editor(_new, _edits):
        triggered = ctx.triggered_id
        if triggered == "filters-new" or not isinstance(triggered, dict):
            return (
                True,
                "",
                100,
                "",
                "",
                False,
                False,
                False,
                False,
                [{"field": "subject", "operator": "contains", "value": ""}],
                None,
            )
        rule_id = int(triggered["id"])
        rule = next((item for item in email_filter.get_rules() if item["id"] == rule_id), None)
        if rule is None:
            return (no_update,) * 11
        actions = rule.get("actions") or {}
        return (
            True,
            rule.get("name", ""),
            rule.get("priority", 100),
            actions.get("category", ""),
            actions.get("folder", ""),
            bool(actions.get("mark_read")),
            bool(actions.get("mark_important")),
            bool(actions.get("archive")),
            bool(actions.get("trigger_alert")),
            rule.get("conditions") or [],
            rule_id,
        )

    @app.callback(Output("filter-conditions", "children"), Input("filter-conditions-store", "data"))
    def render_conditions(conditions):
        if not conditions:
            return html.Div("Aucune condition. Ajoutez-en au moins une.", className="mf-conditions-empty")
        return [_condition_row(condition, index) for index, condition in enumerate(conditions)]

    @app.callback(
        Output("filter-conditions-store", "data"),
        Input("filter-add-condition", "n_clicks"),
        State("filter-conditions-store", "data"),
        prevent_initial_call=True,
    )
    def add_condition(_n, conditions):
        conditions = list(conditions or [])
        conditions.append({"field": "subject", "operator": "contains", "value": ""})
        return conditions

    @app.callback(
        Output("filter-conditions-store", "data", allow_duplicate=True),
        Input({"type": "filter-cond-remove", "index": ALL}, "n_clicks"),
        State("filter-conditions-store", "data"),
        prevent_initial_call=True,
    )
    def remove_condition(_clicks, conditions):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update
        index = triggered.get("index")
        conditions = list(conditions or [])
        if index is None or index >= len(conditions):
            return no_update
        conditions.pop(index)
        return conditions

    @app.callback(
        Output("filter-modal", "is_open", allow_duplicate=True),
        Input("filter-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_editor(_n):
        return False

    @app.callback(
        Output("filter-modal", "is_open", allow_duplicate=True),
        Output("filters-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("filter-save", "n_clicks"),
        State("filter-edit-id", "data"),
        State("filter-name", "value"),
        State("filter-priority", "value"),
        State({"type": "filter-cond-field", "index": ALL}, "value"),
        State({"type": "filter-cond-operator", "index": ALL}, "value"),
        State({"type": "filter-cond-value", "index": ALL}, "value"),
        State("filter-action-category", "value"),
        State("filter-action-folder", "value"),
        State("filter-action-read", "value"),
        State("filter-action-important", "value"),
        State("filter-action-archive", "value"),
        State("filter-action-alert", "value"),
        State("filters-refresh", "data"),
        prevent_initial_call=True,
    )
    def save_rule(
        _n,
        edit_id,
        name,
        priority,
        fields,
        operators,
        values,
        category,
        folder,
        mark_read,
        mark_important,
        archive,
        alert,
        refresh,
    ):
        name = (name or "").strip()
        if not name:
            return True, no_update, toast_payload("Le nom de la règle est obligatoire.", "danger")

        conditions = []
        for field, operator, value in zip(fields or [], operators or [], values or []):
            if not field:
                continue
            operator = operator or "contains"
            value = "" if operator in {"is_true", "is_false"} else str(value or "").strip()
            if operator not in {"is_true", "is_false"} and not value:
                continue
            if operator == "regex":
                ok, error = email_filter.validate_regex(value)
                if not ok:
                    return True, no_update, toast_payload(error, "danger")
            conditions.append({"field": field, "operator": operator, "value": value})

        if not conditions:
            return True, no_update, toast_payload("Ajoutez au moins une condition valide.", "danger")

        actions = {
            "category": (category or "").strip(),
            "folder": (folder or "").strip(),
            "mark_read": bool(mark_read),
            "mark_important": bool(mark_important),
            "archive": bool(archive),
            "trigger_alert": bool(alert),
        }
        try:
            priority_value = max(1, min(999, int(priority or 100)))
        except (TypeError, ValueError):
            priority_value = 100

        with session_scope() as session:
            if edit_id:
                rule = session.get(FilterRule, int(edit_id))
                if rule is None:
                    return True, no_update, toast_payload("Règle introuvable.", "danger")
            else:
                rule = FilterRule()
                session.add(rule)
            rule.name = name[:160]
            rule.priority = priority_value
            rule.conditions = conditions
            rule.actions = actions
            if edit_id is None:
                rule.is_active = True

        statistics_service.invalidate_cache()
        return (
            False,
            (refresh or 0) + 1,
            toast_payload(f"Règle « {name} » enregistrée.", "success"),
        )

    @app.callback(
        Output("filters-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input({"type": "filter-toggle", "id": ALL}, "n_clicks"),
        State("filters-refresh", "data"),
        prevent_initial_call=True,
    )
    def toggle_rule(_clicks, refresh):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        with session_scope() as session:
            rule = session.get(FilterRule, int(triggered["id"]))
            if rule is None:
                return no_update, toast_payload("Règle introuvable.", "danger")
            rule.is_active = not rule.is_active
            state = "activée" if rule.is_active else "désactivée"
            name = rule.name
        return (refresh or 0) + 1, toast_payload(f"Règle « {name} » {state}.", "success")

    @app.callback(
        Output("filter-delete-dialog", "displayed"),
        Output("filter-delete-id", "data"),
        Input({"type": "filter-delete", "id": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def ask_delete(_clicks):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        return True, int(triggered["id"])

    @app.callback(
        Output("filter-delete-dialog", "displayed", allow_duplicate=True),
        Output("filters-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Output("filter-delete-id", "data", allow_duplicate=True),
        Input("filter-delete-dialog", "submit_n_clicks"),
        State("filter-delete-id", "data"),
        State("filters-refresh", "data"),
        prevent_initial_call=True,
    )
    def delete_rule(_n, rule_id, refresh):
        if not rule_id:
            return False, no_update, no_update, None
        with session_scope() as session:
            rule = session.get(FilterRule, int(rule_id))
            if rule is not None:
                session.delete(rule)
        statistics_service.invalidate_cache()
        return False, (refresh or 0) + 1, toast_payload("Règle supprimée.", "success"), None

    @app.callback(
        Output("filter-test-results", "children"),
        Input("filter-test-run", "n_clicks"),
        State("filter-test-sender", "value"),
        State("filter-test-subject", "value"),
        State("filter-test-attachment", "value"),
        State("filter-test-body", "value"),
        State("filter-test-unread", "value"),
        prevent_initial_call=True,
    )
    def test_rules(_n, sender, subject, attachment, body, unread):
        sample = _sample_from_test(sender, subject, attachment, body, unread)
        results = email_filter.test_rules_against_sample(sample)
        if not results:
            return html.Div("Aucune règle active à tester.", className="mf-muted mf-small")
        rows = []
        for result in results:
            matched = result.get("matched")
            rows.append(
                html.Div(
                    [
                        icon("check2-circle" if matched else "dash-circle"),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Span(result.get("name"), className="mf-rule-name"),
                                        badge("Correspond", "success", dot=True)
                                        if matched
                                        else badge("Ne correspond pas", "neutral"),
                                    ],
                                    className="mf-rule-title-row",
                                ),
                                html.Div(result.get("conditions"), className="mf-rule-conditions"),
                            ],
                            className="mf-rule-main",
                        ),
                    ],
                    className=f"mf-test-result {'is-match' if matched else 'is-no'}",
                )
            )
        return rows

    @app.callback(
        Output("filters-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("filters-apply-now", "n_clicks"),
        State("filters-refresh", "data"),
        prevent_initial_call=True,
    )
    def apply_now(_n, refresh):
        result = email_filter.apply_rules_to_pending()
        statistics_service.invalidate_cache()
        message = (
            f"{result['processed']} email(s) traité(s) : "
            f"{result['filtered']} filtré(s), {result['archived']} archivé(s), "
            f"{result['alerts']} alerte(s)."
        )
        return (refresh or 0) + 1, toast_payload(message, "success", "Règles appliquées")
