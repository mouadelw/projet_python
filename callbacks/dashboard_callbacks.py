"""Callbacks du tableau de bord (KPI, graphiques, derniers non lus)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import plotly.graph_objects as go
from dash import Input, Output, ctx, dcc, html

from services import inbox_service, statistics_service
from utils.charts import (
    CATEGORY_COLORS,
    PALETTE,
    PRIMARY,
    STATUS_COLORS,
    empty_figure,
    line_figure,
    style_figure,
)
from utils.dates import format_date, format_short_date
from utils.ui import avatar, badge, category_badge, format_number, icon

STATUS_LABELS = {"sent": "Envoyés", "failed": "Échecs", "pending": "En attente", "draft": "Brouillons"}


def _filters(date_from, date_to, direction, status, category, participant):
    return {
        "date_from": date_from or "",
        "date_to": date_to or "",
        "direction": direction or "",
        "status": status or "",
        "category": category or "",
        "participant": participant or "",
        "include_archived": True,
    }


def _xaxis(fig, granularity):
    tickformat = {"day": "%d/%m", "week": "%d/%m", "month": "%b %Y"}.get(granularity, "%d/%m")
    fig.update_xaxes(tickformat=tickformat, nticks=10)
    return fig


def _empty_or_line(data, color, dark, granularity, label):
    if not data["x"] or data["total"] == 0:
        return empty_figure("Aucune donnée pour ces filtres.", dark=dark, height=300)
    fig = line_figure(data["x"], data["y"], label, color, dark=dark, height=300, hover_label="emails")
    return _xaxis(fig, granularity)


def _status_figure(data: dict, dark: bool):
    total = sum(data.values())
    if not total:
        return empty_figure("Aucun email envoyé pour ces filtres.", dark=dark, height=300)
    labels = [STATUS_LABELS.get(key, key) for key in data]
    values = [data[key] for key in data]
    colors = [STATUS_COLORS.get(key, "#94a3b8") for key in data]
    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.66,
            marker={"colors": colors, "line": {"color": "rgba(0,0,0,0)", "width": 0}},
            textinfo="percent",
            textfont={"size": 11},
            hovertemplate="<b>%{label}</b><br>%{value} emails (%{percent})<extra></extra>",
            sort=False,
        )
    )
    fig.add_annotation(
        text=f"<b>{total}</b><br><span style='font-size:11px'>envoyés</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 20},
    )
    return style_figure(fig, dark=dark, height=300, showlegend=True)


def _category_figure(data: list[dict], dark: bool):
    if not data:
        return empty_figure("Aucune catégorie à afficher.", dark=dark, height=300)
    categories = [row["category"] for row in data][::-1]
    values = [row["count"] for row in data][::-1]
    colors = [CATEGORY_COLORS.get(category, PALETTE[i % len(PALETTE)]) for i, category in enumerate(categories)]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=categories,
            orientation="h",
            marker={"color": colors, "cornerradius": 5},
            text=values,
            textposition="outside",
            textfont={"size": 11},
            hovertemplate="<b>%{y}</b><br>%{x} emails<extra></extra>",
        )
    )
    fig.update_layout(xaxis_title=None, yaxis_title=None, margin={"l": 6, "r": 30, "t": 6, "b": 6})
    fig.update_xaxes(showgrid=True, nticks=6)
    return style_figure(fig, dark=dark, height=300)


def _hours_figure(data: list[dict], dark: bool):
    if not data or sum(row["count"] for row in data) == 0:
        return empty_figure("Aucune activité horaire.", dark=dark, height=280)
    counts = [row["count"] for row in data]
    max_count = max(counts)
    colors = [PRIMARY if value < max_count else "#f59e0b" for value in counts]
    fig = go.Figure(
        go.Bar(
            x=[f"{row['hour']:02d}h" for row in data],
            y=counts,
            marker={"color": colors, "cornerradius": 4},
            hovertemplate="<b>%{x}</b><br>%{y} emails<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.25)
    return style_figure(fig, dark=dark, height=280)


def _recipients_figure(data: list[dict], dark: bool):
    if not data:
        return empty_figure("Aucun destinataire pour ces filtres.", dark=dark, height=280)
    labels = [row["email"] for row in data][::-1]
    short_labels = [label if len(label) <= 28 else label[:25] + "…" for label in labels]
    values = [row["count"] for row in data][::-1]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=short_labels,
            orientation="h",
            marker={"color": PALETTE[0], "cornerradius": 5},
            text=values,
            textposition="outside",
            textfont={"size": 11},
            customdata=labels,
            hovertemplate="<b>%{customdata}</b><br>%{x} emails<extra></extra>",
        )
    )
    fig.update_layout(margin={"l": 6, "r": 30, "t": 6, "b": 6})
    fig.update_xaxes(showgrid=True, nticks=5)
    return style_figure(fig, dark=dark, height=280)


def _automation_figure(data: dict, dark: bool):
    labels = ["Traités", "Filtrés", "Archivés", "Alertes"]
    keys = ["processed", "filtered", "archived", "alerts"]
    values = [int(data.get(key, 0) or 0) for key in keys]
    if not any(values):
        return empty_figure("Aucune activité d'automatisation pour ces filtres.", dark=dark, height=280)
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker={"color": ["#2563eb", "#8b5cf6", "#f59e0b", "#f43f5e"], "cornerradius": 5},
            text=values,
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>%{y} événement(s)<extra></extra>",
        )
    )
    return style_figure(fig, dark=dark, height=280)


def _unread_rows(emails: list[dict]):
    if not emails:
        return html.Div(
            [icon("check2-circle", "mf-empty-icon"), html.Div("Aucun email non lu", className="mf-empty-title")],
            className="mf-empty mf-empty-compact",
        )
    rows = []
    for email in emails:
        date_value = email.get("received_at")
        try:
            date_value = datetime.fromisoformat(date_value) if date_value else None
        except Exception:
            date_value = None
        rows.append(
            dcc.Link(
                [
                    avatar(email.get("sender_name") or email.get("sender", ""), email.get("sender", ""), "sm"),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(email.get("sender_name") or email.get("sender"), className="mf-email-sender"),
                                    html.Span(format_short_date(date_value), className="mf-email-date"),
                                ],
                                className="mf-email-topline",
                            ),
                            html.Div(email.get("subject") or "(Sans objet)", className="mf-email-subject"),
                            html.Div(
                                [category_badge(email.get("category") or "Autre")],
                                className="mf-email-badges",
                            ),
                        ],
                        className="mf-email-content",
                    ),
                ],
                href="/inbox",
                className="mf-email-row is-unread",
                style={"textDecoration": "none"},
            )
        )
    return html.Div(rows, className="mf-email-list")


def register(app):
    @app.callback(
        Output("dash-date-from", "value"),
        Output("dash-date-to", "value"),
        Input("dash-range", "value"),
    )
    def update_range(preset):
        if preset == "all":
            return "", ""
        days = {"7d": 7, "30d": 30, "90d": 90}.get(preset, 30)
        today = date.today()
        return (today - timedelta(days=days - 1)).isoformat(), today.isoformat()

    @app.callback(
        Output("dash-range", "value"),
        Output("dash-direction", "value"),
        Output("dash-status", "value"),
        Output("dash-category", "value"),
        Output("dash-participant", "value"),
        Output("dash-granularity", "value"),
        Output("dash-date-from", "value", allow_duplicate=True),
        Output("dash-date-to", "value", allow_duplicate=True),
        Input("dash-reset", "n_clicks"),
        prevent_initial_call=True,
    )
    def reset_filters(_n):
        today = date.today()
        return (
            "30d",
            "",
            "",
            "",
            "",
            "day",
            (today - timedelta(days=29)).isoformat(),
            today.isoformat(),
        )

    @app.callback(
        Output("kpi-sent", "children"),
        Output("kpi-received", "children"),
        Output("kpi-unread", "children"),
        Output("kpi-archived", "children"),
        Output("kpi-failed", "children"),
        Output("kpi-today", "children"),
        Output("chart-sent", "figure"),
        Output("chart-received", "figure"),
        Output("chart-status", "figure"),
        Output("chart-categories", "figure"),
        Output("chart-hours", "figure"),
        Output("chart-recipients", "figure"),
        Output("chart-automation", "figure"),
        Output("auto-processed", "children"),
        Output("auto-filtered", "children"),
        Output("auto-archived", "children"),
        Output("auto-alerts", "children"),
        Output("dash-auto-last", "children"),
        Output("dash-unread-list", "children"),
        Output("dash-filter-summary", "children"),
        Input("dash-date-from", "value"),
        Input("dash-date-to", "value"),
        Input("dash-direction", "value"),
        Input("dash-status", "value"),
        Input("dash-category", "value"),
        Input("dash-participant", "value"),
        Input("dash-granularity", "value"),
        Input("theme-store", "data"),
        Input("dash-refresh", "n_clicks"),
        Input("url", "pathname"),
    )
    def update_dashboard(date_from, date_to, direction, status, category, participant, granularity, theme, _refresh, path):
        dark = (theme or "light") == "dark"
        filters = _filters(date_from, date_to, direction, status, category, participant)
        granularity = granularity or "day"
        if ctx.triggered_id == "dash-refresh":
            statistics_service.invalidate_cache()
        try:
            kpi = statistics_service.kpis(filters)
            sent = statistics_service.sent_over_time(filters, granularity)
            received = statistics_service.received_over_time(filters, granularity)
            status_data = statistics_service.status_distribution(filters)
            categories = statistics_service.category_distribution(filters)
            hours = statistics_service.activity_by_hour(filters)
            recipients = statistics_service.top_recipients(filters, limit=8)
            automation = statistics_service.automation_stats(filters)
            total = len(statistics_service.load_emails(filters))
            last_run = automation.get("last_run")
            if last_run and last_run.get("started_at"):
                last_label = format_date(datetime.fromisoformat(last_run["started_at"]), with_time=True)
            else:
                last_label = "Aucune exécution"
            unread = inbox_service.latest_unread(5)
            summary = f"{format_number(total)} email(s) correspondant aux filtres"
            if date_from or date_to:
                summary += f" · {date_from or '…'} → {date_to or '…'}"
            return (
                format_number(kpi["total_sent"]),
                format_number(kpi["total_received"]),
                format_number(kpi["unread"]),
                format_number(kpi["archived"]),
                format_number(kpi["failed"]),
                format_number(kpi["sent_today"]),
                _empty_or_line(sent, "#2563eb", dark, granularity, "Envoyés"),
                _empty_or_line(received, "#06b6d4", dark, granularity, "Reçus"),
                _status_figure(status_data, dark),
                _category_figure(categories, dark),
                _hours_figure(hours, dark),
                _recipients_figure(recipients, dark),
                _automation_figure(automation, dark),
                format_number(automation["processed"]),
                format_number(automation["filtered"]),
                format_number(automation["archived"]),
                format_number(automation["alerts"]),
                last_label,
                _unread_rows(unread),
                summary,
            )
        except Exception as exc:
            message = f"Erreur de calcul ({type(exc).__name__})."
            empty = empty_figure(message, dark=dark, height=300)
            return (
                "—", "—", "—", "—", "—", "—",
                empty, empty, empty, empty, empty, empty, empty,
                "—", "—", "—", "—", message, html.Div(message, className="mf-empty-text"), message,
            )
