"""Petits composants réutilisables pour une interface cohérente."""

from __future__ import annotations

import time

from dash import dcc, html

from utils.charts import CATEGORY_COLORS

STATUS_LABELS = {
    "sent": ("Accepté SMTP", "success"),
    "received": ("Reçu", "info"),
    "failed": ("Échec", "danger"),
    "pending": ("En attente", "warning"),
    "draft": ("Brouillon", "neutral"),
    "running": ("En cours", "info"),
    "success": ("Succès", "success"),
}

CATEGORY_COLORS_DEFAULT = "#64748b"


def icon(name: str, class_name: str = "", style: dict | None = None):
    return html.I(className=f"bi bi-{name} {class_name}".strip(), style=style or {})


def format_number(value: int | float | None) -> str:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return "0"
    if number.is_integer():
        return f"{int(number):,}".replace(",", " ")
    return f"{number:,.1f}".replace(",", " ")


def badge(text: str, tone: str = "neutral", dot: bool = False, icon_name: str | None = None):
    children = []
    if dot:
        children.append(html.Span(className="badge-dot"))
    if icon_name:
        children.append(icon(icon_name, "me-1"))
    children.append(text)
    return html.Span(children, className=f"mf-badge mf-badge-{tone}")


def status_badge(status: str):
    label, tone = STATUS_LABELS.get(status, (status or "Inconnu", "neutral"))
    return badge(label, tone, dot=True)


def category_badge(name: str):
    color = CATEGORY_COLORS.get(name, CATEGORY_COLORS_DEFAULT)
    return html.Span(
        [html.Span(className="badge-dot", style={"background": color}), name or "Autre"],
        className="mf-badge mf-badge-category",
        style={"--cat-color": color},
    )


def avatar(name: str, email: str = "", size: str = "md"):
    source = (name or email or "?").strip()
    initials = "".join(part[0] for part in source.replace(".", " ").split()[:2]).upper() or "?"
    hue = sum(ord(c) for c in source) % 360
    return html.Div(
        initials,
        className=f"mf-avatar mf-avatar-{size}",
        style={"--avatar-hue": str(hue)},
    )


def kpi_card(
    value_id: str,
    label: str,
    icon_name: str,
    tone: str = "blue",
    subtitle: str = "",
    subtitle_id: str | None = None,
):
    subtitle_children = ""
    if subtitle:
        subtitle_children = html.Div(
            subtitle,
            id=subtitle_id or f"{value_id}-sub",
            className="mf-kpi-sub",
        )
    return html.Div(
        [
            html.Div(
                [
                    html.Div(icon(icon_name), className=f"mf-kpi-icon mf-tone-{tone}"),
                    html.Div(html.Div("—", id=value_id, className="mf-kpi-value"), className="mf-kpi-value-wrap"),
                ],
                className="mf-kpi-top",
            ),
            html.Div(label, className="mf-kpi-label"),
            subtitle_children,
        ],
        className="mf-kpi-card",
    )


def section_card(
    title: str,
    children,
    subtitle: str = "",
    icon_name: str | None = None,
    actions=None,
    class_name: str = "",
    body_class: str = "",
    title_id: str | None = None,
):
    header_children = []
    if icon_name:
        header_children.append(html.Span(icon(icon_name), className="mf-section-icon"))
    header_children.append(
        html.Div(
            [
                html.H3(title, className="mf-section-title", id=title_id) if title_id else html.H3(title, className="mf-section-title"),
                html.P(subtitle, className="mf-section-subtitle") if subtitle else None,
            ],
            className="mf-section-heading",
        )
    )
    return html.Div(
        [
            html.Div(
                [html.Div(header_children, className="mf-section-left"), actions or None],
                className="mf-section-header",
            ),
            html.Div(children, className=f"mf-section-body {body_class}".strip()),
        ],
        className=f"mf-card {class_name}".strip(),
    )


def empty_state(
    title: str,
    text: str = "",
    icon_name: str = "inbox",
    action=None,
    compact: bool = False,
):
    return html.Div(
        [
            html.Div(icon(icon_name), className="mf-empty-icon"),
            html.H4(title, className="mf-empty-title"),
            html.P(text, className="mf-empty-text") if text else None,
            action or None,
        ],
        className=f"mf-empty {'mf-empty-compact' if compact else ''}",
    )


def page_intro(title: str, subtitle: str, actions=None):
    return html.Div(
        [
            html.Div(
                [
                    html.H1(title, className="mf-page-title"),
                    html.P(subtitle, className="mf-page-subtitle"),
                ],
                className="mf-page-heading",
            ),
            html.Div(actions, className="mf-page-actions") if actions else None,
        ],
        className="mf-page-intro",
    )


def info_callout(text: str, tone: str = "info", icon_name: str = "info-circle"):
    return html.Div(
        [icon(icon_name), html.Span(text)],
        className=f"mf-callout mf-callout-{tone}",
    )


def toast_payload(message: str, kind: str = "success", title: str = "") -> dict:
    titles = {
        "success": title or "Succès",
        "danger": title or "Erreur",
        "warning": title or "Attention",
        "info": title or "Information",
    }
    return {"message": message, "kind": kind, "title": titles.get(kind, title)}


def hidden(component_id: str, value=None):
    """Composant de stockage temporaire d'interface."""
    return dcc.Store(id=component_id, data=value)


def toolbar(*children):
    return html.Div(list(children), className="mf-toolbar")
