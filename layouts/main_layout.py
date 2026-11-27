"""Coquille principale : sidebar, topbar, thème, toast et routage."""

from __future__ import annotations

from dash import dcc, html
import dash_bootstrap_components as dbc

from utils.ui import avatar, icon

NAV_SECTIONS = [
    (
        "Pilotage",
        [
            ("dashboard", "/", "Tableau de bord", "speedometer2"),
            ("statistics", "/statistics", "Statistiques", "bar-chart-line"),
        ],
    ),
    (
        "Messagerie",
        [
            ("compose", "/compose", "Composer un email", "pencil-square"),
            ("inbox", "/inbox", "Boîte de réception", "inbox"),
            ("archive", "/archive", "Archives", "archive"),
        ],
    ),
    (
        "Automatisation",
        [
            ("filters", "/filters", "Règles de filtrage", "funnel"),
            ("automation", "/automation", "Automatisation & alertes", "lightning-charge"),
        ],
    ),
    ("Système", [("settings", "/settings", "Réglages", "gear")]),
]

NAV_ITEMS = [item for _, items in NAV_SECTIONS for item in items]
NAV_KEYS = [item[0] for item in NAV_ITEMS]
NAV_PATHS = {item[1]: item[0] for item in NAV_ITEMS}


def sidebar():
    sections = []
    for section_title, items in NAV_SECTIONS:
        sections.append(html.Div(section_title, className="mf-nav-section-title"))
        for key, path, label, icon_name in items:
            sections.append(
                dcc.Link(
                    [
                        html.Span(icon(icon_name), className="mf-nav-icon"),
                        html.Span(label, className="mf-nav-label"),
                        html.Span(id=f"nav-count-{key}", className="mf-nav-count"),
                    ],
                    href=path,
                    id=f"nav-{key}",
                    className="mf-nav-link",
                )
            )

    return html.Aside(
        [
            dcc.Link(
                [
                    html.Div(icon("send"), className="mf-brand-icon"),
                    html.Div(
                        [
                            html.Div("MailFlow", className="mf-brand-name"),
                            html.Div("Email Automation", className="mf-brand-sub"),
                        ]
                    ),
                ],
                href="/",
                className="mf-brand",
            ),
            html.Nav(sections, className="mf-nav"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(id="sidebar-auto-dot", className="mf-status-dot is-stopped"),
                                    html.Span("Automatisation", className="mf-sidebar-card-label"),
                                ],
                                className="mf-sidebar-card-top",
                            ),
                            html.Div(id="sidebar-auto-state", children="En veille", className="mf-sidebar-state"),
                            html.Div("Synchronisation périodique", className="mf-sidebar-hint"),
                            dcc.Link(
                                ["Configurer ", icon("arrow-right")],
                                href="/automation",
                                className="mf-sidebar-link",
                            ),
                        ],
                        className="mf-sidebar-card",
                    ),
                    html.Div("MailFlow v1.0 · Projet Python", className="mf-sidebar-footer"),
                ],
                className="mf-sidebar-bottom",
            ),
        ],
        id="sidebar",
        className="mf-sidebar",
    )


def topbar():
    return html.Header(
        [
            html.Div(
                [
                    html.Button(
                        icon("list"),
                        id="sidebar-toggle",
                        n_clicks=0,
                        className="mf-icon-btn mf-menu-btn",
                        title="Ouvrir le menu",
                    ),
                    html.Div(
                        [
                            html.Span("MailFlow", className="mf-breadcrumb-root"),
                            icon("chevron-right", "mf-breadcrumb-sep"),
                            html.Span("Tableau de bord", id="topbar-current", className="mf-breadcrumb-current"),
                        ],
                        className="mf-breadcrumb",
                    ),
                ],
                className="mf-topbar-left",
            ),
            html.Div(
                [
                    dcc.Link(
                        [icon("plus-lg"), html.Span("Nouveau message", className="d-none d-md-inline")],
                        href="/compose",
                        className="btn btn-primary btn-sm mf-topbar-cta",
                    ),
                    html.Button(
                        [
                            html.I(id="theme-icon", className="bi bi-moon-stars mf-theme-icon"),
                            html.Span("Sombre", id="theme-label", className="mf-theme-label"),
                        ],
                        id="theme-toggle",
                        n_clicks=0,
                        className="mf-icon-btn mf-theme-btn",
                        title="Changer de thème",
                    ),
                    dcc.Link(
                        [
                            icon("bell"),
                            html.Span("0", id="topbar-unread", className="mf-notify-badge"),
                        ],
                        href="/inbox",
                        className="mf-icon-btn mf-notify-btn",
                        title="Emails non lus",
                    ),
                    html.Div(
                        [
                            avatar("Compte Gmail", "", "sm"),
                            html.Div(
                                [
                                    html.Div("Compte Gmail", className="mf-user-name"),
                                    html.Div("Non configuré", id="topbar-user-email", className="mf-user-mail"),
                                ],
                                className="mf-user-meta",
                            ),
                        ],
                        className="mf-user",
                    ),
                ],
                className="mf-topbar-right",
            ),
        ],
        className="mf-topbar",
    )


def layout():
    return html.Div(
        [
            dcc.Location(id="url"),
            dcc.Store(id="theme-store", storage_type="local", data="light"),
            dcc.Store(id="toast-store", data=None),
            dcc.Store(id="page-title-store", data="Tableau de bord"),
            html.Div(id="document-title", style={"display": "none"}),
            dcc.Store(id="compose-prefill", data=None),
            dcc.Interval(id="global-interval", interval=12000, n_intervals=0),
            sidebar(),
            html.Div(id="sidebar-overlay", className="mf-sidebar-overlay", n_clicks=0),
            html.Div(
                [
                    topbar(),
                    html.Main(id="page-content", className="mf-content"),
                    html.Footer(
                        [
                            html.Span("MailFlow — Email Automation & Analytics Dashboard"),
                            html.Span("Python · Flask · Dash · Pandas · Plotly"),
                        ],
                        className="mf-footer",
                    ),
                ],
                className="mf-main",
            ),
            dbc.Toast(
                id="global-toast",
                header="Notification",
                is_open=False,
                duration=4500,
                icon="success",
                dismissable=True,
                className="mf-toast",
                style={
                    "position": "fixed",
                    "top": "84px",
                    "right": "22px",
                    "width": "370px",
                    "zIndex": 2100,
                },
            ),
        ],
        id="mf-app",
        className="mf-app",
    )
