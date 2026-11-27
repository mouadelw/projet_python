"""Réglages du compte Gmail, de la synchronisation et des catégories."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from utils.ui import icon, info_callout, page_intro, section_card


def layout():
    gmail = section_card(
        "Connexion Gmail",
        html.Div(
            [
                info_callout(
                    "Utilisez l'adresse Gmail et un mot de passe d'application Google. "
                    "Le même compte est utilisé pour SMTP (STARTTLS) et IMAP (SSL).",
                    "info",
                    "info-circle",
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Label("Adresse Gmail", className="form-label"),
                                dcc.Input(
                                    type="email",
                                    id="settings-gmail-address",
                                    className="form-control",
                                    placeholder="vous@gmail.com",
                                    autoComplete="email",
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Mot de passe d'application", className="form-label"),
                                dcc.Input(
                                    type="password",
                                    id="settings-gmail-password",
                                    className="form-control",
                                    placeholder="Laisser vide pour conserver le mot de passe enregistré",
                                    autoComplete="new-password",
                                ),
                                html.Div(id="settings-gmail-password-state", className="form-text"),
                            ]
                        ),
                    ],
                    className="mf-form-grid",
                    style={"marginTop": "14px"},
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                icon("send"),
                                html.Div(
                                    [
                                        html.Strong("SMTP Gmail"),
                                        html.Div("smtp.gmail.com · port 587 · STARTTLS", className="mf-muted mf-small"),
                                    ]
                                ),
                                html.Button(
                                    [icon("plug"), " Tester SMTP"],
                                    id="settings-test-smtp",
                                    n_clicks=0,
                                    className="btn btn-sm btn-soft mf-right",
                                ),
                            ],
                            className="mf-inline mf-status-row",
                        ),
                        html.Div(id="settings-smtp-status", className="mf-status-box"),
                        html.Div(
                            [
                                icon("inbox"),
                                html.Div(
                                    [
                                        html.Strong("IMAP Gmail"),
                                        html.Div("imap.gmail.com · port 993 · SSL", className="mf-muted mf-small"),
                                    ]
                                ),
                                html.Button(
                                    [icon("plug"), " Tester IMAP"],
                                    id="settings-test-imap",
                                    n_clicks=0,
                                    className="btn btn-sm btn-soft mf-right",
                                ),
                            ],
                            className="mf-inline mf-status-row",
                            style={"marginTop": "12px"},
                        ),
                        html.Div(id="settings-imap-status", className="mf-status-box"),
                    ],
                    style={"marginTop": "14px"},
                ),
            ]
        ),
        subtitle="Connexion réelle aux serveurs Google — aucune simulation",
        icon_name="google",
    )

    automation = section_card(
        "Synchronisation et signature",
        html.Div(
            [
                html.Div(
                    [
                        html.Label("Intervalle de synchronisation (minutes)", className="form-label"),
                        dcc.Input(
                            type="number",
                            id="settings-sync-interval",
                            className="form-control",
                            value=15,
                            min=1,
                            max=1440,
                        ),
                    ]
                ),
                html.Div(
                    [
                        html.Label("Signature par défaut", className="form-label"),
                        dbc.Textarea(id="settings-signature", rows=4),
                        html.Div("Utilisable depuis l'éditeur via « Insérer la signature ».", className="form-text"),
                    ],
                    className="is-wide",
                ),
            ],
            className="mf-form-grid",
        ),
        subtitle="Le planificateur se démarre depuis la page Automatisation.",
        icon_name="clock-history",
    )

    categories = section_card(
        "Catégories personnalisées",
        html.Div(
            [
                html.Div(id="settings-categories", className="mf-scroll-y"),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Label("Nom", className="form-label"),
                                dcc.Input(type="text", id="settings-cat-name", className="form-control", placeholder="Ex. Clients VIP"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Couleur", className="form-label"),
                                dcc.Input(type="color", id="settings-cat-color", className="form-control form-control-color", value="#2563eb"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Description", className="form-label"),
                                dcc.Input(type="text", id="settings-cat-desc", className="form-control", placeholder="Description courte"),
                            ],
                            className="is-wide",
                        ),
                    ],
                    className="mf-form-grid",
                    style={"marginTop": "12px"},
                ),
                html.Button(
                    [icon("plus-lg"), " Ajouter la catégorie"],
                    id="settings-cat-add",
                    n_clicks=0,
                    className="btn btn-sm btn-soft",
                    style={"marginTop": "10px"},
                ),
            ]
        ),
        subtitle="Utilisées par les filtres, les archives et les graphiques",
        icon_name="tags",
    )

    security = section_card(
        "Sécurité et confidentialité",
        html.Div(
            [
                info_callout(
                    "Le mot de passe d'application est chiffré localement avec Fernet et n'est jamais renvoyé au navigateur. "
                    "Le fichier .env reste ignoré par Git.",
                    "success",
                    "shield-lock",
                ),
                html.Div(
                    [
                        html.Div([icon("check2-circle"), " STARTTLS/SSL avec validation de certificat"], className="mf-category-row"),
                        html.Div([icon("check2-circle"), " Mots de passe masqués et chiffrés"], className="mf-category-row"),
                        html.Div([icon("check2-circle"), " Limite de taille et de type des pièces jointes"], className="mf-category-row"),
                        html.Div([icon("check2-circle"), " Confirmation avant envoi groupé"], className="mf-category-row"),
                        html.Div([icon("check2-circle"), " Aucune suppression définitive des emails"], className="mf-category-row"),
                    ],
                    style={"marginTop": "12px"},
                ),
            ]
        ),
        subtitle="Utilisation locale sur 127.0.0.1",
        icon_name="shield-check",
    )

    return html.Div(
        [
            page_intro(
                "Réglages Gmail",
                "Configurez votre compte Google et testez les connexions SMTP et IMAP.",
                actions=[
                    html.Button(
                        [icon("check2"), " Enregistrer"],
                        id="settings-save",
                        n_clicks=0,
                        className="btn btn-sm btn-primary",
                    ),
                ],
            ),
            html.Div([gmail, automation, categories, security], className="mf-settings-grid"),
            dcc.Store(id="settings-categories-refresh", data=0),
        ]
    )
