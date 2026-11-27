"""Page de composition d'email (simple et personnalisée)."""

from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from services.settings_service import default_account
from utils.sanitizer import email_html_document
from utils.ui import empty_state, icon, info_callout, page_intro, section_card


def _account_options() -> list[dict]:
    address = default_account()
    if not address:
        return [{"label": "Configurez votre compte Gmail dans Réglages", "value": ""}]
    return [{"label": address, "value": address}]


def layout():
    compose_form = section_card(
        "Rédiger un message",
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.Label("Compte expéditeur", className="form-label"),
                                dbc.Select(id="compose-sender", options=_account_options(), value=_account_options()[0]["value"]),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Format", className="form-label"),
                                dbc.Select(
                                    id="compose-format",
                                    options=[
                                        {"label": "Texte brut", "value": "text"},
                                        {"label": "HTML", "value": "html"},
                                    ],
                                    value="text",
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Destinataires", className="form-label"),
                                dbc.Textarea(
                                    id="compose-to",
                                    placeholder="alice@example.com, bob@example.com",
                                    rows=2,
                                ),
                                html.Div("Séparez plusieurs adresses par une virgule.", className="form-text"),
                            ],
                            className="is-wide",
                        ),
                        html.Div(
                            [
                                html.Label("Cc", className="form-label"),
                                dcc.Input(type="text", id="compose-cc", placeholder="Copie visible", className="form-control"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Cci", className="form-label"),
                                dcc.Input(type="text", id="compose-bcc", placeholder="Copie invisible", className="form-control"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Sujet", className="form-label"),
                                dcc.Input(
                                    type="text",
                                    id="compose-subject",
                                    placeholder="Objet de votre email",
                                    className="form-control",
                                    maxLength=240,
                                ),
                            ],
                            className="is-wide",
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Label("Message", className="form-label"),
                                        html.Button(
                                            [icon("text-paragraph"), " Insérer la signature"],
                                            id="compose-insert-signature",
                                            n_clicks=0,
                                            className="mf-link-btn",
                                            type="button",
                                        ),
                                    ],
                                    className="mf-inline",
                                    style={"justifyContent": "space-between"},
                                ),
                                dbc.Textarea(
                                    id="compose-body",
                                    placeholder="Bonjour,\n\nVotre message…",
                                    rows=14,
                                    style={"fontFamily": "inherit"},
                                ),
                                html.Div(
                                    "Le format HTML accepte les balises. Le HTML est nettoyé avant l'aperçu et l'envoi.",
                                    className="form-text",
                                ),
                            ],
                            className="is-wide",
                        ),
                    ],
                    className="mf-form-grid",
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        icon("magic"),
                                        html.Div(
                                            [
                                                html.Div("Email personnalisé", className="mf-rule-name"),
                                                html.Div(
                                                    "Envoyez un message différent à chaque destinataire avec des variables.",
                                                    className="mf-rule-conditions",
                                                ),
                                            ]
                                        ),
                                    ],
                                    className="mf-inline",
                                    style={"alignItems": "flex-start"},
                                ),
                                dbc.Switch(
                                    id="compose-personalize",
                                    label="Activer la personnalisation",
                                    value=False,
                                    className="mf-right",
                                ),
                            ],
                            className="mf-inline",
                            style={"justifyContent": "space-between", "marginTop": "18px"},
                        ),
                        html.Div(
                            [
                                info_callout(
                                    "Variables disponibles : {{first_name}}, {{last_name}}, {{email}}. "
                                    "Chaque destinataire reçoit un message individuel : les adresses ne sont jamais exposées.",
                                    "info",
                                    "info-circle",
                                ),
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Label("Liste CSV", className="form-label"),
                                                dcc.Upload(
                                                    id="compose-csv",
                                                    children=html.Div(
                                                        [
                                                            icon("filetype-csv", "mf-upload-icon"),
                                                            html.Div("Importer un CSV", className="mf-upload-title"),
                                                            html.Div(
                                                                "Colonnes : email, first_name, last_name",
                                                                className="mf-upload-hint",
                                                            ),
                                                        ]
                                                    ),
                                                    className="mf-upload",
                                                    multiple=False,
                                                    accept=".csv",
                                                ),
                                            ]
                                        ),
                                        html.Div(
                                            [
                                                html.Label("Ou saisie manuelle", className="form-label"),
                                                dbc.Textarea(
                                                    id="compose-manual-recipients",
                                                    placeholder="alice@example.com, Alice, Martin\nalice@example.com;Alice;Martin",
                                                    rows=4,
                                                ),
                                                html.Button(
                                                    [icon("check2"), " Analyser la liste"],
                                                    id="compose-parse-manual",
                                                    n_clicks=0,
                                                    className="btn btn-sm btn-soft",
                                                    style={"marginTop": "7px"},
                                                ),
                                            ]
                                        ),
                                    ],
                                    className="mf-form-grid",
                                    style={"marginTop": "12px"},
                                ),
                                html.Div(id="compose-recipients-summary", className="mf-callout", style={"marginTop": "10px"}),
                                html.Div(
                                    [
                                        html.Label("Aperçu personnalisé pour", className="form-label"),
                                        dbc.Select(id="compose-preview-recipient", options=[], value=None),
                                    ],
                                    style={"marginTop": "10px"},
                                ),
                                html.Div(id="compose-personal-preview", style={"marginTop": "10px"}),
                            ],
                            id="compose-personal-panel",
                            style={"display": "none", "marginTop": "14px"},
                        ),
                    ],
                    style={"marginTop": "4px"},
                ),
                html.Div(
                    [
                        html.Label("Pièces jointes", className="form-label"),
                        dcc.Upload(
                            id="compose-upload",
                            children=html.Div(
                                [
                                    icon("paperclip", "mf-upload-icon"),
                                    html.Div("Glissez-déposez ou cliquez pour joindre", className="mf-upload-title"),
                                    html.Div(
                                        "PDF, DOCX, XLSX, PPTX, TXT, CSV, images, ZIP — 8 Mo max par fichier",
                                        className="mf-upload-hint",
                                    ),
                                ]
                            ),
                            className="mf-upload",
                            multiple=True,
                        ),
                        html.Div(id="compose-attachment-chips", className="mf-attachment-chips"),
                        dcc.Store(id="compose-attachment-store", data=[]),
                    ],
                    style={"marginTop": "16px"},
                ),
                dcc.Store(id="compose-recipients-store", data=[]),
                dcc.Store(id="compose-drafts-refresh", data=0),
                dcc.Store(id="compose-status-store", data=None),
                dcc.Store(id="compose-reset-store", data=0),
                html.Div(id="compose-status", style={"marginTop": "14px"}),
                html.Div(
                    [
                        html.Button(
                            [icon("send"), " Envoyer"],
                            id="compose-send",
                            n_clicks=0,
                            className="btn btn-primary",
                        ),
                        html.Button(
                            [icon("save"), " Enregistrer le brouillon"],
                            id="compose-save-draft",
                            n_clicks=0,
                            className="btn btn-soft",
                        ),
                        html.Button(
                            [icon("eraser"), " Vider"],
                            id="compose-clear",
                            n_clicks=0,
                            className="btn btn-ghost mf-right",
                        ),
                    ],
                    className="mf-compose-actions",
                ),
            ]
        ),
        icon_name="pencil-square",
    )

    preview = section_card(
        "Aperçu de l'email",
        html.Div(
            [
                html.Div(id="compose-preview-subject", className="mf-preview-subject", children="Sans objet"),
                html.Div(id="compose-preview-meta", className="mf-preview-meta", children="À : —"),
                html.Iframe(
                    id="compose-preview-body",
                    sandbox="",
                    srcDoc=email_html_document("<p>Votre message apparaîtra ici.</p>", dark=False),
                    style={"width": "100%", "height": "330px", "border": "0"},
                    className="mf-preview-body",
                ),
            ],
            className="mf-preview-frame",
            style={"padding": "14px"},
        ),
        subtitle="Rendu sécurisé, sans exécution de scripts",
        icon_name="eye",
        class_name="mf-preview-card",
    )

    drafts = section_card(
        "Brouillons enregistrés",
        html.Div(id="compose-drafts", children=empty_state("Aucun brouillon", "Vos brouillons apparaîtront ici.", "file-earmark", compact=True)),
        subtitle="Reprenez un message là où vous l'avez laissé",
        icon_name="file-earmark-text",
    )

    confirm_modal = dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle([icon("shield-check"), " Confirmer l'envoi"])),
            dbc.ModalBody(
                [
                    html.Div(id="compose-confirm-body"),
                    dbc.Checkbox(
                        id="compose-confirm-check",
                        label="Je confirme avoir vérifié les destinataires et le contenu du message.",
                        value=False,
                        className="mt-3",
                    ),
                    html.Div(
                        "En mode démonstration, aucun email réel n'est envoyé : les envois sont simulés et enregistrés.",
                        className="mf-callout mf-callout-warning",
                        style={"marginTop": "12px"},
                    ),
                ]
            ),
            dbc.ModalFooter(
                [
                    dbc.Button("Annuler", id="compose-cancel-send", color="light", n_clicks=0),
                    dbc.Button(
                        [icon("send"), " Confirmer l'envoi"],
                        id="compose-confirm-send",
                        color="primary",
                        n_clicks=0,
                        disabled=True,
                    ),
                ]
            ),
        ],
        id="compose-confirm-modal",
        centered=True,
        size="lg",
        backdrop="static",
        is_open=False,
    )

    return html.Div(
        [
            page_intro(
                "Composer un email",
                "Rédigez un message simple ou personnalisé, ajoutez des pièces jointes et prévisualisez le rendu avant l'envoi.",
                actions=[
                    dcc.Link([icon("gear"), " Réglages SMTP"], href="/settings", className="btn btn-sm btn-soft"),
                ],
            ),
            html.Div([compose_form, html.Div([preview, drafts])], className="mf-compose-grid"),
            confirm_modal,
        ]
    )
