from datetime import datetime

from database.db import get_session, session_scope
from database.migrations import remove_legacy_demo_records
from database.models import AlertEvent, AlertRule, AutomationRun, Email, EmailAccount, EmailLog, Setting


def test_cleanup_removes_only_explicitly_marked_legacy_demo_records():
    with session_scope() as session:
        rule = AlertRule(name="Preserve rule", alert_recipient="alerts@gmail.com")
        fake = Email(
            message_id="<legacy-fake@example.com>",
            subject="Legacy generated row",
            direction="received",
            is_demo=True,
        )
        real = Email(
            message_id="<real-user@example.com>",
            subject="Real user mail",
            direction="received",
            is_demo=False,
        )
        session.add_all([rule, fake, real, EmailAccount(email_address="legacy@example.invalid", provider="demo")])
        session.flush()
        session.add_all(
            [
                EmailLog(email_id=fake.id, recipient="fake@example.com", subject="Fake", status="sent", mode="demo"),
                EmailLog(email_id=real.id, recipient="real@example.com", subject="Real", status="sent", mode="smtp"),
                AlertEvent(rule_id=rule.id, email_id=fake.id, status="simulated"),
                AutomationRun(status="success", detail="Exécution de démonstration."),
                AutomationRun(status="success", detail="Exécution réelle Gmail."),
                Setting(key="demo_mode", value="true"),
            ]
        )

    removed = remove_legacy_demo_records()

    assert removed == 1
    session = get_session()
    try:
        assert session.query(Email).filter_by(message_id="<legacy-fake@example.com>").count() == 0
        assert session.query(Email).filter_by(message_id="<real-user@example.com>").count() == 1
        assert session.query(EmailLog).filter_by(subject="Fake").count() == 0
        assert session.query(EmailLog).filter_by(subject="Real").count() == 1
        assert session.query(AlertEvent).count() == 0
        assert session.query(AutomationRun).filter(AutomationRun.detail == "Exécution réelle Gmail.").count() == 1
        assert session.get(Setting, "demo_mode") is None
        assert session.query(AlertRule).filter_by(name="Preserve rule").count() == 1
    finally:
        session.close()
