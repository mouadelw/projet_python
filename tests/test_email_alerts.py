from datetime import datetime

from database.db import get_session, session_scope
from database.models import AlertEvent, AlertRule, Email
from services import email_alerts, email_sender, settings_service


class AcceptedSMTP:
    def login(self, *_args):
        return None

    def send_message(self, *_args, **_kwargs):
        return {}

    def quit(self):
        return None


def test_alert_is_deduplicated_for_same_rule_and_email(monkeypatch):
    settings_service.set_settings(
        {"smtp_username": "sender@gmail.com", "smtp_password": "test-app-password"}
    )
    monkeypatch.setattr(email_sender, "_smtp_connection", lambda _config: AcceptedSMTP())
    with session_scope() as session:
        rule = AlertRule(
            name="Urgent",
            conditions=[{"field": "subject", "operator": "contains", "value": "urgent"}],
            alert_recipient="alerts@example.com",
            alert_subject="Alert: {{subject}}",
            alert_message="{{sender}} — {{subject}}",
            is_active=True,
        )
        email = Email(
            message_id="<alert-dedupe@example.com>",
            sender="sender@example.com",
            subject="Urgent review",
            body_text="Please review.",
            direction="received",
            status="received",
            received_at=datetime.now(),
            is_read=False,
        )
        session.add_all([rule, email])
        session.flush()
        rule_id, email_id = rule.id, email.id

    for expected in (1, 0):
        session = get_session()
        try:
            session_email = session.get(Email, email_id)
            assert email_alerts.evaluate_email_alerts(session_email, session=session) == expected
            session.commit()
        finally:
            session.close()

    session = get_session()
    try:
        assert session.query(AlertEvent).filter_by(rule_id=rule_id, email_id=email_id).count() == 1
        assert session.query(Email).filter_by(subject="Alert: Urgent review").count() == 1
    finally:
        session.close()
