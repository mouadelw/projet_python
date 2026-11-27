"""Préparation des statistiques avec Pandas.

Aucun graphique ne calcule ses données : les layouts/callbacks consomment
uniquement les DataFrames et dictionnaires produits ici.
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta

import pandas as pd
from sqlalchemy import String, case, cast, func, or_

from database.db import get_session
from database.models import AlertEvent, AutomationRun, Email, EmailLog
from utils.dates import DAYS_FR, MONTHS_FR, parse_date_input

DEFAULT_CATEGORIES = ["Factures", "Personnel", "Travail", "Projets", "Notifications", "Important", "Autre"]
STATUS_ORDER = ["sent", "failed", "pending", "draft"]

_CACHE_TTL = 6.0
_cache: dict[str, tuple[float, pd.DataFrame]] = {}

_EMAIL_COLUMNS = [
    "id", "message_id", "sender", "sender_name", "recipients", "cc", "subject",
    "body_text", "snippet", "received_at", "sent_at", "direction", "status",
    "is_read", "is_important", "is_archived", "archived_at", "category",
    "has_attachment", "processed_at", "is_filtered", "created_at",
]


def invalidate_cache() -> None:
    _cache.clear()


def _cache_key(filters: dict) -> str:
    parts = []
    for key in sorted(filters or {}):
        value = filters[key]
        if value is None or value == "":
            continue
        parts.append(f"{key}={value}")
    return "|".join(parts) or "all"


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if v]
    if isinstance(value, tuple):
        return [str(v) for v in value if v]
    if isinstance(value, str) and value.strip():
        return [v.strip() for v in value.replace(";", ",").split(",") if v.strip()]
    return []


def load_emails(filters: dict | None = None) -> pd.DataFrame:
    filters = filters or {}
    key = _cache_key(filters)
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < _CACHE_TTL:
        return cached[1].copy()

    session = get_session()
    try:
        query = session.query(*[getattr(Email, column) for column in _EMAIL_COLUMNS])
        direction = (filters.get("direction") or "").strip()
        if direction in {"sent", "received"}:
            query = query.filter(Email.direction == direction)
        status = (filters.get("status") or "").strip()
        if status:
            query = query.filter(Email.status == status)
        category = (filters.get("category") or "").strip()
        if category:
            query = query.filter(Email.category == category)
        participant = (filters.get("participant") or "").strip()
        if participant:
            pattern = f"%{participant}%"
            query = query.filter(
                or_(
                    Email.sender.ilike(pattern),
                    Email.sender_name.ilike(pattern),
                    cast(Email.recipients, String).ilike(pattern),
                )
            )
        if not filters.get("include_archived", True):
            query = query.filter(Email.is_archived.is_(False))

        date_from = parse_date_input(filters.get("date_from"))
        date_to = parse_date_input(filters.get("date_to"))
        if date_from:
            query = query.filter(
                case(
                    (Email.direction == "sent", Email.sent_at),
                    else_=Email.received_at,
                ) >= datetime.combine(date_from, datetime.min.time())
            )
        if date_to:
            query = query.filter(
                case(
                    (Email.direction == "sent", Email.sent_at),
                    else_=Email.received_at,
                ) <= datetime.combine(date_to, datetime.max.time())
            )

        rows = query.order_by(Email.id.desc()).limit(30000).all()
        df = pd.DataFrame([dict(row._mapping) for row in rows], columns=_EMAIL_COLUMNS)
    finally:
        session.close()

    if df.empty:
        df = pd.DataFrame(columns=_EMAIL_COLUMNS + ["ts", "hour", "date", "weekday"])
    else:
        sent_ts = pd.to_datetime(df["sent_at"], errors="coerce")
        received_ts = pd.to_datetime(df["received_at"], errors="coerce")
        df["ts"] = sent_ts.where(df["direction"] == "sent", received_ts)
        df["hour"] = df["ts"].dt.hour
        df["date"] = df["ts"].dt.date
        df["weekday"] = df["ts"].dt.day_of_week
        df["category"] = df["category"].fillna("Autre").replace("", "Autre")
        df["status"] = df["status"].fillna("pending")
        df["direction"] = df["direction"].fillna("received")
        df["recipients"] = df["recipients"].apply(_as_list)
        df["is_read"] = df["is_read"].fillna(False).astype(bool)
        df["is_archived"] = df["is_archived"].fillna(False).astype(bool)
        df["is_filtered"] = df["is_filtered"].fillna(False).astype(bool)

    _cache[key] = (time.time(), df.copy())
    return df


def _failed_attempts(filters: dict) -> int:
    if (filters.get("direction") or "") == "received":
        return 0
    if (filters.get("status") or "") not in {"", "failed"}:
        return 0
    session = get_session()
    try:
        query = session.query(func.count(EmailLog.id)).filter(EmailLog.status == "failed")
        date_from = parse_date_input(filters.get("date_from"))
        date_to = parse_date_input(filters.get("date_to"))
        if date_from:
            query = query.filter(EmailLog.sent_at >= datetime.combine(date_from, datetime.min.time()))
        if date_to:
            query = query.filter(EmailLog.sent_at <= datetime.combine(date_to, datetime.max.time()))
        category = (filters.get("category") or "").strip()
        participant = (filters.get("participant") or "").strip()
        if category or participant:
            query = query.join(Email, EmailLog.email_id == Email.id)
            if category:
                query = query.filter(Email.category == category)
            if participant:
                query = query.filter(
                    or_(EmailLog.recipient.ilike(f"%{participant}%"), Email.sender.ilike(f"%{participant}%"))
                )
        return int(query.scalar() or 0)
    finally:
        session.close()


def kpis(filters: dict | None = None) -> dict:
    filters = filters or {}
    df = load_emails(filters)
    if df.empty:
        return {
            "total_sent": 0,
            "total_received": 0,
            "unread": 0,
            "archived": 0,
            "failed": _failed_attempts(filters),
            "sent_today": 0,
            "processed": 0,
        }
    sent_mask = (df["direction"] == "sent") & (df["status"] == "sent")
    received_mask = df["direction"] == "received"
    today = date.today()
    sent_today = sent_mask & (df["ts"].dt.date == today)
    return {
        "total_sent": int(sent_mask.sum()),
        "total_received": int(received_mask.sum()),
        "unread": int((received_mask & ~df["is_read"] & ~df["is_archived"]).sum()),
        "archived": int(df["is_archived"].sum()),
        "failed": _failed_attempts(filters),
        "sent_today": int(sent_today.sum()),
        "processed": int(df["processed_at"].notna().sum()),
    }


def _series_over_time(df: pd.DataFrame, mask: pd.Series, granularity: str) -> tuple[list, list]:
    subset = df[mask & df["ts"].notna()].copy()
    if subset.empty:
        return [], []
    subset = subset.sort_values("ts").set_index("ts")
    rule = {"day": "D", "week": "W-MON", "month": "MS"}.get(granularity, "D")
    series = subset.resample(rule).size()
    if granularity == "week":
        series.index = series.index - pd.to_timedelta(series.index.dayofweek, unit="D")
    return list(series.index), [int(v) for v in series.values]


def sent_over_time(filters: dict | None = None, granularity: str = "day") -> dict:
    df = load_emails(filters)
    mask = (df["direction"] == "sent") & (df["status"] == "sent")
    x, y = _series_over_time(df, mask, granularity)
    return {"x": x, "y": y, "total": int(sum(y))}


def received_over_time(filters: dict | None = None, granularity: str = "day") -> dict:
    df = load_emails(filters)
    mask = df["direction"] == "received"
    x, y = _series_over_time(df, mask, granularity)
    return {"x": x, "y": y, "total": int(sum(y))}


def status_distribution(filters: dict | None = None) -> dict:
    df = load_emails(filters)
    if df.empty:
        return {}
    subset = df[df["direction"] == "sent"]
    counts = subset["status"].value_counts().to_dict()
    return {status: int(counts.get(status, 0)) for status in STATUS_ORDER}


def category_distribution(filters: dict | None = None) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return []
    counts = df["category"].value_counts().to_dict()
    categories = list(DEFAULT_CATEGORIES)
    for name in counts:
        if name not in categories:
            categories.append(name)
    result = [{"category": name, "count": int(counts.get(name, 0))} for name in categories]
    result = [row for row in result if row["count"] > 0]
    return sorted(result, key=lambda row: row["count"], reverse=True)


def category_by_direction(filters: dict | None = None) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return []
    pivot = (
        df.groupby(["category", "direction"]).size().unstack(fill_value=0)
    )
    result = []
    for category, row in pivot.iterrows():
        result.append(
            {
                "category": category,
                "sent": int(row.get("sent", 0)),
                "received": int(row.get("received", 0)),
            }
        )
    return sorted(result, key=lambda item: item["sent"] + item["received"], reverse=True)


def activity_by_hour(filters: dict | None = None) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return [{"hour": hour, "count": 0} for hour in range(24)]
    counts = df["hour"].dropna().astype(int).value_counts().to_dict()
    return [{"hour": hour, "count": int(counts.get(hour, 0))} for hour in range(24)]


def top_recipients(filters: dict | None = None, limit: int = 8) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return []
    subset = df[df["direction"] == "sent"].explode("recipients")
    subset = subset[subset["recipients"].notna() & (subset["recipients"] != "")]
    if subset.empty:
        return []
    counts = subset["recipients"].value_counts().head(limit)
    return [{"email": str(email), "count": int(count)} for email, count in counts.items()]


def top_senders(filters: dict | None = None, limit: int = 8) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return []
    subset = df[df["direction"] == "received"]
    counts = subset["sender"].value_counts().head(limit)
    return [{"email": str(email), "count": int(count)} for email, count in counts.items()]


def weekday_distribution(filters: dict | None = None) -> list[dict]:
    df = load_emails(filters)
    counts = df["weekday"].dropna().astype(int).value_counts().to_dict() if not df.empty else {}
    return [{"day": DAYS_FR[day], "count": int(counts.get(day, 0))} for day in range(7)]


def automation_stats(filters: dict | None = None) -> dict:
    df = load_emails(filters)
    session = get_session()
    try:
        alert_query = session.query(func.count(AlertEvent.id))
        ids = [int(i) for i in df["id"].tolist()] if not df.empty else []
        alert_query = alert_query.filter(AlertEvent.email_id.in_(ids))
        alerts = int(alert_query.scalar() or 0)
        last_run = (
            session.query(AutomationRun)
            .order_by(AutomationRun.started_at.desc())
            .first()
        )
        return {
            "processed": int(df["processed_at"].notna().sum()) if not df.empty else 0,
            "filtered": int(df["is_filtered"].sum()) if not df.empty else 0,
            "archived": int(df["is_archived"].sum()) if not df.empty else 0,
            "alerts": alerts,
            "last_run": last_run.to_dict() if last_run else None,
        }
    finally:
        session.close()


def summary_by_category(filters: dict | None = None) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return []
    result = []
    for category, group in df.groupby("category"):
        sent = int(((group["direction"] == "sent") & (group["status"] == "sent")).sum())
        received = int((group["direction"] == "received").sum())
        archived = int(group["is_archived"].sum())
        unread = int(((group["direction"] == "received") & ~group["is_read"]).sum())
        result.append(
            {
                "category": category,
                "sent": sent,
                "received": received,
                "archived": archived,
                "unread": unread,
                "total": sent + received,
            }
        )
    return sorted(result, key=lambda item: item["total"], reverse=True)


def volume_summary(filters: dict | None = None) -> dict:
    df = load_emails(filters)
    if df.empty or df["ts"].dropna().empty:
        return {"per_day": 0.0, "peak_hour": "—", "busiest_day": "—", "avg_subject": 0}
    valid = df[df["ts"].notna()]
    days = valid["ts"].dt.date.nunique()
    per_day = round(len(valid) / max(days, 1), 1)
    peak_hour = int(valid["hour"].value_counts().idxmax())
    busiest = int(valid["weekday"].value_counts().idxmax())
    return {
        "per_day": per_day,
        "peak_hour": f"{peak_hour:02d}h–{(peak_hour + 1) % 24:02d}h",
        "busiest_day": DAYS_FR[busiest],
        "avg_subject": round(float(valid["subject"].fillna("").str.len().mean() or 0), 1),
    }


def export_dataframe(filters: dict | None = None) -> pd.DataFrame:
    df = load_emails(filters)
    if df.empty:
        return pd.DataFrame(
            columns=["Date", "Direction", "Expéditeur", "Destinataires", "Sujet", "Catégorie", "Statut", "Lu", "Archivé"]
        )
    export = pd.DataFrame(
        {
            "Date": df["ts"].dt.strftime("%d/%m/%Y %H:%M"),
            "Direction": df["direction"].map({"sent": "Envoyé", "received": "Reçu"}),
            "Expéditeur": df["sender"],
            "Destinataires": df["recipients"].apply(lambda values: ", ".join(values)),
            "Sujet": df["subject"],
            "Catégorie": df["category"],
            "Statut": df["status"],
            "Lu": df["is_read"].map({True: "Oui", False: "Non"}),
            "Archivé": df["is_archived"].map({True: "Oui", False: "Non"}),
        }
    )
    return export.sort_values("Date", ascending=False)


def latest_activity(filters: dict | None = None, limit: int = 8) -> list[dict]:
    df = load_emails(filters)
    if df.empty:
        return []
    subset = df[df["ts"].notna()].sort_values("ts", ascending=False).head(limit)
    return [
        {
            "id": int(row["id"]),
            "sender": row["sender"],
            "sender_name": row["sender_name"],
            "subject": row["subject"],
            "direction": row["direction"],
            "status": row["status"],
            "category": row["category"],
            "ts": row["ts"],
        }
        for _, row in subset.iterrows()
    ]
