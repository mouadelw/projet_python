"""Navigation, thème, sidebar, toast et statut global."""

from __future__ import annotations

from dash import Input, Output, State, clientside_callback, html, no_update

from layouts.main_layout import NAV_KEYS, NAV_PATHS
from layouts import (
    archive_layout,
    automation_layout,
    compose_layout,
    dashboard_layout,
    filters_layout,
    inbox_layout,
    settings_layout,
    statistics_layout,
)

PAGE_TITLES = {
    "dashboard": ("Tableau de bord", "Tableau de bord"),
    "compose": ("Composer un email", "Composer"),
    "inbox": ("Boîte de réception", "Boîte de réception"),
    "filters": ("Règles de filtrage", "Filtres"),
    "automation": ("Automatisation & alertes", "Automatisation"),
    "archive": ("Archives", "Archives"),
    "statistics": ("Statistiques", "Statistiques"),
    "settings": ("Réglages", "Réglages"),
}


def _normalize_path(pathname: str | None) -> str:
    path = (pathname or "/").split("?")[0].split("#")[0]
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return path or "/"


def _page_for_path(pathname: str | None) -> str:
    path = _normalize_path(pathname)
    return NAV_PATHS.get(path, "dashboard")


def _layout_for_page(page: str):
    return {
        "dashboard": dashboard_layout.layout,
        "compose": compose_layout.layout,
        "inbox": inbox_layout.layout,
        "filters": filters_layout.layout,
        "automation": automation_layout.layout,
        "archive": archive_layout.layout,
        "statistics": statistics_layout.layout,
        "settings": settings_layout.layout,
    }.get(page, dashboard_layout.layout)()


def register(app):
    outputs = [
        Output("page-content", "children"),
        Output("topbar-current", "children"),
        Output("page-title-store", "data"),
    ] + [Output(f"nav-{key}", "className") for key in NAV_KEYS]

    @app.callback(outputs, Input("url", "pathname"))
    def route(pathname):
        page = _page_for_path(pathname)
        title, breadcrumb = PAGE_TITLES[page]
        classes = [f"mf-nav-link{' active' if key == page else ''}" for key in NAV_KEYS]
        return [_layout_for_page(page), breadcrumb, title] + classes

    # Applique le thème au document et met à jour le libellé du bouton.
    clientside_callback(
        """
        function(theme) {
            const value = theme || 'light';
            document.documentElement.setAttribute('data-theme', value);
            document.documentElement.setAttribute('data-bs-theme', value);
            return [
                value === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars',
                value === 'dark' ? 'Clair' : 'Sombre'
            ];
        }
        """,
        Output("theme-icon", "className"),
        Output("theme-label", "children"),
        Input("theme-store", "data"),
    )

    clientside_callback(
        """
        function(n, theme) {
            if (!n) { return theme || 'light'; }
            return (theme === 'dark') ? 'light' : 'dark';
        }
        """,
        Output("theme-store", "data"),
        Input("theme-toggle", "n_clicks"),
        State("theme-store", "data"),
        prevent_initial_call=True,
    )

    clientside_callback(
        """
        function(n_toggle, n_overlay, pathname, current) {
            const ctx = dash_clientside.callback_context;
            const triggered = ctx.triggered.length ? ctx.triggered[0].prop_id : '';
            if (triggered.indexOf('sidebar-overlay') >= 0 || triggered.indexOf('url') >= 0) {
                return ['mf-sidebar', 'mf-sidebar-overlay'];
            }
            if (!n_toggle) { return ['mf-sidebar', 'mf-sidebar-overlay']; }
            const isOpen = (current || '').indexOf('open') >= 0;
            return isOpen
                ? ['mf-sidebar', 'mf-sidebar-overlay']
                : ['mf-sidebar open', 'mf-sidebar-overlay open'];
        }
        """,
        Output("sidebar", "className"),
        Output("sidebar-overlay", "className"),
        Input("sidebar-toggle", "n_clicks"),
        Input("sidebar-overlay", "n_clicks"),
        Input("url", "pathname"),
        State("sidebar", "className"),
    )

    clientside_callback(
        """
        function(title) {
            const value = (title || 'Tableau de bord') + ' · MailFlow';
            document.title = value;
            return value;
        }
        """,
        Output("document-title", "title"),
        Input("page-title-store", "data"),
    )

    @app.callback(
        Output("global-toast", "is_open"),
        Output("global-toast", "header"),
        Output("global-toast", "children"),
        Output("global-toast", "icon"),
        Output("global-toast", "className"),
        Input("toast-store", "data"),
        prevent_initial_call=True,
    )
    def show_toast(payload):
        if not payload:
            return False, no_update, no_update, no_update, "mf-toast"
        kind = payload.get("kind", "success")
        icon_name = {"success": "success", "danger": "danger", "warning": "warning", "info": "info"}.get(kind, "info")
        return True, payload.get("title", "Notification"), payload.get("message", ""), icon_name, f"mf-toast mf-toast-{kind}"

    @app.callback(
        Output("topbar-unread", "children"),
        Output("topbar-unread", "style"),
        Output("nav-count-inbox", "children"),
        Output("nav-count-inbox", "style"),
        Output("sidebar-auto-dot", "className"),
        Output("sidebar-auto-state", "children"),
        Output("topbar-user-email", "children"),
        Input("global-interval", "n_intervals"),
        Input("url", "pathname"),
    )
    def global_status(_n, _path):
        from services import email_scheduler, inbox_service, settings_service

        unread = inbox_service.unread_count()
        scheduler = email_scheduler.scheduler_status()
        address = settings_service.default_account() or "Non configuré"
        unread_style = {"display": "inline-flex" if unread else "none"}
        return (
            str(unread) if unread else "",
            unread_style,
            str(unread) if unread else "",
            {"display": "inline-flex" if unread else "none"},
            f"mf-status-dot {'is-running' if scheduler['running'] else 'is-stopped'}",
            "En marche" if scheduler["running"] else "En veille",
            address,
        )
