"""Callbacks de la page Statistiques (Pandas + Plotly + export CSV)."""

from __future__ import annotations

from datetime import date, timedelta

import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from dash import Input, Output, State, html, no_update

from services import statistics_service
from utils.charts import PALETTE, PRIMARY, STATUS_COLORS, empty_figure, style_figure
from utils.ui import format_number, toast_payload

STATUS_LABELS = {"sent": "Envoyés", "failed": "Échecs", "pending": "En attente", "draft": "Brouillons"}
TICKFORMAT = {"day": "%d/%m", "week": "%d/%m", "month": "%b %Y"}


def _filters(date_from, date_to, direction, category):
    return {
        "date_from": date_from or "",
        "date_to": date_to or "",
        "direction": direction or "",
        "status": "",
        "category": category or "",
        "participant": "",
        "include_archived": True,
    }


def _trend_figure(filters, granularity, dark):
    sent = statistics_service.sent_over_time(filters, granularity)
    received = statistics_service.received_over_time(filters, granularity)
    if not sent["x"] and not received["x"]:
        return empty_figure("Aucune donnée pour ces filtres.", dark=dark, height=320)
    fig = go.Figure()
    if sent["x"]:
        fig.add_trace(
            go.Scatter(
                x=sent["x"],
                y=sent["y"],
                mode="lines+markers",
                name="Envoyés",
                line={"color": PRIMARY, "width": 2.4, "shape": "spline"},
                marker={"size": 5},
                fill="tozeroy",
                fillcolor="rgba(37,99,235,0.10)",
                hovertemplate="%{x|%d/%m/%Y}<br><b>%{y}</b> envoyés<extra></extra>",
            )
        )
    if received["x"]:
        fig.add_trace(
            go.Scatter(
                x=received["x"],
                y=received["y"],
                mode="lines+markers",
                name="Reçus",
                line={"color": "#06b6d4", "width": 2.4, "shape": "spline"},
                marker={"size": 5},
                fill="tozeroy",
                fillcolor="rgba(6,182,212,0.10)",
                hovertemplate="%{x|%d/%m/%Y}<br><b>%{y}</b> reçus<extra></extra>",
            )
        )
    fig.update_xaxes(tickformat=TICKFORMAT.get(granularity, "%d/%m"), nticks=10)
    return style_figure(fig, dark=dark, height=320, showlegend=True)


def _status_figure(filters, dark):
    data = statistics_service.status_distribution(filters)
    total = sum(data.values())
    if not total:
        return empty_figure("Aucun email envoyé pour ces filtres.", dark=dark, height=300)
    keys = list(data.keys())
    fig = go.Figure(
        go.Pie(
            labels=[STATUS_LABELS.get(key, key) for key in keys],
            values=[data[key] for key in keys],
            hole=0.64,
            marker={"colors": [STATUS_COLORS.get(key, "#94a3b8") for key in keys]},
            textinfo="percent",
            hovertemplate="<b>%{label}</b><br>%{value} emails<extra></extra>",
            sort=False,
        )
    )
    fig.add_annotation(text=f"<b>{total}</b>", x=0.5, y=0.5, showarrow=False, font={"size": 22})
    return style_figure(fig, dark=dark, height=300, showlegend=True)


def _category_direction_figure(filters, dark):
    data = statistics_service.category_by_direction(filters)
    if not data:
        return empty_figure("Aucune catégorie à afficher.", dark=dark, height=300)
    categories = [row["category"] for row in data]
    fig = go.Figure(
        [
            go.Bar(
                name="Envoyés",
                x=categories,
                y=[row["sent"] for row in data],
                marker={"color": PRIMARY, "cornerradius": 4},
                hovertemplate="<b>%{x}</b><br>%{y} envoyés<extra></extra>",
            ),
            go.Bar(
                name="Reçus",
                x=categories,
                y=[row["received"] for row in data],
                marker={"color": "#06b6d4", "cornerradius": 4},
                hovertemplate="<b>%{x}</b><br>%{y} reçus<extra></extra>",
            ),
        ]
    )
    fig.update_layout(barmode="group")
    return style_figure(fig, dark=dark, height=300, showlegend=True)


def _weekday_figure(filters, dark):
    data = statistics_service.weekday_distribution(filters)
    if not data or sum(row["count"] for row in data) == 0:
        return empty_figure("Aucune activité hebdomadaire.", dark=dark, height=280)
    fig = go.Figure(
        go.Bar(
            x=[row["day"] for row in data],
            y=[row["count"] for row in data],
            marker={"color": "#8b5cf6", "cornerradius": 4},
            hovertemplate="<b>%{x}</b><br>%{y} emails<extra></extra>",
        )
    )
    return style_figure(fig, dark=dark, height=280)


def _people_figure(data, color, dark, height=300):
    if not data:
        return empty_figure("Aucune donnée pour ces filtres.", dark=dark, height=height)
    labels = [row["email"] for row in data][::-1]
    short = [label if len(label) <= 26 else label[:23] + "…" for label in labels]
    values = [row["count"] for row in data][::-1]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=short,
            orientation="h",
            marker={"color": color, "cornerradius": 5},
            text=values,
            textposition="outside",
            customdata=labels,
            hovertemplate="<b>%{customdata}</b><br>%{x} emails<extra></extra>",
        )
    )
    fig.update_layout(margin={"l": 6, "r": 30, "t": 6, "b": 6})
    fig.update_xaxes(showgrid=True, nticks=5)
    return style_figure(fig, dark=dark, height=height)


def _summary_table(filters):
    rows = statistics_service.summary_by_category(filters)
    if not rows:
        return html.Div("Aucune donnée à synthétiser.", className="mf-empty-text", style={"padding": "20px"})
    body = []
    for row in rows:
        body.append(
            html.Tr(
                [
                    html.Td(row["category"], className="mf-cell-main"),
                    html.Td(str(row["sent"])),
                    html.Td(str(row["received"])),
                    html.Td(str(row["unread"])),
                    html.Td(str(row["archived"])),
                    html.Td(html.Strong(str(row["total"]))),
                ]
            )
        )
    return dbc.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Catégorie"),
                        html.Th("Envoyés"),
                        html.Th("Reçus"),
                        html.Th("Non lus"),
                        html.Th("Archivés"),
                        html.Th("Total"),
                    ]
                )
            ),
            html.Tbody(body),
        ],
        className="mf-table",
        borderless=True,
        hover=True,
    )


def register(app):
    @app.callback(
        Output("stats-date-from", "value"),
        Output("stats-date-to", "value"),
        Input("stats-range", "value"),
    )
    def update_range(preset):
        if preset == "all":
            return "", ""
        days = {"7d": 7, "30d": 30, "90d": 90}.get(preset, 30)
        today = date.today()
        return (today - timedelta(days=days - 1)).isoformat(), today.isoformat()

    @app.callback(
        Output("stats-range", "value", allow_duplicate=True),
        Output("stats-direction", "value", allow_duplicate=True),
        Output("stats-category", "value", allow_duplicate=True),
        Output("stats-granularity", "value", allow_duplicate=True),
        Output("stats-date-from", "value", allow_duplicate=True),
        Output("stats-date-to", "value", allow_duplicate=True),
        Input("stats-reset", "n_clicks"),
        prevent_initial_call=True,
    )
    def reset_stats(_n):
        today = date.today()
        return (
            "30d",
            "",
            "",
            "day",
            (today - timedelta(days=29)).isoformat(),
            today.isoformat(),
        )

    @app.callback(
        Output("stats-volume", "children"),
        Output("stats-perday", "children"),
        Output("stats-peak", "children"),
        Output("stats-busiest", "children"),
        Output("stats-trend", "figure"),
        Output("stats-status", "figure"),
        Output("stats-category-direction", "figure"),
        Output("stats-weekday", "figure"),
        Output("stats-senders", "figure"),
        Output("stats-recipients", "figure"),
        Output("stats-table", "children"),
        Input("stats-date-from", "value"),
        Input("stats-date-to", "value"),
        Input("stats-direction", "value"),
        Input("stats-category", "value"),
        Input("stats-granularity", "value"),
        Input("theme-store", "data"),
        Input("url", "pathname"),
    )
    def update_statistics(date_from, date_to, direction, category, granularity, theme, _path):
        dark = (theme or "light") == "dark"
        filters = _filters(date_from, date_to, direction, category)
        granularity = granularity or "day"
        try:
            volume = statistics_service.volume_summary(filters)
            total = len(statistics_service.load_emails(filters))
            return (
                format_number(total),
                format_number(volume.get("per_day", 0)),
                volume.get("peak_hour", "—"),
                volume.get("busiest_day", "—"),
                _trend_figure(filters, granularity, dark),
                _status_figure(filters, dark),
                _category_direction_figure(filters, dark),
                _weekday_figure(filters, dark),
                _people_figure(statistics_service.top_senders(filters, 8), PALETTE[2], dark),
                _people_figure(statistics_service.top_recipients(filters, 8), PRIMARY, dark),
                _summary_table(filters),
            )
        except Exception as exc:
            message = f"Erreur de calcul ({type(exc).__name__})."
            empty = empty_figure(message, dark=dark, height=300)
            return (
                "—", "—", "—", "—",
                empty, empty, empty, empty, empty, empty,
                html.Div(message, className="mf-empty-text", style={"padding": "20px"}),
            )

    @app.callback(
        Output("stats-download", "data"),
        Output("toast-store", "data", allow_duplicate=True),
        Input("stats-export", "n_clicks"),
        State("stats-date-from", "value"),
        State("stats-date-to", "value"),
        State("stats-direction", "value"),
        State("stats-category", "value"),
        prevent_initial_call=True,
    )
    def export_csv(_n, date_from, date_to, direction, category):
        filters = _filters(date_from, date_to, direction, category)
        df = statistics_service.export_dataframe(filters)
        if df.empty:
            return no_update, toast_payload("Aucune donnée à exporter pour ces filtres.", "warning")
        csv_text = "\ufeff" + df.to_csv(index=False, sep=";")
        return (
            dict(content=csv_text, filename=f"mailflow_statistiques_{date.today().isoformat()}.csv"),
            toast_payload(f"{len(df)} ligne(s) exportée(s).", "success", "Export CSV"),
        )
