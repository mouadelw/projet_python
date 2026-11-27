from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
load_dotenv(BASE_DIR / ".env")


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value.")


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc


@dataclass
class Config:
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'mailflow.db').as_posix()}"
    )
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = _int_env("SMTP_PORT", 587)
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS: bool = _bool_env("SMTP_USE_TLS", True)
    SMTP_USE_SSL: bool = _bool_env("SMTP_USE_SSL", False)
    DEMO_MODE: bool = _bool_env("DEMO_MODE", False)
    MAX_ATTACHMENT_BYTES: int = _int_env("MAX_ATTACHMENT_MB", 8) * 1024 * 1024
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = _int_env("PORT", 8050)

    def __post_init__(self):
        if not 1 <= self.SMTP_PORT <= 65535:
            raise ValueError("SMTP_PORT must be between 1 and 65535.")
        if not 1 <= self.PORT <= 65535:
            raise ValueError("PORT must be between 1 and 65535.")
        if self.MAX_ATTACHMENT_BYTES <= 0:
            raise ValueError("MAX_ATTACHMENT_MB must be a positive integer.")
        if self.SMTP_USE_TLS == self.SMTP_USE_SSL:
            raise ValueError("Enable exactly one of SMTP_USE_TLS and SMTP_USE_SSL.")


config = Config()
