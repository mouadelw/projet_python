"""Contrats simples des pages Dash (création et IDs uniques par page)."""

from __future__ import annotations

import json

from dash.development.base_component import Component

from layouts import (
    archive_layout,
    automation_layout,
    compose_layout,
    dashboard_layout,
    filters_layout,
    inbox_layout,
    main_layout,
    settings_layout,
    statistics_layout,
)


def _walk(component):
    if isinstance(component, (list, tuple)):
        for item in component:
            yield from _walk(item)
    elif isinstance(component, Component):
        yield component
        yield from _walk(getattr(component, "children", None))


def test_all_eight_page_layouts_render_with_unique_component_ids():
    pages = [
        dashboard_layout.layout,
        compose_layout.layout,
        inbox_layout.layout,
        filters_layout.layout,
        automation_layout.layout,
        archive_layout.layout,
        statistics_layout.layout,
        settings_layout.layout,
    ]

    for build_page in pages:
        page = build_page()
        ids = []
        for item in _walk(page):
            component_id = getattr(item, "id", None)
            if component_id is not None:
                ids.append(json.dumps(component_id, sort_keys=True) if isinstance(component_id, dict) else component_id)
        duplicates = sorted({component_id for component_id in ids if ids.count(component_id) > 1})
        assert not duplicates, f"Duplicate IDs in {build_page.__module__}: {duplicates}"

    dashboard_ids = {getattr(item, "id", None) for item in _walk(dashboard_layout.layout())}
    chart_ids = {component_id for component_id in dashboard_ids if isinstance(component_id, str) and component_id.startswith("chart-")}
    assert len(chart_ids) == 7


def test_global_theme_callback_target_exists_in_topbar():
    ids = {getattr(item, "id", None) for item in _walk(main_layout.topbar()) if isinstance(getattr(item, "id", None), str)}

    assert "theme-icon" in ids
    assert "theme-label" in ids
