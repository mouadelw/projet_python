from dash import dcc, html

from layouts.dashboard import layout as dashboard_layout


def layout():
    return html.Div(
        [
            html.Header(
                [
                    html.Div("MailFlow", className="brand"),
                    dcc.Tabs(
                        id="main-nav",
                        value="dashboard",
                        children=[
                            dcc.Tab(label="Mini Dashboard", value="dashboard"),
                            dcc.Tab(label="Send Email", value="send"),
                        ],
                    ),
                ],
                className="app-header",
            ),
            html.Div(dashboard_layout(), id="page-content", className="page-content"),
        ],
        className="app-shell",
    )
