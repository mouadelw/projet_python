"""Thème commun des graphiques Plotly (clair / sombre)."""

from __future__ import annotations

import plotly.graph_objects as go

PRIMARY = "#2563eb"
PALETTE = [
    "#2563eb", "#06b6d4", "#8b5cf6", "#f59e0b",
    "#10b981", "#f43f5e", "#64748b", "#ec4899",
]
STATUS_COLORS = {
    "sent": "#10b981",
    "failed": "#f43f5e",
    "pending": "#f59e0b",
    "draft": "#94a3b8",
    "received": "#2563eb",
}
CATEGORY_COLORS = {
    "Factures": "#f59e0b",
    "Personnel": "#ec4899",
    "Travail": "#2563eb",
    "Projets": "#8b5cf6",
    "Notifications": "#06b6d4",
    "Important": "#f43f5e",
    "Autre": "#64748b",
}

GRAPH_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
    "displaylogo": False,
}

FONT_STACK = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
    "Helvetica, Arial, sans-serif"
)


def _colors(dark: bool) -> dict:
    return {
        "text": "#e2e8f0" if dark else "#334155",
        "muted": "#94a3b8" if dark else "#64748b",
        "grid": "rgba(148,163,184,0.16)" if dark else "rgba(100,116,139,0.14)",
        "hover_bg": "#1e293b" if dark else "#ffffff",
        "hover_text": "#f1f5f9" if dark else "#0f172a",
    }


def style_figure(
    fig: go.Figure,
    dark: bool = False,
    height: int = 320,
    showlegend: bool = False,
    margin: dict | None = None,
) -> go.Figure:
    colors = _colors(dark)
    fig.update_layout(
        template=None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": FONT_STACK, "size": 12, "color": colors["text"]},
        margin=margin or {"l": 8, "r": 8, "t": 8, "b": 8},
        height=height,
        showlegend=showlegend,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "x": 0,
            "font": {"size": 11, "color": colors["muted"]},
            "bgcolor": "rgba(0,0,0,0)",
        },
        hoverlabel={
            "bgcolor": colors["hover_bg"],
            "bordercolor": colors["grid"],
            "font": {"family": FONT_STACK, "size": 12, "color": colors["hover_text"]},
        },
        hovermode="x unified",
        bargap=0.32,
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor=colors["grid"],
        tickfont={"size": 11, "color": colors["muted"]},
        title_font={"size": 11, "color": colors["muted"]},
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=colors["grid"],
        zeroline=False,
        linecolor="rgba(0,0,0,0)",
        tickfont={"size": 11, "color": colors["muted"]},
        title_font={"size": 11, "color": colors["muted"]},
    )
    return fig


def empty_figure(message: str, dark: bool = False, height: int = 320) -> go.Figure:
    colors = _colors(dark)
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"size": 13, "color": colors["muted"], "family": FONT_STACK},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style_figure(fig, dark=dark, height=height)


def line_figure(
    x_values,
    y_values,
    name: str,
    color: str,
    dark: bool = False,
    height: int = 300,
    fill: bool = True,
    hover_label: str = "Emails",
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=list(x_values),
            y=list(y_values),
            mode="lines+markers",
            name=name,
            line={"color": color, "width": 2.4, "shape": "spline", "smoothing": 0.6},
            marker={"size": 5, "color": color, "line": {"width": 0}},
            fill="tozeroy" if fill else None,
            fillcolor=_rgba(color, 0.12) if fill else None,
            hovertemplate=f"%{{x|%d/%m/%Y}}<br><b>%{{y}}</b> {hover_label}<extra></extra>",
        )
    )
    return style_figure(fig, dark=dark, height=height)


def _rgba(hex_color: str, alpha: float) -> str:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    try:
        r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
        return f"rgba({r},{g},{b},{alpha})"
    except (ValueError, IndexError):
        return f"rgba(37,99,235,{alpha})"
