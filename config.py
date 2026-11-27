"""Configuration centrale de MailFlow.

Les valeurs sensibles (mots de passe SMTP/IMAP) ne sont jamais stockées ici :
elles proviennent de variables d'environnement ou de la base chiffrée
(voir services/settings_service.py).
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
UPLOAD_DIR = BASE_DIR / "uploads"
ASSETS_DIR = BASE_DIR / "assets"

INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "oui"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _load_or_create_secret(filename: str) -> str:
    """Charge un secret local, ou en génère un avec des permissions restrictives."""
    path = INSTANCE_DIR / filename
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_hex(32)
    path.write_text(value, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return value


class Config:
    """Configuration Flask / application."""

    APP_NAME = "MailFlow"
    APP_TAGLINE = "Email Automation & Analytics"

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or _load_or_create_secret(".flask_secret")
    JSON_AS_ASCII = False

    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = _env_int("PORT", 8050)
    DEBUG = _env_bool("MAILFLOW_DEBUG", False)

    DATABASE_URL = os.getenv(
        "DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'mailflow.db').as_posix()}"
    )

    UPLOAD_DIR = UPLOAD_DIR
    INSTANCE_DIR = INSTANCE_DIR
    MAX_CONTENT_LENGTH = _env_int("MAX_CONTENT_LENGTH_MB", 24) * 1024 * 1024

    MAX_ATTACHMENT_BYTES = _env_int("MAX_ATTACHMENT_MB", 8) * 1024 * 1024
    MAX_TOTAL_ATTACHMENT_BYTES = _env_int("MAX_TOTAL_ATTACHMENT_MB", 15) * 1024 * 1024
    MAX_RECIPIENTS_PER_SEND = _env_int("MAX_RECIPIENTS_PER_SEND", 50)
    SEND_RATE_LIMIT_PER_MINUTE = _env_int("SEND_RATE_LIMIT_PER_MINUTE", 20)
    MAX_CSV_BYTES = 2 * 1024 * 1024

    ALLOWED_ATTACHMENT_EXTENSIONS = {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".txt", ".csv", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip",
    }

    DEFAULT_SYNC_INTERVAL = _env_int("SYNC_INTERVAL_MINUTES", 15)

    # Valeurs par défaut utilisées par l'interface.
    DEFAULT_SIGNATURE = "Cordialement,\nL'équipe MailFlow"

    SMTP_DEFAULTS = {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_username": os.getenv("SMTP_USERNAME", ""),
        "smtp_password": os.getenv("SMTP_PASSWORD", ""),
        "smtp_use_tls": _env_bool("SMTP_USE_TLS", True),
        "smtp_use_ssl": _env_bool("SMTP_USE_SSL", False),
    }
    IMAP_DEFAULTS = {
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "imap_username": os.getenv("IMAP_USERNAME", ""),
        "imap_password": os.getenv("IMAP_PASSWORD", ""),
        "imap_use_ssl": _env_bool("IMAP_USE_SSL", True),
    }


config = Config()
