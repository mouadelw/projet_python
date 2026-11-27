"""Page Automatisation & alertes."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from utils.ui import empty_state, icon, kpi_card, page_intro, section_card


def layout():
    scheduler = section_card(
        "Planificateur",
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.Span(id="auto-state-dot", className="mf-status-dot is-stopped"),
                                html.Span("État", className="mf-meta-label"),
                                html.Span(id="auto-state-text", className="mf-rule-name", children="Arrêté"),
                            ],
                            className="mf-inline",
                        ),
                        html.Div(id="auto-state-badge", className="mf-inline"),
                    ],
                    className="mf-inline",
                    style={"justifyContent": "space-between", "marginBottom": "14px"},
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div("Dernière exécution", className="mf-meta-label"),
                                html.Div("—", id="auto-last-run", className="mf-small"),
                            ],
                            className="mf-mini-stat",
                        ),
                        html.Div(
                            [
                                html.Div("Prochaine exécution", className="mf-meta-label"),
                                html.Div("—", id="auto-next-run", className="mf-small"),
                            ],
                            className="mf-mini-stat",
                        ),
                        html.Div(
                            [
                                html.Div("Intervalle", className="mf-meta-label"),
                                html.Div("—", id="auto-interval-display", className="mf-small"),
                            ],
                            className="mf-mini-stat",
                        ),
                        html.Div(
                            [
                                html.Div("Mode", className="mf-meta-label"),
                                html.Div("—", id="auto-mode-display", className="mf-small"),
                            ],
                            className="mf-mini-stat",
                        ),
                    ],
                    className="mf-stat-grid",
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Label("Intervalle de synchronisation (minutes)", className="form-label"),
                                dcc.Input(
                                    type="number",
                                    id="auto-interval",
                                    value=15,
                                    min=1,
                                    max=1440,
                                    className="form-control",
                                    style={"maxWidth": "160px"},
                                ),
                            ]
                        ),
                        html.Button(
                            [icon("save"), " Enregistrer l'intervalle"],
                            id="auto-save-interval",
                            n_clicks=0,
                            className="btn btn-sm btn-soft",
                        ),
                        html.Button(
                            [icon("play-fill"), " Démarrer"],
                            id="auto-start",
                            n_clicks=0,
                            className="btn btn-sm btn-primary",
                        ),
                        html.Button(
                            [icon("stop-fill"), " Arrêter"],
                            id="auto-stop",
                            n_clicks=0,
                            className="btn btn-sm btn-danger-soft",
                        ),
                        html.Button(
                            [icon("lightning-charge-fill"), " Exécuter maintenant"],
                            id="auto-run-now",
                            n_clicks=0,
                            className="btn btn-sm btn-soft mf-right",
                        ),
                    ],
                    className="mf-form-actions",
                    style={"alignItems": "flex-end"},
                ),
                html.Div(
                    "La synchronisation, le filtrage, l'archivage et les alertes sont exécutés dans un thread "
                    "d'arrière-plan unique. Le planificateur ne démarre jamais deux instances.",
                    className="mf-callout",
                    style={"marginTop": "12px"},
                ),
            ]
        ),
        subtitle="Synchronisation périodique de la boîte et traitement automatique",
        icon_name="clock-history",
    )

    stats = html.Div(
        [
            kpi_card("auto-stat-processed", "Emails traités", "cpu", "blue", "traitement automatique"),
            kpi_card("auto-stat-filtered", "Emails filtrés", "funnel", "violet", "règles appliquées"),
            kpi_card("auto-stat-archived", "Archivés", "archive", "amber", "sans suppression"),
            kpi_card("auto-stat-alerts", "Alertes", "bell", "red", "événements déclenchés"),
        ],
        className="mf-stat-grid",
        style={"marginBottom": "18px"},
    )

    alert_rules = section_card(
        "Règles d'alerte",
        html.Div(
            id="alert-rules-list",
            children=empty_state("Chargement des alertes…", "", "hourglass-split", compact=True),
            className="mf-rule-list",
        ),
        subtitle="Envoyez une alerte lorsqu'un email correspond à une condition",
        icon_name="bell",
        actions=html.Button(
            [icon("plus-lg"), " Nouvelle alerte"],
            id="alert-new",
            n_clicks=0,
            className="btn btn-sm btn-primary",
        ),
    )

    alert_events = section_card(
        "Événements d'alerte récents",
        html.Div(id="alert-events-table", className="mf-table-wrap"),
        subtitle="Journal anti-doublon des alertes déclenchées",
        icon_name="journal-text",
        body_class="is-flush",
    )

    runs = section_card(
        "Historique des exécutions",
        html.Div(id="auto-runs-table", className="mf-table-wrap"),
        subtitle="Synchronisations, filtrages, archivages et alertes",
        icon_name="list-check",
        body_class="is-flush",
    )

    alert_modal = dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle([icon("bell"), " Règle d'alerte"])),
            dbc.ModalBody(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Label("Nom de la règle", className="form-label"),
                                    dcc.Input(type="text", id="alert-name", className="form-control", maxLength=160),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Destinataire de l'alerte", className="form-label"),
                                    dcc.Input(type="email", id="alert-recipient", className="form-control", placeholder="alertes@example.com"),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Condition", className="form-label"),
                                    dbc.Select(
                                        id="alert-cond-type",
                                        options=[
                                            {"label": "Le corps contient un mot-clé", "value": "keyword"},
                                            {"label": "Le sujet contient", "value": "subject"},
                                            {"label": "L'expéditeur contient", "value": "sender"},
                                            {"label": "Le sujet correspond à une regex", "value": "regex"},
                                            {"label": "Contient une pièce jointe de type", "value": "attachment"},
                                        ],
                                        value="keyword",
                                    ),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Valeur", className="form-label"),
                                    dcc.Input(type="text", id="alert-cond-value", className="form-control", placeholder="urgent, facture, pdf…"),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Filtre expéditeur (optionnel)", className="form-label"),
                                    dcc.Input(type="text", id="alert-sender-filter", className="form-control", placeholder="ex. camille.martin"),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Sujet de l'alerte", className="form-label"),
                                    dcc.Input(type="text", id="alert-subject", className="form-control", value="Alerte MailFlow : {{subject}}"),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Label("Message de l'alerte", className="form-label"),
                                    dbc.Textarea(
                                        id="alert-message",
                                        rows=6,
                                        value="Alerte déclenchée par MailFlow.\n\nDe : {{sender_name}} <{{sender}}>\nSujet : {{subject}}\n\n{{snippet}}",
                                    ),
                                ],
                                className="is-wide",
                            ),
                            html.Div(
                                [dbc.Switch(id="alert-active", label="Règle active", value=True)],
                                className="is-wide",
                            ),
                        ],
                        className="mf-form-grid",
                    ),
                    html.Div(
                        "Variables disponibles : {{sender}}, {{sender_name}}, {{subject}}, {{snippet}}, {{category}}, {{date}}, {{rule_name}}.",
                        className="mf-callout",
                        style={"marginTop": "12px"},
                    ),
                ]
            ),
            dbc.ModalFooter(
                [
                    dbc.Button("Annuler", id="alert-cancel", color="light", n_clicks=0),
                    dbc.Button([icon("check2"), " Enregistrer"], id="alert-save", color="primary", n_clicks=0),
                ]
            ),
        ],
        id="alert-modal",
        size="lg",
        centered=True,
        scrollable=True,
        is_open=False,
    )

    return html.Div(
        [
            page_intro(
                "Automatisation & alertes",
                "Surveillez la boîte de réception en continu, appliquez vos règles et recevez des alertes ciblées.",
                actions=[
                    html.Button(
                        [icon("lightning-charge-fill"), " Exécuter maintenant"],
                        id="auto-run-now-top",
                        n_clicks=0,
                        className="btn btn-sm btn-primary",
                    ),
                ],
            ),
            scheduler,
            html.Div(style={"height": "16px"}),
            stats,
            alert_rules,
            html.Div(style={"height": "16px"}),
            alert_events,
            html.Div(style={"height": "16px"}),
            runs,
            dcc.Interval(id="auto-interval-tick", interval=10000, n_intervals=0),
            dcc.Store(id="auto-command-store", data=0),
            dcc.Store(id="auto-refresh", data=0),
            dcc.Store(id="alert-edit-id", data=None),
            dcc.Store(id="alert-delete-id", data=None),
            dcc.ConfirmDialog(id="alert-delete-dialog", message="Supprimer définitivement cette règle d'alerte ?"),
            alert_modal,
        ]
    )
