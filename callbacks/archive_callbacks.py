"""Callbacks de la page Archives."""

from __future__ import annotations

import plotly.graph_objects as go
from dash import ALL, Input, Output, State, ctx, dcc, html, no_update

from config import BASE_DIR
from layouts.components import email_detail_body, email_row, pagination
from services import email_archiver, inbox_service, statistics_service
from utils.charts import CATEGORY_COLORS, PALETTE, empty_figure, style_figure
from utils.ui import empty_state, toast_payload

PER_PAGE = 10


def _archive_chart(categories: dict, dark: bool):
    if not categories:
        return empty_figure("Aucun email archivé pour le moment.", dark=dark, height=280)
    ordered = sorted(categories.items(), key=lambda item: item[1], reverse=True)
    names = [name for name, _ in ordered][::-1]
    values = [count for _, count in ordered][::-1]
    colors = [CATEGORY_COLORS.get(name, PALETTE[index % len(PALETTE)]) for index, name in enumerate(names)]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=names,
            orientation="h",
            marker={"color": colors, "cornerradius": 5},
            text=values,
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>%{x} email(s)<extra></extra>",
        )
    )
    fig.update_layout(margin={"l": 6, "r": 30, "t": 6, "b": 6})
    fig.update_xaxes(showgrid=True, nticks=6)
    return style_figure(fig, dark=dark, height=280)


def register(app):
    @app.callback(
        Output("archive-total", "children"),
        Output("archive-today", "children"),
        Output("archive-week", "children"),
        Output("archive-categories-count", "children"),
        Output("archive-chart", "figure"),
        Input("archive-refresh", "data"),
        Input("theme-store", "data"),
        Input("url", "pathname"),
    )
    def update_stats(_refresh, theme, _path):
        stats = email_archiver.archive_stats()
        dark = (theme or "light") == "dark"
        return (
            str(stats["total"]),
            str(stats["today"]),
            str(stats["week"]),
            str(len(stats["categories"])),
            _archive_chart(stats["categories"], dark),
        )

    @app.callback(
        Output("archive-list", "children"),
        Output("archive-pagination", "children"),
        Output("archive-page", "data"),
        Input("archive-search", "value"),
        Input("archive-category", "value"),
        Input("archive-page", "data"),
        Input("archive-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_archive(search, category, page, _refresh, _path):
        if ctx.triggered_id in {"archive-search", "archive-category"}:
            page = 1
        result = email_archiver.list_archived(
            search=search or "",
            category=category or "",
            page=page or 1,
            per_page=PER_PAGE,
        )
        if not result["items"]:
            rows = empty_state(
                "Aucun email archivé",
                "Les emails archivés par vos règles ou manuellement apparaîtront ici.",
                "archive",
                compact=True,
            )
        else:
            rows = html.Div(
                [email_row(item, prefix="archive") for item in result["items"]],
                className="mf-email-list",
            )
        return rows, pagination(result["page"], result["pages"], "archive"), result["page"]

    @app.callback(
        Output("archive-page", "data", allow_duplicate=True),
        Input({"type": "archive-page-btn", "page": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def change_page(_clicks):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update
        return triggered.get("page", 1)

    @app.callback(
        Output("archive-detail-modal", "is_open"),
        Output("archive-detail-body", "children"),
        Output("archive-selected", "data"),
        Input({"type": "archive-open", "id": ALL}, "n_clicks"),
        State("theme-store", "data"),
        prevent_initial_call=True,
    )
    def open_archive(_clicks, theme):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update, no_update
        email = inbox_service.get_email(int(triggered["id"]))
        if email is None:
            return False, no_update, None
        return (
            True,
            email_detail_body(email, dark=(theme or "light") == "dark", prefix="archive"),
            int(triggered["id"]),
        )

    @app.callback(
        Output("archive-detail-modal", "is_open", allow_duplicate=True),
        Output("archive-selected", "data", allow_duplicate=True),
        Input("archive-modal-close", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_archive(_n):
        return False, None

    @app.callback(
        Output("archive-detail-modal", "is_open", allow_duplicate=True),
        Output("archive-selected", "data", allow_duplicate=True),
        Output("archive-refresh", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input("archive-restore", "n_clicks"),
        State("archive-selected", "data"),
        State("archive-refresh", "data"),
        prevent_initial_call=True,
    )
    def restore_archive(_n, email_id, refresh):
        if email_id is None:
            return no_update, no_update, no_update, toast_payload("Sélectionnez un email.", "warning")
        result = email_archiver.restore_email(int(email_id))
        statistics_service.invalidate_cache()
        return (
            False,
            None,
            (refresh or 0) + 1,
            toast_payload(
                result.get("message", ""),
                "success" if result.get("success") else "danger",
                "Restauration",
            ),
        )

    @app.callback(
        Output("archive-download", "data"),
        Output("toast-store", "data", allow_duplicate=True),
        Input({"type": "archive-download", "email": ALL, "index": ALL}, "n_clicks"),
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
            return no_update, toast_payload("Cette pièce jointe de démonstration n'est pas stockée sur le disque.", "warning")
        path = (BASE_DIR / stored).resolve()
        upload_root = (BASE_DIR / "uploads").resolve()
        if upload_root not in path.parents or not path.exists():
            return no_update, toast_payload("Fichier inaccessible.", "danger")
        return dcc.send_file(str(path), filename=attachment.get("filename") or path.name), no_update
