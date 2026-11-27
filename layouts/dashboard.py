from datetime import datetime

import plotly.graph_objects as go
from dash import dcc, html

from services.dashboard_service import dashboard_data, ensure_demo_data


def layout():
    ensure_demo_data()
    data = dashboard_data()
    recent = data["recent"]
    recent_items = [
        html.Li(
            [
                html.Div(
                    [
                        html.Strong(email["subject"] or "(No subject)"),
                        html.Span(email["recipient"], className="email-recipient"),
                    ],
                    className="recent-heading",
                ),
                html.P(email["preview"], className="email-preview"),
                html.Time(
                    email["sent_at"].strftime("%b %d, %Y")
                    if isinstance(email["sent_at"], datetime)
                    else "",
                    className="email-date",
                ),
            ],
            className="recent-email",
        )
        for email in recent
    ]
    if not recent_items:
        recent_items = [html.Li("No sent emails yet.", className="empty-state")]

    chart = go.Figure(
        go.Bar(
            x=data["chart_dates"],
            y=data["chart_counts"],
            marker_color="#356ae6",
            hovertemplate="%{x}: %{y} email(s)<extra></extra>",
        )
    )
    chart.update_layout(
        height=280,
        margin={"l": 8, "r": 8, "t": 12, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        xaxis={"showgrid": False, "title": None},
        yaxis={"rangemode": "tozero", "gridcolor": "#e8edf4", "title": None},
        font={"color": "#536176"},
    )
    return html.Main(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.H1("Mini Dashboard"),
                            html.P("A quick view of your sent email activity."),
                        ]
                    ),
                    html.Span("Demo Data", className="demo-label")
                    if data["demo_visible"]
                    else None,
                ],
                className="page-heading",
            ),
            html.Section(
                [
                    html.Article(
                        [
                            html.P("Total emails sent"),
                            html.Strong(data["total_sent"], id="dashboard-total"),
                        ],
                        className="stat-card",
                    ),
                    html.Article(
                        [html.P("Sent today"), html.Strong(data["sent_today"], id="dashboard-today")],
                        className="stat-card",
                    ),
                ],
                className="stats-grid",
            ),
            html.Section(
                [
                    html.Div(
                        [
                            html.H2("Last 7 days"),
                            html.P(
                                "Fictional demo activity."
                                if data["chart_is_demo"]
                                else "Successful sends from your database."
                            ),
                        ]
                    ),
                    dcc.Graph(
                        id="dashboard-chart",
                        figure=chart,
                        config={"displayModeBar": False, "responsive": True},
                    ),
                ],
                className="panel chart-panel",
            ),
            html.Section(
                [
                    html.H2("Recent sent emails"),
                    html.Ul(recent_items, id="dashboard-recent", className="recent-list"),
                ],
                className="panel recent-panel",
            ),
        ],
        className="dashboard-page",
    )
