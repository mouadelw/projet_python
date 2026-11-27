"""Chiffrement local des identifiants SMTP / IMAP.

Les mots de passe sont chiffrés avec Fernet (AES-128-CBC + HMAC) avant d'être
écrits dans SQLite. La clé est stockée dans instance/.fernet.key avec des
permissions 600, ou fournie via MAILFLOW_FERNET_KEY.
"""

from __future__ import annotations

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from config import INSTANCE_DIR

_PREFIX = "enc:"
_KEY_PATH = Path(INSTANCE_DIR) / ".fernet.key"
_cached_fernet: Fernet | None = None


def _load_key() -> bytes:
    env_key = os.getenv("MAILFLOW_FERNET_KEY", "").strip()
    if env_key:
        return env_key.encode("utf-8")
    if _KEY_PATH.exists():
        key = _KEY_PATH.read_text(encoding="utf-8").strip()
        if key:
            return key.encode("utf-8")
    key = Fernet.generate_key()
    _KEY_PATH.write_bytes(key)
    try:
        _KEY_PATH.chmod(0o600)
    except OSError:
        pass
    return key


def _fernet() -> Fernet:
    global _cached_fernet
    if _cached_fernet is None:
        _cached_fernet = Fernet(_load_key())
    return _cached_fernet


def encrypt_secret(value: str) -> str:
    if not value:
        return ""
    token = _fernet().encrypt(value.encode("utf-8")).decode("ascii")
    return f"{_PREFIX}{token}"


def decrypt_secret(value: str) -> str:
    if not value:
        return ""
    if not value.startswith(_PREFIX):
        # Valeur héritée en clair : on la retourne pour permettre la migration.
        return value
    try:
        return _fernet().decrypt(value[len(_PREFIX):].encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def is_encrypted(value: str) -> bool:
    return bool(value and value.startswith(_PREFIX))
