from datetime import datetime, timedelta

from database.db import session_scope
from database.models import AlertEvent, AlertRule, Email
from services import statistics_service


def test_kpis_trends_and_top_recipients_use_persisted_records():
    now = datetime.now().replace(microsecond=0)
    with session_scope() as session:
        session.add_all(
            [
                Email(
                    message_id="<stats-sent@example.com>",
                    sender="me@example.com",
                    recipients=["client@example.com"],
                    subject="Proposal",
                    direction="sent",
                    status="sent",
                    sent_at=now,
                    is_read=True,
                    category="Travail",
                ),
                Email(
                    message_id="<stats-received@example.com>",
                    sender="client@example.com",
                    recipients=["me@example.com"],
                    subject="Reply",
                    direction="received",
                    status="received",
                    received_at=now - timedelta(days=1),
                    is_read=False,
                    category="Travail",
                ),
            ]
        )
    statistics_service.invalidate_cache()

    totals = statistics_service.kpis()
    assert totals["total_sent"] == 1
    assert totals["total_received"] == 1
    assert totals["unread"] == 1
    assert statistics_service.top_recipients()[0] == {"email": "client@example.com", "count": 1}
    assert statistics_service.sent_over_time(granularity="day")["total"] == 1
    assert statistics_service.summary_by_category()[0]["total"] == 2


def test_empty_database_returns_empty_chart_data_and_zero_kpis():
    statistics_service.invalidate_cache()

    assert statistics_service.kpis()["total_sent"] == 0
    assert statistics_service.sent_over_time()["x"] == []
    assert statistics_service.category_distribution() == []
    assert statistics_service.top_senders() == []


def test_automation_alerts_respect_empty_filtered_email_set():
    with session_scope() as session:
        rule = AlertRule(name="Test", alert_recipient="alerts@example.com")
        email = Email(
            message_id="<old-alert@example.com>",
            sender="sender@example.com",
            subject="Old alert",
            direction="received",
            status="received",
            received_at=datetime(2020, 1, 1),
        )
        session.add_all([rule, email])
        session.flush()
        session.add(AlertEvent(rule_id=rule.id, email_id=email.id, status="simulated"))
    statistics_service.invalidate_cache()

    filtered = statistics_service.automation_stats({"date_from": "2026-01-01", "date_to": "2026-01-31"})

    assert filtered["alerts"] == 0
