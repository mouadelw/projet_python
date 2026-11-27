"""Callbacks de la configuration Gmail et des catégories."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import ALL, Input, Output, State, ctx, html, no_update
from sqlalchemy import func

from database.db import get_session, session_scope
from database.models import Email, EmailCategory
from services import email_receiver, email_scheduler, email_sender, settings_service
from services.settings_service import IMAPConfig, SMTPConfig
from utils.ui import badge, icon, toast_payload
from utils.validation import is_valid_email


def _pass_state(is_set: bool) -> str:
    return (
        "Mot de passe enregistré et chiffré. Laisser vide pour le conserver."
        if is_set
        else "Aucun mot de passe enregistré. Saisissez un mot de passe d'application Google."
    )


def _status_box(ok: bool, message: str):
    return (
        [icon("check2-circle" if ok else "exclamation-octagon"), html.Span(message)],
        f"mf-status-box {'is-ok' if ok else 'is-error'}",
    )


def _category_rows():
    session = get_session()
    try:
        categories = session.query(EmailCategory).order_by(EmailCategory.is_default.desc(), EmailCategory.name).all()
        usage = {
            name: count
            for name, count in session.query(Email.category, func.count(Email.id)).group_by(Email.category).all()
        }
        rows = []
        for category in categories:
            count = int(usage.get(category.name, 0))
            rows.append(
                html.Div(
                    [
                        html.Span(className="mf-category-swatch", style={"background": category.color}),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Span(category.name, className="mf-category-name"),
                                        badge("Par défaut", "neutral") if category.is_default else None,
                                        badge(f"{count} email(s)", "info") if count else None,
                                    ],
                                    className="mf-inline",
                                    style={"gap": "6px"},
                                ),
                                html.Div(category.description or "", className="mf-category-desc"),
                            ],
                            style={"flex": "1"},
                        ),
                        html.Button(
                            icon("trash"),
                            id={"type": "settings-cat-delete", "id": category.id},
                            n_clicks=0,
                            className="btn btn-sm btn-danger-soft",
                            disabled=category.is_default or count > 0,
                            title="Catégorie par défaut ou utilisée"
                            if (category.is_default or count > 0)
                            else "Supprimer",
                        ),
                    ],
                    className="mf-category-row",
                )
            )
        return rows
    finally:
        session.close()


def _smtp_form_config(address: str, password: str) -> SMTPConfig:
    existing = settings_service.get_smtp_config()
    return SMTPConfig(
        host=settings_service.GMAIL_SMTP_HOST,
        port=settings_service.GMAIL_SMTP_PORT,
        username=(address or existing.username).strip(),
        password="".join((password or existing.password).split()),
        use_tls=True,
        use_ssl=False,
        from_address=(address or existing.username).strip(),
    )


def _imap_form_config(address: str, password: str) -> IMAPConfig:
    existing = settings_service.get_imap_config()
    return IMAPConfig(
        host=settings_service.GMAIL_IMAP_HOST,
        port=settings_service.GMAIL_IMAP_PORT,
        username=(address or existing.username).strip(),
        password="".join((password or existing.password).split()),
        use_ssl=True,
    )


def register(app):
    @app.callback(
        Output("settings-gmail-address", "value"),
        Output("settings-gmail-password", "value"),
        Output("settings-gmail-password-state", "children"),
        Output("settings-sync-interval", "value"),
        Output("settings-signature", "value"),
        Output("settings-cat-name", "value"),
        Output("settings-cat-color", "value"),
        Output("settings-cat-desc", "value"),
        Input("url", "pathname"),
    )
    def load_settings(_path):
        data = settings_service.get_public_settings()
        account = data.get("smtp_username") or data.get("imap_username") or ""
        password_is_set = bool(data.get("smtp_password_set") or data.get("imap_password_set"))
        return (
            account,
            "",
            _pass_state(password_is_set),
            settings_service.get_sync_interval(),
            data.get("signature", ""),
            "",
            "#2563eb",
            "",
        )

    @app.callback(
        Output("settings-categories", "children"),
        Input("settings-categories-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_categories(_refresh, _path):
        return _category_rows()

    @app.callback(
        Output("settings-smtp-status", "children"),
        Output("settings-smtp-status", "className"),
        Output("toast-store", "data", allow_duplicate=True),
        Input("settings-test-smtp", "n_clicks"),
        State("settings-gmail-address", "value"),
        State("settings-gmail-password", "value"),
        prevent_initial_call=True,
    )
    def test_smtp(_n, address, password):
        config = _smtp_form_config(address or "", password or "")
        ok, message = email_sender.test_smtp_connection(config)
        children, class_name = _status_box(ok, message)
        return children, class_name, toast_payload(message, "success" if ok else "danger", "Test SMTP")

    @app.callback(
        Output("settings-imap-status", "children"),
        Output("settings-imap-status", "className"),
        Output("toast-store", "data", allow_duplicate=True),
        Input("settings-test-imap", "n_clicks"),
        State("settings-gmail-address", "value"),
        State("settings-gmail-password", "value"),
        prevent_initial_call=True,
    )
    def test_imap(_n, address, password):
        config = _imap_form_config(address or "", password or "")
        ok, message = email_receiver.test_imap_connection(config)
        children, class_name = _status_box(ok, message)
        return children, class_name, toast_payload(message, "success" if ok else "danger", "Test IMAP")

    @app.callback(
        Output("toast-store", "data", allow_duplicate=True),
        Output("settings-gmail-password-state", "children", allow_duplicate=True),
        Output("settings-gmail-password", "value", allow_duplicate=True),
        Input("settings-save", "n_clicks"),
        State("settings-gmail-address", "value"),
        State("settings-gmail-password", "value"),
        State("settings-sync-interval", "value"),
        State("settings-signature", "value"),
        prevent_initial_call=True,
    )
    def save_settings(_n, address, password, interval, signature):
        address = (address or "").strip().lower()
        if not is_valid_email(address):
            return (
                toast_payload("Saisissez une adresse Gmail valide.", "danger"),
                no_update,
                no_update,
            )
        try:
            interval = max(1, min(1440, int(interval or 15)))
        except (TypeError, ValueError):
            return toast_payload("L'intervalle doit être compris entre 1 et 1440 minutes.", "danger"), no_update, no_update

        values = {
            "smtp_host": settings_service.GMAIL_SMTP_HOST,
            "smtp_port": settings_service.GMAIL_SMTP_PORT,
            "smtp_username": address,
            "smtp_use_tls": True,
            "smtp_use_ssl": False,
            "imap_host": settings_service.GMAIL_IMAP_HOST,
            "imap_port": settings_service.GMAIL_IMAP_PORT,
            "imap_username": address,
            "imap_use_ssl": True,
            "sync_interval_minutes": interval,
            "signature": signature or "",
        }
        if password and password.strip():
            normalized_password = "".join(password.split())
            values["smtp_password"] = normalized_password
            values["imap_password"] = normalized_password
        settings_service.set_settings(values)
        state = email_scheduler.scheduler_status()
        if state.get("running"):
            email_scheduler.start_scheduler(interval)
        return (
            toast_payload("Réglages Gmail enregistrés. La livraison réelle doit être confirmée par le destinataire.", "success", "Réglages"),
            _pass_state(bool(password) or settings_service.credentials_status()["smtp_configured"]),
            "",
        )

    @app.callback(
        Output("toast-store", "data", allow_duplicate=True),
        Output("settings-categories-refresh", "data", allow_duplicate=True),
        Output("settings-cat-name", "value", allow_duplicate=True),
        Output("settings-cat-color", "value", allow_duplicate=True),
        Output("settings-cat-desc", "value", allow_duplicate=True),
        Input("settings-cat-add", "n_clicks"),
        State("settings-cat-name", "value"),
        State("settings-cat-color", "value"),
        State("settings-cat-desc", "value"),
        State("settings-categories-refresh", "data"),
        prevent_initial_call=True,
    )
    def add_category(_n, name, color, description, refresh):
        name = (name or "").strip()
        if not name:
            return toast_payload("Le nom de la catégorie est obligatoire.", "danger"), no_update, no_update, no_update, no_update
        with session_scope() as session:
            existing = session.query(EmailCategory).filter(EmailCategory.name == name).first()
            if existing is not None:
                return toast_payload("Cette catégorie existe déjà.", "warning"), no_update, no_update, no_update, no_update
            session.add(
                EmailCategory(
                    name=name[:80],
                    description=(description or "")[:255],
                    color=color or "#2563eb",
                    is_default=False,
                )
            )
        return toast_payload(f"Catégorie « {name} » ajoutée.", "success"), (refresh or 0) + 1, "", "#2563eb", ""

    @app.callback(
        Output("toast-store", "data", allow_duplicate=True),
        Output("settings-categories-refresh", "data", allow_duplicate=True),
        Input({"type": "settings-cat-delete", "id": ALL}, "n_clicks"),
        State("settings-categories-refresh", "data"),
        prevent_initial_call=True,
    )
    def delete_category(_clicks, refresh):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        with session_scope() as session:
            category = session.get(EmailCategory, int(triggered["id"]))
            if category is None:
                return toast_payload("Catégorie introuvable.", "danger"), no_update
            if category.is_default:
                return toast_payload("Les catégories par défaut ne peuvent pas être supprimées.", "warning"), no_update
            used = session.query(Email).filter(Email.category == category.name).count()
            if used:
                return toast_payload("Cette catégorie est utilisée par des emails.", "warning"), no_update
            name = category.name
            session.delete(category)
        return toast_payload(f"Catégorie « {name} » supprimée.", "success"), (refresh or 0) + 1
