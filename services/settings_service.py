"""Configuration applicative persistée (SMTP, IMAP, automatisation, UI).

Priorité de résolution : base de données > variables d'environnement > défauts.
Les mots de passe sont chiffrés avant stockage et ne sont jamais renvoyés au
navigateur.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from config import config
from database.db import get_engine, session_scope
from database.models import Setting
from utils.crypto import decrypt_secret, encrypt_secret

SECRET_KEYS = {"smtp_password", "imap_password"}
GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 587
GMAIL_IMAP_HOST = "imap.gmail.com"
GMAIL_IMAP_PORT = 993

ENV_MAP = {
    "smtp_host": "SMTP_HOST",
    "smtp_port": "SMTP_PORT",
    "smtp_username": "SMTP_USERNAME",
    "smtp_password": "SMTP_PASSWORD",
    "smtp_use_tls": "SMTP_USE_TLS",
    "smtp_use_ssl": "SMTP_USE_SSL",
    "imap_host": "IMAP_HOST",
    "imap_port": "IMAP_PORT",
    "imap_username": "IMAP_USERNAME",
    "imap_password": "IMAP_PASSWORD",
    "imap_use_ssl": "IMAP_USE_SSL",
    "sync_interval_minutes": "SYNC_INTERVAL_MINUTES",
}

DEFAULTS: dict[str, str] = {
    "smtp_host": "",
    "smtp_port": str(GMAIL_SMTP_PORT),
    "smtp_username": "",
    "smtp_password": "",
    "smtp_use_tls": "true",
    "smtp_use_ssl": "false",
    "imap_host": "",
    "imap_port": str(GMAIL_IMAP_PORT),
    "imap_username": "",
    "imap_password": "",
    "imap_use_ssl": "true",
    "sync_interval_minutes": str(config.DEFAULT_SYNC_INTERVAL),
    "signature": config.DEFAULT_SIGNATURE,
}


@dataclass
class SMTPConfig:
    host: str
    port: int
    username: str
    password: str
    use_tls: bool
    use_ssl: bool
    from_address: str

    @property
    def configured(self) -> bool:
        return bool(
            self.host == GMAIL_SMTP_HOST
            and self.port == GMAIL_SMTP_PORT
            and self.use_tls
            and not self.use_ssl
            and self.username
            and self.password
        )


@dataclass
class IMAPConfig:
    host: str
    port: int
    username: str
    password: str
    use_ssl: bool

    @property
    def configured(self) -> bool:
        return bool(
            self.host == GMAIL_IMAP_HOST
            and self.port == GMAIL_IMAP_PORT
            and self.use_ssl
            and self.username
            and self.password
        )


def _to_bool(value: str | bool | None, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on", "oui"}


def _read_row(key: str) -> Setting | None:
    """Lecture dans une session courte pour éviter tout cache inter-threads."""
    session = Session(bind=get_engine())
    try:
        return session.get(Setting, key)
    finally:
        session.close()


def get_setting(key: str) -> str:
    """Valeur brute (déchiffrée si secret), avec fallback env puis défaut."""
    row = _read_row(key)
    value = ""
    if row is not None and row.value:
        value = decrypt_secret(row.value) if row.is_secret else row.value
    if not value:
        env_name = ENV_MAP.get(key)
        if env_name:
            value = os.getenv(env_name, "")
    if not value:
        value = DEFAULTS.get(key, "")
    return value


def get_bool(key: str, default: bool = False) -> bool:
    return _to_bool(get_setting(key), default)


def get_int(key: str, default: int = 0) -> int:
    try:
        return int(get_setting(key))
    except (TypeError, ValueError):
        return default


def get_public_settings() -> dict:
    """Valeurs utilisables par l'interface, sans aucun secret."""
    data = {}
    for key in DEFAULTS:
        if key in SECRET_KEYS:
            data[key] = ""
            data[f"{key}_set"] = bool(get_setting(key))
        else:
            data[key] = get_setting(key)
    return data


def set_settings(values: dict) -> None:
    with session_scope() as session:
        for key, value in values.items():
            if key not in DEFAULTS and key not in SECRET_KEYS:
                continue
            if key in SECRET_KEYS:
                if not value:  # champ vide = conserver le secret existant
                    continue
                stored = encrypt_secret(str(value))
                is_secret = True
            else:
                if isinstance(value, bool):
                    stored = "true" if value else "false"
                else:
                    stored = str(value)
                is_secret = False
            row = session.get(Setting, key)
            if row is None:
                row = Setting(key=key, value=stored, is_secret=is_secret)
                session.add(row)
            else:
                row.value = stored
                row.is_secret = is_secret
                row.updated_at = datetime.now()


def get_smtp_config() -> SMTPConfig:
    username = get_setting("smtp_username")
    return SMTPConfig(
        host=GMAIL_SMTP_HOST,
        port=GMAIL_SMTP_PORT,
        username=username,
        password="".join(get_setting("smtp_password").split()),
        use_tls=True,
        use_ssl=False,
        from_address=username,
    )


def get_imap_config() -> IMAPConfig:
    return IMAPConfig(
        host=GMAIL_IMAP_HOST,
        port=GMAIL_IMAP_PORT,
        username=get_setting("imap_username"),
        password="".join(get_setting("imap_password").split()),
        use_ssl=True,
    )


def get_sync_interval() -> int:
    value = get_int("sync_interval_minutes", config.DEFAULT_SYNC_INTERVAL)
    return max(1, min(1440, value))


def get_signature() -> str:
    return get_setting("signature")


def default_account() -> str:
    smtp = get_smtp_config()
    return smtp.username or get_setting("imap_username")


def credentials_status() -> dict:
    smtp = get_smtp_config()
    imap = get_imap_config()
    return {
        "smtp_configured": smtp.configured,
        "imap_configured": imap.configured,
        "same_account": bool(smtp.username and smtp.username == imap.username),
    }
