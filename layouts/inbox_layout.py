"""Page Boîte de réception."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from layouts.components import category_select_options
from utils.ui import empty_state, icon, page_intro, section_card


def layout():
    toolbar = section_card(
        "Boîte de réception",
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
                                "pointerEvents": "none",
                            },
                        ),
                        dcc.Input(
                            id="inbox-search",
                            type="search",
                            placeholder="Rechercher un expéditeur, un sujet ou un contenu…",
                            className="form-control",
                            debounce=True,
                            style={"paddingLeft": "34px"},
                        ),
                    ],
                    style={"position": "relative", "flex": "1", "minWidth": "220px"},
                ),
                html.Div(
                    [
                        dbc.Select(id="inbox-category", options=category_select_options(), value=""),
                    ],
                    style={"minWidth": "170px"},
                ),
                dbc.Switch(id="inbox-unread", label="Non lus", value=False, className="mf-nowrap"),
                dbc.Switch(id="inbox-important", label="Importants", value=False, className="mf-nowrap"),
                html.Button(
                    [icon("arrow-repeat"), " Synchroniser"],
                    id="inbox-refresh",
                    n_clicks=0,
                    className="btn btn-sm btn-soft",
                ),
            ],
            className="mf-toolbar",
        ),
        icon_name="inbox",
        actions=html.Span(id="inbox-summary", className="mf-muted mf-small"),
        body_class="",
    )

    email_list = section_card(
        "Messages",
        html.Div(
            id="inbox-list",
            children=empty_state("Chargement de la boîte…", "Récupération des emails.", "hourglass-split", compact=True),
            className="mf-email-list",
        ),
        subtitle="Cliquez sur un message pour l'ouvrir",
        icon_name="envelope",
        body_class="is-flush",
        actions=html.Span(
            [icon("shield-lock"), " Aucune suppression définitive"],
            className="mf-muted mf-small d-none d-md-inline",
        ),
    )

    detail_modal = dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle([icon("envelope-open"), " Lecture du message"])),
            dbc.ModalBody(html.Div(id="inbox-detail-body")),
            dbc.ModalFooter(
                [
                    html.Button(
                        [icon("reply"), " Répondre"],
                        id={"type": "inbox-action", "action": "reply"},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                    ),
                    html.Button(
                        [icon("envelope"), " Lu / Non lu"],
                        id={"type": "inbox-action", "action": "toggle-read"},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                    ),
                    html.Button(
                        [icon("star"), " Important"],
                        id={"type": "inbox-action", "action": "important"},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                    ),
                    html.Button(
                        [icon("archive"), " Archiver"],
                        id={"type": "inbox-action", "action": "archive"},
                        n_clicks=0,
                        className="btn btn-sm btn-soft",
                    ),
                    dbc.Button("Fermer", id="inbox-modal-close", color="light", n_clicks=0, size="sm"),
                ],
                className="justify-content-between",
            ),
        ],
        id="inbox-detail-modal",
        size="xl",
        centered=True,
        scrollable=True,
        is_open=False,
    )

    return html.Div(
        [
            page_intro(
                "Boîte de réception",
                "Consultez, recherchez et traitez vos emails reçus. Les emails ne sont jamais supprimés définitivement.",
                actions=[
                    dcc.Link([icon("funnel"), " Filtres"], href="/filters", className="btn btn-sm btn-soft"),
                    dcc.Link([icon("archive"), " Archives"], href="/archive", className="btn btn-sm btn-soft"),
                ],
            ),
            toolbar,
            email_list,
            html.Div(id="inbox-pagination"),
            dcc.Store(id="inbox-page", data=1),
            dcc.Store(id="inbox-selected", data=None),
            dcc.Store(id="inbox-refresh-store", data=0),
            dcc.Download(id="inbox-download"),
            detail_modal,
        ]
    )
