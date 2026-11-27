"""Modèles SQLAlchemy de MailFlow.

Toutes les dates sont stockées en heure locale naïve (suffisant pour un
tableau de bord mono-utilisateur). Les mots de passe ne figurent JAMAIS dans
ces tables : ils sont chiffrés dans la table Setting (voir crypto.py).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now() -> datetime:
    return datetime.now()


class Base(DeclarativeBase):
    pass


class EmailAccount(Base):
    __tablename__ = "email_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email_address: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), default="")
    provider: Mapped[str] = mapped_column(String(80), default="custom")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email_address": self.email_address,
            "display_name": self.display_name,
            "provider": self.provider,
            "is_default": self.is_default,
        }


class EmailCategory(Base):
    __tablename__ = "email_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    color: Mapped[str] = mapped_column(String(20), default="#64748b")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "color": self.color,
            "is_default": self.is_default,
        }


class Email(Base):
    __tablename__ = "emails"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[str | None] = mapped_column(String(512), unique=True, nullable=True)
    sender: Mapped[str] = mapped_column(String(320), default="")
    sender_name: Mapped[str] = mapped_column(String(160), default="")
    recipients: Mapped[list] = mapped_column(JSON, default=list)
    cc: Mapped[list] = mapped_column(JSON, default=list)
    bcc: Mapped[list] = mapped_column(JSON, default=list)
    subject: Mapped[str] = mapped_column(Text, default="")
    body_text: Mapped[str] = mapped_column(Text, default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    snippet: Mapped[str] = mapped_column(String(320), default="")

    received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    direction: Mapped[str] = mapped_column(String(12), default="received")  # sent / received
    status: Mapped[str] = mapped_column(String(20), default="received")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    is_important: Mapped[bool] = mapped_column(Boolean, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    category: Mapped[str] = mapped_column(String(80), default="Autre")
    has_attachment: Mapped[bool] = mapped_column(Boolean, default=False)
    attachments: Mapped[list] = mapped_column(JSON, default=list)
    folder: Mapped[str] = mapped_column(String(80), default="INBOX")
    imap_uid: Mapped[str | None] = mapped_column(String(80), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_filtered: Mapped[bool] = mapped_column(Boolean, default=False)
    matched_rules: Mapped[list] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    logs: Mapped[list["EmailLog"]] = relationship(
        back_populates="email", cascade="all, delete-orphan", passive_deletes=True
    )
    alert_events: Mapped[list["AlertEvent"]] = relationship(back_populates="email")

    __table_args__ = (
        Index("ix_emails_direction_sent_at", "direction", "sent_at"),
        Index("ix_emails_direction_received_at", "direction", "received_at"),
        Index("ix_emails_status", "status"),
        Index("ix_emails_category", "category"),
        Index("ix_emails_is_read", "is_read"),
        Index("ix_emails_is_archived", "is_archived"),
        Index("ix_emails_processed_at", "processed_at"),
        Index("ix_emails_imap_uid", "imap_uid"),
    )

    @property
    def timestamp(self) -> datetime | None:
        return self.sent_at if self.direction == "sent" else self.received_at

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "message_id": self.message_id,
            "sender": self.sender,
            "sender_name": self.sender_name,
            "recipients": self.recipients or [],
            "cc": self.cc or [],
            "bcc": self.bcc or [],
            "subject": self.subject,
            "body_text": self.body_text,
            "body_html": self.body_html,
            "snippet": self.snippet,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "direction": self.direction,
            "status": self.status,
            "is_read": self.is_read,
            "is_important": self.is_important,
            "is_archived": self.is_archived,
            "category": self.category,
            "has_attachment": self.has_attachment,
            "attachments": self.attachments or [],
        }


class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email_id: Mapped[int | None] = mapped_column(
        ForeignKey("emails.id", ondelete="SET NULL"), nullable=True
    )
    recipient: Mapped[str] = mapped_column(String(320), default="")
    subject: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    error_message: Mapped[str] = mapped_column(Text, default="")
    mode: Mapped[str] = mapped_column(String(20), default="smtp")  # smtp / demo
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    email: Mapped["Email | None"] = relationship(back_populates="logs")

    __table_args__ = (
        Index("ix_email_logs_sent_at", "sent_at"),
        Index("ix_email_logs_status", "status"),
    )


class FilterRule(Base):
    __tablename__ = "filter_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    conditions: Mapped[list] = mapped_column(JSON, default=list)
    actions: Mapped[dict] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    match_count: Mapped[int] = mapped_column(Integer, default=0)
    last_matched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "conditions": self.conditions or [],
            "actions": self.actions or {},
            "is_active": self.is_active,
            "priority": self.priority,
            "match_count": self.match_count,
            "last_matched_at": self.last_matched_at.isoformat() if self.last_matched_at else None,
        }


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    conditions: Mapped[list] = mapped_column(JSON, default=list)
    alert_recipient: Mapped[str] = mapped_column(String(320), default="")
    alert_subject: Mapped[str] = mapped_column(String(255), default="")
    alert_message: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    trigger_count: Mapped[int] = mapped_column(Integer, default=0)
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    events: Mapped[list["AlertEvent"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "conditions": self.conditions or [],
            "alert_recipient": self.alert_recipient,
            "alert_subject": self.alert_subject,
            "alert_message": self.alert_message,
            "is_active": self.is_active,
            "is_system": self.is_system,
            "trigger_count": self.trigger_count,
            "last_triggered_at": self.last_triggered_at.isoformat() if self.last_triggered_at else None,
        }


class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("alert_rules.id", ondelete="CASCADE"))
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id", ondelete="CASCADE"))
    triggered_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    status: Mapped[str] = mapped_column(String(20), default="sent")  # sent / failed / simulated
    detail: Mapped[str] = mapped_column(Text, default="")

    rule: Mapped["AlertRule"] = relationship(back_populates="events")
    email: Mapped["Email"] = relationship(back_populates="alert_events")

    __table_args__ = (
        UniqueConstraint("rule_id", "email_id", name="uq_alert_rule_email"),
        Index("ix_alert_events_triggered_at", "triggered_at"),
    )


class AutomationRun(Base):
    __tablename__ = "automation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="running")
    trigger: Mapped[str] = mapped_column(String(20), default="manual")
    synced: Mapped[int] = mapped_column(Integer, default=0)
    filtered: Mapped[int] = mapped_column(Integer, default=0)
    archived: Mapped[int] = mapped_column(Integer, default=0)
    alerts: Mapped[int] = mapped_column(Integer, default=0)
    detail: Mapped[str] = mapped_column(Text, default="")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "status": self.status,
            "trigger": self.trigger,
            "synced": self.synced,
            "filtered": self.filtered,
            "archived": self.archived,
            "alerts": self.alerts,
            "detail": self.detail,
        }


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
