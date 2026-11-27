"""Page Règles de filtrage."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from layouts.components import category_select_options
from utils.ui import empty_state, icon, kpi_card, page_intro, section_card


def layout():
    stats = html.Div(
        [
            kpi_card("filters-active-count", "Règles actives", "funnel", "blue", "sur le total"),
            kpi_card("filters-total-matches", "Emails filtrés", "check2-circle", "green", "correspondances"),
            kpi_card("filters-total-rules", "Règles configurées", "sliders", "violet", "actives ou non"),
            kpi_card("filters-archived", "Archivés par filtre", "archive", "amber", "traitement auto"),
        ],
        className="mf-stat-grid",
        style={"marginBottom": "18px"},
    )

    rules_card = section_card(
        "Règles de filtrage",
        html.Div(
            id="filters-list",
            children=empty_state("Chargement des règles…", "", "hourglass-split", compact=True),
            className="mf-rule-list",
        ),
        subtitle="Conditions combinées avec un ET logique, appliquées par ordre de priorité",
        icon_name="funnel",
        actions=html.Button(
            [icon("plus-lg"), " Nouvelle règle"],
            id="filters-new",
            n_clicks=0,
            className="btn btn-sm btn-primary",
        ),
    )

    test_card = section_card(
        "Tester les règles",
        html.Div(
            [
                html.P(
                    "Saisissez un email fictif pour vérifier quelles règles actives le reconnaissent. "
                    "Aucune donnée n'est enregistrée.",
                    className="mf-muted mf-small",
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Label("Expéditeur", className="form-label"),
                                dcc.Input(type="text", id="filter-test-sender", value="camille.martin@atelier-nova.fr", className="form-control"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Sujet", className="form-label"),
                                dcc.Input(type="text", id="filter-test-subject", value="URGENT : facture du projet", className="form-control"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Pièce jointe", className="form-label"),
                                dbc.Select(
                                    id="filter-test-attachment",
                                    options=[
                                        {"label": "Aucune", "value": "no"},
                                        {"label": "PDF", "value": "pdf"},
                                    ],
                                    value="pdf",
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Corps du message", className="form-label"),
                                dbc.Textarea(
                                    id="filter-test-body",
                                    value="Bonjour, veuillez trouver la facture en pièce jointe. C'est urgent.",
                                    rows=3,
                                ),
                            ],
                            className="is-wide",
                        ),
                        dbc.Switch(id="filter-test-unread", label="Email non lu", value=True),
                    ],
                    className="mf-test-grid",
                ),
                html.Button(
                    [icon("play"), " Tester les règles"],
                    id="filter-test-run",
                    n_clicks=0,
                    className="btn btn-sm btn-primary",
                    style={"marginTop": "12px"},
                ),
                html.Div(id="filter-test-results", className="mf-test-results"),
            ]
        ),
        subtitle="Validation des expressions régulières et des combinaisons de conditions",
        icon_name="bug",
    )

    condition_help = html.Div(
        [
            icon("info-circle"),
            html.Span(
                "Champs disponibles : expéditeur, destinataire, sujet, corps, date, non lu, pièce jointe, extension. "
                "Les regex sont limitées à 200 caractères et exécutées avec un timeout.",
            ),
        ],
        className="mf-callout",
        style={"marginBottom": "14px"},
    )

    editor_modal = dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle([icon("funnel"), " Règle de filtrage"])),
            dbc.ModalBody(
                [
                    condition_help,
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Label("Nom de la règle", className="form-label"),
                                    dcc.Input(
                                        type="text",
                                        id="filter-name",
                                        className="form-control",
                                        placeholder="Ex. Archiver les factures",
                                        maxLength=160,
                                    ),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Priorité (plus petit = plus tôt)", className="form-label"),
                                    dcc.Input(type="number", id="filter-priority", value=100, min=1, max=999, className="form-control"),
                                ]
                            ),
                        ],
                        className="mf-form-grid",
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div("Conditions (toutes doivent être vraies)", className="mf-divider-title"),
                                    html.Div(id="filter-conditions"),
                                    html.Button(
                                        [icon("plus-lg"), " Ajouter une condition"],
                                        id="filter-add-condition",
                                        n_clicks=0,
                                        className="btn btn-sm btn-soft",
                                    ),
                                ]
                            ),
                            html.Div("Actions", className="mf-divider-title"),
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Label("Catégorie", className="form-label"),
                                            dbc.Select(
                                                id="filter-action-category",
                                                options=category_select_options(include_all=False),
                                                value="",
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Dossier", className="form-label"),
                                            dcc.Input(
                                                type="text",
                                                id="filter-action-folder",
                                                className="form-control",
                                                placeholder="Ex. Factures",
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            dbc.Switch(id="filter-action-read", label="Marquer comme lu", value=False),
                                            dbc.Switch(id="filter-action-important", label="Marquer comme important", value=False),
                                            dbc.Switch(id="filter-action-archive", label="Archiver automatiquement", value=False),
                                            dbc.Switch(id="filter-action-alert", label="Déclencher une alerte", value=False),
                                        ],
                                        className="is-wide",
                                        style={"display": "flex", "flexWrap": "wrap", "gap": "14px"},
                                    ),
                                ],
                                className="mf-form-grid",
                            ),
                        ]
                    ),
                ]
            ),
            dbc.ModalFooter(
                [
                    dbc.Button("Annuler", id="filter-cancel", color="light", n_clicks=0),
                    dbc.Button([icon("check2"), " Enregistrer"], id="filter-save", color="primary", n_clicks=0),
                ]
            ),
        ],
        id="filter-modal",
        size="xl",
        centered=True,
        scrollable=True,
        is_open=False,
    )

    return html.Div(
        [
            page_intro(
                "Règles de filtrage",
                "Classifiez, marquez, archivez et alertez automatiquement selon des conditions combinables.",
                actions=[
                    html.Button(
                        [icon("play"), " Appliquer maintenant"],
                        id="filters-apply-now",
                        n_clicks=0,
                        className="btn btn-sm btn-primary",
                    ),
                ],
            ),
            stats,
            rules_card,
            html.Div(style={"height": "16px"}),
            test_card,
            dcc.Store(id="filter-conditions-store", data=[]),
            dcc.Store(id="filter-edit-id", data=None),
            dcc.Store(id="filter-delete-id", data=None),
            dcc.Store(id="filters-refresh", data=0),
            dcc.ConfirmDialog(
                id="filter-delete-dialog",
                message="Supprimer définitivement cette règle de filtrage ?",
            ),
            editor_modal,
        ]
    )
