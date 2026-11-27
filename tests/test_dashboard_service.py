from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from database.db import init_db, session_scope
from database.models import SentEmail
from services.dashboard_service import dashboard_data, ensure_demo_data


def test_empty_database_gets_labeled_demo_data_but_zero_real_totals():
    ensure_demo_data(demo_mode=False)

    data = dashboard_data(demo_mode=False)

    assert data["total_sent"] == 0
    assert data["sent_today"] == 0
    assert data["demo_visible"] is True
    assert len(data["recent"]) == 5
    assert all(email["is_demo"] for email in data["recent"])
    assert data["chart_is_demo"] is True


def test_demo_records_are_not_counted_or_mixed_with_real_records():
    ensure_demo_data(demo_mode=True)
    with session_scope() as session:
        session.add(
            SentEmail(
                recipient="real@example.test",
                subject="Real message",
                body="Sent for real",
                sent_at=datetime.now(),
                status="sent",
                is_demo=False,
            )
        )

    real_view = dashboard_data(demo_mode=False)
    demo_view = dashboard_data(demo_mode=True)

    assert real_view["total_sent"] == 1
    assert real_view["recent"][0]["subject"] == "Real message"
    assert all(not email["is_demo"] for email in real_view["recent"])
    assert demo_view["total_sent"] == 1
    assert all(email["is_demo"] for email in demo_view["recent"])
    assert demo_view["chart_is_demo"] is True


def test_dashboard_chart_has_seven_days_and_counts_real_sent_records_only():
    now = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
    with session_scope() as session:
        session.add_all(
            [
                SentEmail(
                    recipient="real@example.test",
                    subject="Today",
                    body="Real",
                    sent_at=now,
                    status="sent",
                    is_demo=False,
                ),
                SentEmail(
                    recipient="demo@example.test",
                    subject="Demo",
                    body="Fake",
                    sent_at=now - timedelta(days=1),
                    status="demo",
                    is_demo=True,
                ),
            ]
        )

    data = dashboard_data(demo_mode=False)

    assert len(data["chart_dates"]) == 7
    assert len(data["chart_counts"]) == 7
    assert sum(data["chart_counts"]) == 1
    assert data["total_sent"] == 1


def test_in_memory_database_is_shared_with_dashboard_request_threads():
    init_db("sqlite://")
    ensure_demo_data(demo_mode=False)

    with ThreadPoolExecutor(max_workers=1) as executor:
        data = executor.submit(dashboard_data, False).result()

    assert data["total_sent"] == 0
    assert len(data["recent"]) == 5
