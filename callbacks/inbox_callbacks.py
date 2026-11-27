"""Callbacks de la boîte de réception."""

from __future__ import annotations

from dash import ALL, Input, Output, State, ctx, dcc, html, no_update

from config import BASE_DIR
from layouts.components import email_detail_body, email_row, pagination
from services import email_archiver, email_receiver, inbox_service, statistics_service
from utils.ui import empty_state, toast_payload

PER_PAGE = 10


def _empty(text: str = "Aucun message ne correspond à vos critères."):
    return empty_state("Boîte vide", text, "inbox", compact=True)


def register(app):
    @app.callback(
        Output("inbox-list", "children"),
        Output("inbox-pagination", "children"),
        Output("inbox-summary", "children"),
        Output("inbox-page", "data"),
        Input("inbox-search", "value"),
        Input("inbox-category", "value"),
        Input("inbox-unread", "value"),
        Input("inbox-important", "value"),
        Input("inbox-page", "data"),
        Input("inbox-refresh-store", "data"),
        Input("url", "pathname"),
    )
    def render_inbox(search, category, unread, important, page, _refresh, _path):
        if ctx.triggered_id in {"inbox-search", "inbox-category", "inbox-unread", "inbox-important"}:
            page = 1
        result = inbox_service.list_emails(
            search=search or "",
            category=category or "",
            unread_only=bool(unread),
            important_only=bool(important),
            page=page or 1,
            per_page=PER_PAGE,
        )
        items = result["items"]
        if not items:
            rows = _empty(
                "Aucun email reçu ne correspond à votre recherche."
                if search or category or unread or important
                else "Synchronisez votre boîte pour récupérer des messages."
            )
        else:
            rows = html.Div([email_row(item) for item in items], className="mf-email-list")
        summary = f"{result['total']} message(s) · {result['unread']} non lu(s)"
        pages_html = pagination(result["page"], result["pages"], "inbox")
        return rows, pages_html, summary, result["page"]

    @app.callback(
        Output("inbox-page", "data", allow_duplicate=True),
        Input({"type": "inbox-page-btn", "page": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def change_page(_clicks):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update
        return triggered.get("page", 1)

    @app.callback(
        Output("inbox-refresh-store", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("inbox-refresh", "n_clicks"),
        State("inbox-refresh-store", "data"),
        prevent_initial_call=True,
    )
    def refresh_inbox(_n, refresh):
        result = email_receiver.sync_inbox()
        statistics_service.invalidate_cache()
        kind = "success" if result.get("success") else "danger"
        return (refresh or 0) + 1, toast_payload(result.get("message", ""), kind, "Synchronisation")

    @app.callback(
        Output("inbox-detail-modal", "is_open", allow_duplicate=True),
        Output("inbox-detail-body", "children", allow_duplicate=True),
        Output("inbox-selected", "data", allow_duplicate=True),
        Output("inbox-refresh-store", "data", allow_duplicate=True),
        Input({"type": "inbox-open", "id": ALL}, "n_clicks"),
        State("inbox-refresh-store", "data"),
        State("theme-store", "data"),
        prevent_initial_call=True,
    )
    def open_email(_clicks, refresh, theme):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update, no_update, no_update
        email_id = int(triggered["id"])
        inbox_service.mark_read(email_id, True)
        email = inbox_service.get_email(email_id)
        if email is None:
            return False, no_update, None, no_update
        return (
            True,
            email_detail_body(email, dark=(theme or "light") == "dark"),
            email_id,
            (refresh or 0) + 1,
        )

    @app.callback(
        Output("inbox-detail-modal", "is_open", allow_duplicate=True),
        Output("inbox-detail-body", "children", allow_duplicate=True),
        Output("inbox-selected", "data", allow_duplicate=True),
        Output("inbox-refresh-store", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Output("url", "pathname", allow_duplicate=True),
        Output("compose-prefill", "data", allow_duplicate=True),
        Input({"type": "inbox-action", "action": ALL}, "n_clicks"),
        State("inbox-selected", "data"),
        State("inbox-refresh-store", "data"),
        State("theme-store", "data"),
        prevent_initial_call=True,
    )
    def handle_action(_clicks, email_id, refresh, theme):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict) or email_id is None:
            return (no_update,) * 7
        action = triggered.get("action")
        email = inbox_service.get_email(int(email_id))
        if email is None:
            return False, no_update, None, no_update, toast_payload("Email introuvable.", "danger"), no_update, no_update

        if action == "reply":
            original = (email.get("body_text") or email.get("snippet") or "").strip()
            quoted = "\n".join(f"> {line}" for line in original.splitlines()[:20])
            prefill = {
                "to": email.get("sender", ""),
                "subject": f"Re: {email.get('subject') or '(Sans objet)'}",
                "body": f"\n\n---\nLe {(email.get('received_at') or '')[:10]}, {email.get('sender_name') or email.get('sender')} a écrit :\n{quoted}",
            }
            return (
                False,
                no_update,
                None,
                no_update,
                toast_payload("Réponse préparée dans l'éditeur.", "info"),
                "/compose",
                prefill,
            )

        if action == "toggle-read":
            result = inbox_service.mark_read(int(email_id), not email.get("is_read", False))
            updated = inbox_service.get_email(int(email_id))
            return (
                True,
                email_detail_body(updated, dark=(theme or "light") == "dark"),
                int(email_id),
                (refresh or 0) + 1,
                toast_payload(result.get("message", ""), "success" if result.get("success") else "danger"),
                no_update,
                no_update,
            )

        if action == "important":
            result = inbox_service.toggle_important(int(email_id))
            updated = inbox_service.get_email(int(email_id))
            return (
                True,
                email_detail_body(updated, dark=(theme or "light") == "dark"),
                int(email_id),
                (refresh or 0) + 1,
                toast_payload(result.get("message", ""), "success" if result.get("success") else "danger"),
                no_update,
                no_update,
            )

        if action == "archive":
            result = email_archiver.archive_email(int(email_id), "manuel")
            statistics_service.invalidate_cache()
            return (
                False,
                no_update,
                None,
                (refresh or 0) + 1,
                toast_payload(result.get("message", ""), "success" if result.get("success") else "danger"),
                no_update,
                no_update,
            )

        return (no_update,) * 7

    @app.callback(
        Output("inbox-detail-modal", "is_open", allow_duplicate=True),
        Output("inbox-selected", "data", allow_duplicate=True),
        Input("inbox-modal-close", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_modal(_n):
        return False, None

    @app.callback(
        Output("inbox-download", "data"),
        Output("toast-store", "data", allow_duplicate=True),
        Input({"type": "inbox-download", "email": ALL, "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def download_attachment(_clicks):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        email = inbox_service.get_email(int(triggered.get("email", 0)))
        if email is None:
            return no_update, toast_payload("Email introuvable.", "danger")
        attachments = email.get("attachments") or []
        index = triggered.get("index", 0)
        if index is None or index >= len(attachments):
            return no_update, toast_payload("Pièce jointe introuvable.", "danger")
        attachment = attachments[index]
        stored = attachment.get("stored_path") or ""
        if not stored:
            return no_update, toast_payload(
                "Cette pièce jointe de démonstration n'est pas stockée sur le disque.",
                "warning",
            )
        path = (BASE_DIR / stored).resolve()
        upload_root = (BASE_DIR / "uploads").resolve()
        if upload_root not in path.parents or not path.exists():
            return no_update, toast_payload("Fichier inaccessible.", "danger")
        return dcc.send_file(str(path), filename=attachment.get("filename") or path.name), no_update
