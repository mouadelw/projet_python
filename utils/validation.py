"""Validation des adresses, en-têtes, pièces jointes et noms de fichiers."""

from __future__ import annotations

import re
from email.utils import parseaddr
from pathlib import Path

from config import config

# Regex volontairement stricte mais compatible avec les adresses courantes.
EMAIL_RE = re.compile(
    r"^(?=.{3,320}$)(?=.{1,64}@)"
    r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}$"
)
_SPLIT_RE = re.compile(r"[,;\n\r]+")
_HEADER_FORBIDDEN_RE = re.compile(r"[\r\n\x00]")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


def normalize_email(value: str) -> str:
    return (value or "").strip().strip("<>").lower()


def is_valid_email(value: str) -> bool:
    value = normalize_email(value)
    return bool(value) and bool(EMAIL_RE.match(value))


def parse_recipients(raw: str | list[str] | None) -> list[str]:
    """Transforme une saisie libre en liste d'adresses uniques et valides."""
    if raw is None:
        return []
    if isinstance(raw, (list, tuple, set)):
        candidates: list[str] = []
        for item in raw:
            candidates.extend(_SPLIT_RE.split(str(item)))
    else:
        candidates = _SPLIT_RE.split(str(raw))

    result: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        candidate = candidate.strip()
        if not candidate:
            continue
        _, address = parseaddr(candidate)
        address = normalize_email(address or candidate)
        if address and address not in seen and is_valid_email(address):
            seen.add(address)
            result.append(address)
    return result


def invalid_recipients(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, (list, tuple, set)):
        parts = [str(i) for item in raw for i in _SPLIT_RE.split(str(item))]
    else:
        parts = _SPLIT_RE.split(str(raw))
    invalid: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        _, address = parseaddr(part)
        if not is_valid_email(address or part):
            invalid.append(part)
    return invalid


def has_header_injection(value: str) -> bool:
    return bool(_HEADER_FORBIDDEN_RE.search(value or ""))


def safe_filename(filename: str) -> str:
    name = Path(filename or "fichier").name
    name = _SAFE_FILENAME_RE.sub("_", name).strip(" ._") or "fichier"
    return name[:120]


def sanitize_subject(subject: str, max_length: int = 240) -> str:
    subject = (subject or "").replace("\r", " ").replace("\n", " ").strip()
    return subject[:max_length]


def file_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def validate_attachment(filename: str, size: int, total_size: int = 0) -> tuple[bool, str]:
    ext = file_extension(filename)
    if ext not in config.ALLOWED_ATTACHMENT_EXTENSIONS:
        allowed = ", ".join(sorted(config.ALLOWED_ATTACHMENT_EXTENSIONS))
        return False, f"Extension {ext or '(aucune)'} non autorisée. Formats acceptés : {allowed}."
    if size <= 0:
        return False, "Le fichier est vide."
    if size > config.MAX_ATTACHMENT_BYTES:
        limit = config.MAX_ATTACHMENT_BYTES // (1024 * 1024)
        return False, f"Le fichier dépasse la limite de {limit} Mo."
    if total_size + size > config.MAX_TOTAL_ATTACHMENT_BYTES:
        limit = config.MAX_TOTAL_ATTACHMENT_BYTES // (1024 * 1024)
        return False, f"La taille totale des pièces jointes dépasse {limit} Mo."
    return True, ""


def human_size(num_bytes: int | float) -> str:
    size = float(num_bytes or 0)
    for unit in ("o", "Ko", "Mo", "Go"):
        if size < 1024 or unit == "Go":
            return f"{size:.0f} {unit}" if unit == "o" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} Go"


def clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, value))
