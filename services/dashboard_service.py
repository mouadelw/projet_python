from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func

from config import config
from database.db import session_scope
from database.models import SentEmail

_DEMO_EMAILS = [
    ("A project update", "alex.morgan@example.test", "Hi Alex, sharing the project update."),
    ("Lunch next week", "sam.rivera@example.test", "Would Tuesday work for lunch?"),
    ("Design review notes", "jamie.chen@example.test", "Thanks for the thoughtful feedback."),
    ("Travel details", "taylor.reed@example.test", "Your itinerary is ready to review."),
    ("Monthly summary", "casey.brooks@example.test", "Here is the monthly summary."),
    ("Welcome aboard", "morgan.lee@example.test", "Welcome to the team."),
]


def ensure_demo_data(demo_mode: bool | None = None) -> None:
    if demo_mode is None:
        demo_mode = config.DEMO_MODE
    with session_scope() as session:
        real_exists = (
            session.query(SentEmail.id)
            .filter(SentEmail.is_demo.is_(False), SentEmail.status == "sent")
            .first()
        )
        demo_exists = session.query(SentEmail.id).filter(SentEmail.is_demo.is_(True)).first()
        if demo_exists or (real_exists and not demo_mode):
            return
        now = datetime.now().replace(microsecond=0)
        for days_ago, (subject, recipient, body) in enumerate(_DEMO_EMAILS):
            session.add(
                SentEmail(
                    recipient=recipient,
                    subject=subject,
                    body=body,
                    sent_at=now - timedelta(days=days_ago),
                    status="demo",
                    is_demo=True,
                )
            )


def dashboard_data(demo_mode: bool | None = None) -> dict:
    if demo_mode is None:
        demo_mode = config.DEMO_MODE
    today = date.today()
    start_date = today - timedelta(days=6)
    start = datetime.combine(start_date, time.min)
    end = datetime.combine(today + timedelta(days=1), time.min)
    dates = [start_date + timedelta(days=offset) for offset in range(7)]

    with session_scope() as session:
        real_query = session.query(SentEmail).filter(
            SentEmail.is_demo.is_(False),
            SentEmail.status == "sent",
        )
        total_sent = real_query.count()
        sent_today = real_query.filter(
            SentEmail.sent_at >= datetime.combine(today, time.min),
            SentEmail.sent_at < end,
        ).count()
        demo_visible = bool(demo_mode or total_sent == 0)
        display_query = session.query(SentEmail).filter(
            SentEmail.is_demo.is_(demo_visible),
            SentEmail.status == ("demo" if demo_visible else "sent"),
        )
        recent = (
            display_query.order_by(SentEmail.sent_at.desc().nullslast(), SentEmail.id.desc())
            .limit(5)
            .all()
        )
        chart_query = session.query(
            func.date(SentEmail.sent_at),
            func.count(SentEmail.id),
        ).filter(
            SentEmail.is_demo.is_(demo_visible),
            SentEmail.status == ("demo" if demo_visible else "sent"),
            SentEmail.sent_at >= start,
            SentEmail.sent_at < end,
        ).group_by(func.date(SentEmail.sent_at))
        counts_by_date = {date.fromisoformat(day): count for day, count in chart_query.all() if day}
        recent_data = [
            {
                "id": email.id,
                "recipient": email.recipient,
                "subject": email.subject,
                "preview": (email.body or "").replace("\n", " ")[:140],
                "sent_at": email.sent_at,
                "is_demo": email.is_demo,
            }
            for email in recent
        ]

    return {
        "total_sent": total_sent,
        "sent_today": sent_today,
        "recent": recent_data,
        "chart_dates": [day.isoformat() for day in dates],
        "chart_counts": [int(counts_by_date.get(day, 0)) for day in dates],
        "demo_visible": demo_visible,
        "chart_is_demo": demo_visible,
    }
