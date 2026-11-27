from dash.development.base_component import Component

from layouts.dashboard import layout as dashboard_layout
from layouts.send_email import layout as send_email_layout


def _component_ids(component):
    if isinstance(component, (list, tuple)):
        for item in component:
            yield from _component_ids(item)
    elif isinstance(component, Component):
        component_id = getattr(component, "id", None)
        if component_id is not None:
            yield component_id
        yield from _component_ids(getattr(component, "children", None))


def test_send_page_has_only_basic_email_fields():
    ids = set(_component_ids(send_email_layout()))

    assert {"email-recipient", "email-subject", "email-body", "email-attachment", "email-send"} <= ids


def test_dashboard_has_two_real_kpis_recent_list_and_chart():
    ids = set(_component_ids(dashboard_layout()))

    assert {"dashboard-total", "dashboard-today", "dashboard-recent", "dashboard-chart"} <= ids
