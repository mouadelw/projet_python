"""Page Archives."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from layouts.components import category_select_options
from utils.ui import empty_state, icon, kpi_card, page_intro, section_card


def layout():
    stats = html.Div(
        [
            kpi_card("archive-total", "Emails archivés", "archive", "blue", "total"),
            kpi_card("archive-today", "Archivés aujourd'hui", "calendar-day", "green", "journée"),
            kpi_card("archive-week", "Cette semaine", "calendar-week", "violet", "7 derniers jours"),
            kpi_card("archive-categories-count", "Catégories", "tags", "amber", "représentées"),
        ],
        className="mf-stat-grid",
        style={"marginBottom": "18px"},
    )

    chart = section_card(
        "Répartition des archives",
        dcc.Loading(
            dcc.Graph(id="archive-chart", config={"displayModeBar": False, "responsive": True}, style={"height": "280px"}),
            type="circle",
            color="#2563eb",
        ),
        subtitle="Volume archivé par catégorie",
        icon_name="pie-chart",
        class_name="mf-chart-card",
    )

    listing = section_card(
        "Emails archivés",
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                icon(
                                    "search",
                                    style={
                                        "position": "absolute",
                                        "left": "12px",
                                        "top": "12px",
                                        "fontSize": "13px",
                                        "color": "var(--muted)",
                                    },
                                ),
                                dcc.Input(
                                    id="archive-search",
                                    type="search",
                                    placeholder="Rechercher dans les archives…",
                                    className="form-control",
                                    debounce=True,
                                    style={"paddingLeft": "34px"},
                                ),
                            ],
                            style={"position": "relative", "flex": "1", "minWidth": "220px"},
                        ),
                        dbc.Select(id="archive-category", options=category_select_options(), value="", style={"minWidth": "180px"}),
                    ],
                    className="mf-toolbar",
                    style={"padding": "14px 16px", "borderBottom": "1px solid var(--border)"},
                ),
                html.Div(id="archive-list", className="mf-email-list"),
            ]
        ),
        subtitle="Recherchez et restaurez un email sans perte de données",
        icon_name="archive",
        body_class="is-flush",
        actions=html.Span([icon("shield-check"), " Conservation locale"], className="mf-muted mf-small"),
    )

    detail_modal = dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle([icon("archive"), " Email archivé"])),
            dbc.ModalBody(html.Div(id="archive-detail-body")),
            dbc.ModalFooter(
                [
                    html.Button(
                        [icon("arrow-counterclockwise"), " Restaurer dans la boîte"],
                        id="archive-restore",
                        n_clicks=0,
                        className="btn btn-sm btn-primary",
                    ),
                    dbc.Button("Fermer", id="archive-modal-close", color="light", n_clicks=0, size="sm"),
                ],
                className="justify-content-between",
            ),
        ],
        id="archive-detail-modal",
        size="xl",
        centered=True,
        scrollable=True,
        is_open=False,
    )

    return html.Div(
        [
            page_intro(
                "Archives",
                "Retrouvez les emails classés automatiquement. La restauration remet le message dans la boîte de réception.",
                actions=[
                    dcc.Link([icon("funnel"), " Voir les filtres"], href="/filters", className="btn btn-sm btn-soft"),
                ],
            ),
            stats,
            chart,
            html.Div(style={"height": "16px"}),
            listing,
            html.Div(id="archive-pagination"),
            dcc.Store(id="archive-page", data=1),
            dcc.Store(id="archive-selected", data=None),
            dcc.Store(id="archive-refresh", data=0),
            dcc.Download(id="archive-download"),
            detail_modal,
        ]
    )
