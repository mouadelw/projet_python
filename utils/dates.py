"""Gestion cohérente des dates et affichage en français."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from dateutil import parser as date_parser

MONTHS_FR = [
    "janv.", "févr.", "mars", "avr.", "mai", "juin",
    "juil.", "août", "sept.", "oct.", "nov.", "déc.",
]
DAYS_FR = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]


def to_local_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone().replace(tzinfo=None)
    return value


def parse_email_date(value: str | None) -> datetime:
    if value:
        try:
            return to_local_naive(date_parser.parse(value)) or datetime.now()
        except (ValueError, TypeError, OverflowError):
            pass
    return datetime.now()


def parse_date_input(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value)[:10]).date()
    except (ValueError, TypeError):
        return None


def start_of_day(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        value = value.date()
    return datetime.combine(value, time.min)


def end_of_day(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        value = value.date()
    return datetime.combine(value, time.max)


def today_bounds() -> tuple[datetime, datetime]:
    return start_of_day(date.today()), end_of_day(date.today())


def preset_range(preset: str) -> tuple[date | None, date | None]:
    today = date.today()
    if preset in {"7d", "30d", "90d"}:
        days = int(preset[:-1])
        return today - timedelta(days=days - 1), today
    if preset == "today":
        return today, today
    if preset == "month":
        return today.replace(day=1), today
    return None, None


def format_date(value: datetime | None, with_time: bool = False) -> str:
    if not value:
        return "—"
    if with_time:
        return value.strftime("%d/%m/%Y à %H:%M")
    return value.strftime("%d/%m/%Y")


def format_short_date(value: datetime | None) -> str:
    if not value:
        return "—"
    now = datetime.now()
    if value.date() == now.date():
        return f"Aujourd'hui, {value.strftime('%H:%M')}"
    if value.date() == (now - timedelta(days=1)).date():
        return f"Hier, {value.strftime('%H:%M')}"
    if value.year == now.year:
        return f"{value.day} {MONTHS_FR[value.month - 1]}, {value.strftime('%H:%M')}"
    return value.strftime("%d/%m/%Y")


def format_tick(value, granularity: str = "day") -> str:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value
    if granularity == "hour":
        return f"{value.hour:02d}h"
    if granularity == "month":
        return f"{MONTHS_FR[value.month - 1]} {value.year}"
    if granularity == "week":
        return f"sem. {value.isocalendar().week}"
    return f"{value.day} {MONTHS_FR[value.month - 1]}"


def next_occurrence(interval_minutes: int) -> datetime:
    return datetime.now() + timedelta(minutes=max(1, interval_minutes))
