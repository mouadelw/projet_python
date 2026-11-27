"""Page Tableau de bord."""

from __future__ import annotations

from datetime import date, timedelta

import dash_bootstrap_components as dbc
from dash import dcc, html

from layouts.components import (
    category_select_options,
    chart_card,
    direction_options,
    stat_mini,
    status_options,
)
from utils.ui import empty_state, icon, kpi_card, page_intro, section_card

DEFAULT_DAYS = 30


def _default_dates():
    today = date.today()
    return (today - timedelta(days=DEFAULT_DAYS - 1)).isoformat(), today.isoformat()


def layout():
    date_from, date_to = _default_dates()
    filter_grid = html.Div(
        [
            html.Div(
                [
                    html.Label("Période", className="form-label"),
                    dbc.Select(
                        id="dash-range",
                        options=[
                            {"label": "7 derniers jours", "value": "7d"},
                            {"label": "30 derniers jours", "value": "30d"},
                            {"label": "90 derniers jours", "value": "90d"},
                            {"label": "Tout l'historique", "value": "all"},
                        ],
                        value="30d",
                    ),
                ],
                className="mf-field",
            ),
            html.Div(
                [
                    html.Label("Du", className="form-label"),
                    dcc.Input(type="date", id="dash-date-from", value=date_from, className="form-control"),
                ]
            ),
            html.Div(
                [
                    html.Label("Au", className="form-label"),
                    dcc.Input(type="date", id="dash-date-to", value=date_to, className="form-control"),
                ]
            ),
            html.Div(
                [
                    html.Label("Direction", className="form-label"),
                    dbc.Select(id="dash-direction", options=direction_options(), value=""),
                ]
            ),
            html.Div(
                [
                    html.Label("Statut", className="form-label"),
                    dbc.Select(id="dash-status", options=status_options(), value=""),
                ]
            ),
            html.Div(
                [
                    html.Label("Catégorie", className="form-label"),
                    dbc.Select(id="dash-category", options=category_select_options(), value=""),
                ]
            ),
            html.Div(
                [
                    html.Label("Participant", className="form-label"),
                    dcc.Input(
                        type="text",
                        id="dash-participant",
                        placeholder="Email ou nom…",
                        className="form-control",
                    ),
                ],
                className="mf-field-wide",
            ),
            html.Div(
                [
                    html.Label("Granularité", className="form-label"),
                    dbc.Select(
                        id="dash-granularity",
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
        "Filtres du tableau de bord",
        html.Div(
            [
                filter_grid,
                html.Div(
                    [
                        html.Span("Les KPI et graphiques se recalculent à chaque changement.", className="mf-muted"),
                        html.Span(id="dash-filter-summary", className="mf-filter-summary"),
                    ],
                    className="mf-filter-actions",
                ),
            ]
        ),
        icon_name="funnel",
        class_name="mf-filter-card",
        actions=html.Button(
            [icon("arrow-counterclockwise"), " Réinitialiser"],
            id="dash-reset",
            n_clicks=0,
            className="btn btn-sm btn-soft",
        ),
    )

    kpis = html.Div(
        [
            kpi_card("kpi-sent", "Emails envoyés", "send", "blue", "sur la période"),
            kpi_card("kpi-received", "Emails reçus", "inbox", "cyan", "sur la période"),
            kpi_card("kpi-unread", "Non lus", "envelope-exclamation", "amber", "à traiter"),
            kpi_card("kpi-archived", "Archivés", "archive", "violet", "dans la période"),
            kpi_card("kpi-failed", "Échecs d'envoi", "exclamation-triangle", "red", "tentatives SMTP"),
            kpi_card("kpi-today", "Envoyés aujourd'hui", "calendar-check", "green", "journée en cours"),
        ],
        className="mf-kpi-grid",
    )

    charts = html.Div(
        [
            chart_card(
                "Emails envoyés dans le temps",
                "chart-sent",
                "Volume quotidien, hebdomadaire ou mensuel",
                "send",
                300,
            ),
            chart_card(
                "Emails reçus dans le temps",
                "chart-received",
                "Activité de la boîte de réception",
                "inbox",
                300,
            ),
            chart_card(
                "Répartition des statuts",
                "chart-status",
                "Emails envoyés : succès, échecs, en attente, brouillons",
                "pie-chart",
                300,
            ),
            chart_card(
                "Catégories d'emails",
                "chart-categories",
                "Classification automatique et manuelle",
                "tags",
                300,
            ),
            chart_card(
                "Activité par heure",
                "chart-hours",
                "Heures de la journée les plus actives",
                "clock",
                280,
            ),
            chart_card(
                "Principaux destinataires",
                "chart-recipients",
                "Contacts les plus sollicités",
                "people",
                280,
            ),
            chart_card(
                "Performance de l'automatisation",
                "chart-automation",
                "Emails traités, filtrés, archivés et alertes",
                "lightning-charge",
                280,
            ),
        ],
        className="mf-chart-grid",
    )

    automation = section_card(
        "Statistiques d'automatisation",
        html.Div(
            [
                html.Div(
                    [
                        stat_mini("auto-processed", "Emails traités", "cpu", "blue"),
                        stat_mini("auto-filtered", "Filtrés", "funnel", "violet"),
                        stat_mini("auto-archived", "Archivés auto.", "archive", "amber"),
                        stat_mini("auto-alerts", "Alertes déclenchées", "bell", "red"),
                    ],
                    className="mf-mini-grid",
                ),
                html.Div(
                    [
                        html.Span([icon("clock-history"), " Dernière exécution : "], className="mf-muted"),
                        html.Span("—", id="dash-auto-last", className="mf-small"),
                    ],
                    className="mf-inline",
                    style={"marginTop": "14px", "fontSize": "11.5px"},
                ),
            ]
        ),
        subtitle="Traitement automatique des emails reçus",
        icon_name="lightning-charge",
        actions=dcc.Link(
            [icon("play"), " Automatisation"],
            href="/automation",
            className="btn btn-sm btn-soft",
        ),
    )

    unread = section_card(
        "Derniers emails non lus",
        html.Div(id="dash-unread-list", children=empty_state("Aucun email non lu", "Votre boîte est à jour.", "check2-circle", compact=True)),
        subtitle="Les 5 messages les plus récents",
        icon_name="envelope-exclamation",
        actions=dcc.Link(
            [icon("arrow-right"), " Ouvrir la boîte"],
            href="/inbox",
            className="btn btn-sm btn-soft",
        ),
        body_class="is-flush",
    )

    return html.Div(
        [
            page_intro(
                "Tableau de bord",
                "Vue d'ensemble de votre activité email : volumes, catégories, automatisation et alertes.",
                actions=[
                    html.Button(
                        [icon("arrow-clockwise"), " Actualiser"],
                        id="dash-refresh",
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                    ),
                    dcc.Link(
                        [icon("plus-lg"), " Composer"],
                        href="/compose",
                        className="btn btn-sm btn-primary",
                    ),
                ],
            ),
            filters,
            kpis,
            charts,
            html.Div(
                [automation, unread],
                className="mf-chart-grid",
                style={"marginTop": "16px"},
            ),
        ]
    )
