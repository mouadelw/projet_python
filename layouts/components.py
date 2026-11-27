"""Composants partagés par les pages (lignes d'email, graphiques, pagination)."""

from __future__ import annotations

from dash import dcc, html

from database.db import get_session
from database.models import EmailCategory
from utils.charts import GRAPH_CONFIG, empty_figure
from utils.dates import format_short_date
from utils.sanitizer import email_html_document, text_to_html
from utils.ui import avatar, badge, category_badge, icon, section_card, status_badge
from utils.validation import human_size


def get_category_names() -> list[str]:
    session = get_session()
    try:
        rows = session.query(EmailCategory).order_by(EmailCategory.id.asc()).all()
        names = [row.name for row in rows]
        if not names:
            names = ["Factures", "Personnel", "Travail", "Projets", "Notifications", "Important", "Autre"]
        return names
    finally:
        session.close()


def category_select_options(include_all: bool = True) -> list[dict]:
    options = [{"label": "Toutes les catégories", "value": ""}] if include_all else []
    options.extend({"label": name, "value": name} for name in get_category_names())
    return options


def status_options(include_all: bool = True) -> list[dict]:
    options = [{"label": "Tous les statuts", "value": ""}] if include_all else []
    options.extend(
        [
            {"label": "Envoyé", "value": "sent"},
            {"label": "Reçu", "value": "received"},
            {"label": "Échec", "value": "failed"},
            {"label": "En attente", "value": "pending"},
            {"label": "Brouillon", "value": "draft"},
        ]
    )
    return options


def direction_options(include_all: bool = True) -> list[dict]:
    options = [{"label": "Tous les emails", "value": ""}] if include_all else []
    options.extend(
        [
            {"label": "Emails envoyés", "value": "sent"},
            {"label": "Emails reçus", "value": "received"},
        ]
    )
    return options


def chart_card(
    title: str,
    graph_id: str,
    subtitle: str = "",
    icon_name: str = "graph-up",
    height: int = 300,
    dark: bool = False,
    class_name: str = "mf-chart-card",
):
    return section_card(
        title,
        dcc.Loading(
            dcc.Graph(
                id=graph_id,
                config=GRAPH_CONFIG,
                figure=empty_figure("Chargement des données…", dark=dark, height=height),
                style={"height": f"{height}px"},
            ),
            type="circle",
            color="#2563eb",
        ),
        subtitle=subtitle,
        icon_name=icon_name,
        class_name=class_name,
    )


def email_row(email: dict, prefix: str = "inbox"):
    sender_display = email.get("sender_name") or email.get("sender") or "Inconnu"
    subject = email.get("subject") or "(Sans objet)"
    unread = not email.get("is_read", True)
    important = email.get("is_important", False)
    date_value = email.get("received_at") or email.get("sent_at")
    try:
        from dateutil import parser as date_parser

        date_value = date_parser.parse(date_value) if date_value else None
    except Exception:
        date_value = None

    return html.Div(
        [
            html.Div(
                [
                    html.Span(className="mf-unread-dot") if unread else None,
                    avatar(email.get("sender_name") or email.get("sender", ""), email.get("sender", ""), "md"),
                ],
                className="mf-email-avatar-wrap",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(sender_display, className="mf-email-sender"),
                            html.Span(format_short_date(date_value), className="mf-email-date"),
                        ],
                        className="mf-email-topline",
                    ),
                    html.Div(subject, className="mf-email-subject"),
                    html.Div(email.get("snippet") or "", className="mf-email-snippet"),
                    html.Div(
                        [
                            category_badge(email.get("category") or "Autre"),
                            badge("Important", "danger", dot=True) if important else None,
                            badge("Pièce jointe", "neutral", icon_name="paperclip")
                            if email.get("has_attachment")
                            else None,
                            status_badge(email.get("status", "received")),
                        ],
                        className="mf-email-badges",
                    ),
                ],
                className="mf-email-content",
            ),
            html.Div(icon("chevron-right"), className="mf-email-chevron"),
        ],
        id={"type": f"{prefix}-open", "id": email["id"]},
        n_clicks=0,
        className=f"mf-email-row {'is-unread' if unread else ''}",
        role="button",
        tabIndex=0,
    )


def attachment_list(email: dict, prefix: str = "inbox") -> list:
    attachments = email.get("attachments") or []
    if not attachments:
        return []
    items = []
    for index, attachment in enumerate(attachments):
        stored = bool(attachment.get("stored_path"))
        items.append(
            html.Div(
                [
                    html.Div(icon("file-earmark"), className="mf-attachment-icon"),
                    html.Div(
                        [
                            html.Div(attachment.get("filename", "fichier"), className="mf-attachment-name"),
                            html.Div(human_size(attachment.get("size", 0)), className="mf-attachment-size"),
                        ],
                        className="mf-attachment-info",
                    ),
                    html.Button(
                        [icon("download"), " Télécharger"],
                        id={"type": f"{prefix}-download", "email": email["id"], "index": index},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                        disabled=not stored,
                        title="Fichier de démonstration non téléchargeable" if not stored else "Télécharger",
                    ),
                ],
                className="mf-attachment-row",
            )
        )
    return items


def email_detail_body(email: dict, dark: bool = False, prefix: str = "inbox") -> html.Div:
    sender = email.get("sender_name") or email.get("sender") or "Inconnu"
    recipients = ", ".join(email.get("recipients") or [])
    cc = ", ".join(email.get("cc") or [])
    date_value = email.get("received_at") or email.get("sent_at")
    body_html = email.get("body_html") or text_to_html(email.get("body_text") or "")
    attachments = attachment_list(email, prefix=prefix)
    return html.Div(
        [
            html.Div(
                [
                    avatar(sender, email.get("sender", ""), "lg"),
                    html.Div(
                        [
                            html.H3(email.get("subject") or "(Sans objet)", className="mf-detail-subject"),
                            html.Div(
                                [
                                    html.Span(sender, className="mf-detail-sender"),
                                    html.Span(f"<{email.get('sender', '')}>", className="mf-detail-address"),
                                ],
                                className="mf-detail-from",
                            ),
                        ],
                        className="mf-detail-heading",
                    ),
                ],
                className="mf-detail-header",
            ),
            html.Div(
                [
                    html.Div([html.Span("À", className="mf-meta-label"), html.Span(recipients or "—")], className="mf-meta-item"),
                    html.Div([html.Span("Cc", className="mf-meta-label"), html.Span(cc or "—")], className="mf-meta-item")
                    if cc
                    else None,
                    html.Div(
                        [html.Span("Date", className="mf-meta-label"), html.Span(format_short_date(_parse_dt(date_value)))],
                        className="mf-meta-item",
                    ),
                    html.Div(
                        [html.Span("Catégorie", className="mf-meta-label"), category_badge(email.get("category") or "Autre")],
                        className="mf-meta-item",
                    ),
                    html.Div(
                        [html.Span("Statut", className="mf-meta-label"), status_badge(email.get("status", "received"))],
                        className="mf-meta-item",
                    ),
                ],
                className="mf-meta-grid",
            ),
            html.Div(
                html.Iframe(
                    srcDoc=email_html_document(body_html, dark=dark),
                    sandbox="",
                    className="mf-email-iframe",
                    style={"width": "100%", "height": "360px", "border": "0"},
                ),
                className="mf-email-body-wrap",
            ),
            html.Div(
                [
                    html.H4([icon("paperclip"), " Pièces jointes"], className="mf-detail-attachments-title"),
                    html.Div(attachments, className="mf-attachments-list"),
                ],
                className="mf-detail-attachments",
            )
            if attachments
            else None,
        ],
        className="mf-email-detail",
    )


def _parse_dt(value):
    if not value:
        return None
    try:
        from dateutil import parser as date_parser

        return date_parser.parse(value) if isinstance(value, str) else value
    except Exception:
        return None


def pagination(page: int, pages: int, prefix: str, extra_class: str = ""):
    if pages <= 1:
        return html.Div()
    buttons = []
    buttons.append(
        html.Button(
            icon("chevron-left"),
            id={"type": f"{prefix}-page-btn", "page": max(1, page - 1)},
            n_clicks=0,
            className="mf-page-btn",
            disabled=page <= 1,
            title="Page précédente",
        )
    )
    start = max(1, page - 2)
    end = min(pages, page + 2)
    if start > 1:
        buttons.append(
            html.Button("1", id={"type": f"{prefix}-page-btn", "page": 1}, n_clicks=0, className="mf-page-btn")
        )
        if start > 2:
            buttons.append(html.Span("…", className="mf-page-ellipsis"))
    for number in range(start, end + 1):
        buttons.append(
            html.Button(
                str(number),
                id={"type": f"{prefix}-page-btn", "page": number},
                n_clicks=0,
                className=f"mf-page-btn {'is-active' if number == page else ''}",
            )
        )
    if end < pages:
        if end < pages - 1:
            buttons.append(html.Span("…", className="mf-page-ellipsis"))
        buttons.append(
            html.Button(str(pages), id={"type": f"{prefix}-page-btn", "page": pages}, n_clicks=0, className="mf-page-btn")
        )
    buttons.append(
        html.Button(
            icon("chevron-right"),
            id={"type": f"{prefix}-page-btn", "page": min(pages, page + 1)},
            n_clicks=0,
            className="mf-page-btn",
            disabled=page >= pages,
            title="Page suivante",
        )
    )
    return html.Div(
        [html.Span(f"Page {page} sur {pages}", className="mf-page-label"), html.Div(buttons, className="mf-page-buttons")],
        className=f"mf-pagination {extra_class}".strip(),
    )


def stat_mini(value_id: str, label: str, icon_name: str, tone: str = "blue"):
    return html.Div(
        [
            html.Div(icon(icon_name), className=f"mf-mini-icon mf-tone-{tone}"),
            html.Div(
                [
                    html.Div("—", id=value_id, className="mf-mini-value"),
                    html.Div(label, className="mf-mini-label"),
                ]
            ),
        ],
        className="mf-mini-stat",
    )


def section_heading(title: str, subtitle: str = "", actions=None):
    return html.Div(
        [
            html.Div(
                [
                    html.H2(title, className="mf-block-title"),
                    html.P(subtitle, className="mf-block-subtitle") if subtitle else None,
                ]
            ),
            html.Div(actions, className="mf-block-actions") if actions else None,
        ],
        className="mf-block-heading",
    )
