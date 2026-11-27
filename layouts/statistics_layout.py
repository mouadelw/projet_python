"""Page Statistiques détaillées."""

from __future__ import annotations

from datetime import date, timedelta

import dash_bootstrap_components as dbc
from dash import dcc, html

from layouts.components import (
    category_select_options,
    chart_card,
    direction_options,
)
from utils.ui import icon, kpi_card, page_intro, section_card


def layout():
    today = date.today()
    date_from = (today - timedelta(days=29)).isoformat()
    filter_grid = html.Div(
        [
            html.Div(
                [
                    html.Label("Période", className="form-label"),
                    dbc.Select(
                        id="stats-range",
                        options=[
                            {"label": "7 derniers jours", "value": "7d"},
                            {"label": "30 derniers jours", "value": "30d"},
                            {"label": "90 derniers jours", "value": "90d"},
                            {"label": "Tout l'historique", "value": "all"},
                        ],
                        value="30d",
                    ),
                ]
            ),
            html.Div(
                [
                    html.Label("Du", className="form-label"),
                    dcc.Input(type="date", id="stats-date-from", value=date_from, className="form-control"),
                ]
            ),
            html.Div(
                [
                    html.Label("Au", className="form-label"),
                    dcc.Input(type="date", id="stats-date-to", value=today.isoformat(), className="form-control"),
                ]
            ),
            html.Div(
                [
                    html.Label("Direction", className="form-label"),
                    dbc.Select(id="stats-direction", options=direction_options(), value=""),
                ]
            ),
            html.Div(
                [
                    html.Label("Catégorie", className="form-label"),
                    dbc.Select(id="stats-category", options=category_select_options(), value=""),
                ]
            ),
            html.Div(
                [
                    html.Label("Granularité", className="form-label"),
                    dbc.Select(
                        id="stats-granularity",
                        options=[
                            {"label": "Jour", "value": "day"},
                            {"label": "Semaine", "value": "week"},
                            {"label": "Mois", "value": "month"},
                        ],
                        value="day",
                    ),
                ]
            ),
        ],
        className="mf-filter-grid",
    )
    filters = section_card(
        "Filtres statistiques",
        html.Div(
            [
                filter_grid,
                html.Div(
                    [
                        html.Span(
                            "Les volumes sont calculés sur les emails envoyés et reçus, archivés inclus.",
                            className="mf-muted mf-small",
                        ),
                        html.Button(
                            [icon("arrow-counterclockwise"), " Réinitialiser"],
                            id="stats-reset",
                            n_clicks=0,
                            className="btn btn-sm btn-soft mf-right",
                        ),
                    ],
                    className="mf-filter-actions",
                ),
            ]
        ),
        icon_name="funnel",
        class_name="mf-filter-card",
    )

    kpis = html.Div(
        [
            kpi_card("stats-volume", "Volume total", "envelope", "blue", "sur la période"),
            kpi_card("stats-perday", "Moyenne / jour", "graph-up", "cyan", "emails par jour"),
            kpi_card("stats-peak", "Heure de pointe", "clock", "amber", "activité maximale"),
            kpi_card("stats-busiest", "Jour le plus actif", "calendar-week", "violet", "sur la semaine"),
        ],
        className="mf-stat-grid",
        style={"marginBottom": "18px"},
    )

    charts = html.Div(
        [
            chart_card("Volume envoyé / reçu", "stats-trend", "Comparaison de l'activité", "graph-up-arrow", 320),
            chart_card("Répartition des statuts d'envoi", "stats-status", "Succès, échecs et brouillons", "pie-chart", 300),
            chart_card("Catégories par direction", "stats-category-direction", "Envoyés et reçus", "tags", 300),
            chart_card("Activité par jour de semaine", "stats-weekday", "Quand vos emails circulent-ils ?", "calendar-week", 280),
            chart_card("Principaux expéditeurs", "stats-senders", "Qui vous écrit le plus ?", "people", 300),
            chart_card("Principaux destinataires", "stats-recipients", "Qui contactez-vous le plus ?", "send", 300),
        ],
        className="mf-chart-grid",
    )

    summary_table = section_card(
        "Synthèse par catégorie",
        html.Div(id="stats-table", className="mf-table-wrap"),
        subtitle="Volumes, non lus et archivage par catégorie",
        icon_name="table",
        body_class="is-flush",
    )

    return html.Div(
        [
            page_intro(
                "Statistiques",
                "Analyse détaillée de votre activité email, préparée avec Pandas et visualisée avec Plotly.",
                actions=[
                    html.Button(
                        [icon("download"), " Exporter en CSV"],
                        id="stats-export",
                        n_clicks=0,
                        className="btn btn-sm btn-primary",
                    ),
                    dcc.Download(id="stats-download"),
                ],
            ),
            filters,
            kpis,
            charts,
            html.Div(style={"height": "16px"}),
            summary_table,
        ]
    )
