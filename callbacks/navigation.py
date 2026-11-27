from dash import Input, Output

from layouts.dashboard import layout as dashboard_layout
from layouts.send_email import layout as send_email_layout


def register(app):
    @app.callback(Output("page-content", "children"), Input("main-nav", "value"))
    def render_page(page):
        return send_email_layout() if page == "send" else dashboard_layout()
