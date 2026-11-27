"""Callbacks de la page de composition (envoi simple, personnalisé, brouillons)."""

from __future__ import annotations

import base64
import csv
import io
import re
from datetime import datetime

from dash import ALL, Input, Output, State, ctx, html, no_update

from config import BASE_DIR, config
from services import email_sender, inbox_service, statistics_service
from services.email_filter import classify_category
from utils.dates import format_short_date
from utils.sanitizer import email_html_document, sanitize_html, text_to_html
from utils.ui import icon, toast_payload
from utils.validation import (
    human_size,
    invalid_recipients,
    parse_recipients,
    safe_filename,
    validate_attachment,
)

_VARIABLE_RE = re.compile(r"\{\{\s*(first_name|last_name|email)\s*\}\}", re.IGNORECASE)
_CSV_HEADER_MAP = {
    "email": "email",
    "e-mail": "email",
    "mail": "email",
    "adresse": "email",
    "first_name": "first_name",
    "firstname": "first_name",
    "first name": "first_name",
    "prénom": "first_name",
    "prenom": "first_name",
    "last_name": "last_name",
    "lastname": "last_name",
    "last name": "last_name",
    "nom": "last_name",
    "name": "last_name",
}


def _status(kind: str, title: str, message: str, errors: list[str] | None = None) -> dict:
    return {"kind": kind, "title": title, "message": message, "errors": errors or []}


def _render_status(payload) -> html.Div:
    if not payload:
        return html.Div()
    kind = payload.get("kind", "info")
    tone = {"success": "success", "danger": "danger", "warning": "warning"}.get(kind, "info")
    icon_name = {"success": "check2-circle", "danger": "exclamation-octagon", "warning": "exclamation-triangle"}.get(
        kind, "info-circle"
    )
    errors = payload.get("errors") or []
    return html.Div(
        [
            html.Div(
                [
                    icon(icon_name),
                    html.Div(
                        [
                            html.Strong(payload.get("title", "Information")),
                            html.Div(payload.get("message", ""), style={"marginTop": "3px"}),
                        ]
                    ),
                ],
                className="mf-callout",
                style={"alignItems": "flex-start"},
            ),
            html.Ul([html.Li(error) for error in errors[:6]], className="mf-small mf-danger-text")
            if errors
            else None,
        ],
        className=f"mf-callout mf-callout-{tone}",
        style={"display": "block"},
    )


def _decode_upload(contents: str | None) -> tuple[str, bytes] | None:
    if not contents or "," not in contents:
        return None
    header, encoded = contents.split(",", 1)
    mime = header.split(";", 1)[0].replace("data:", "") or "application/octet-stream"
    try:
        data = base64.b64decode(encoded)
    except Exception:
        return None
    return mime, data


def _render_variables(text: str, recipient: dict) -> str:
    values = {
        "first_name": recipient.get("first_name") or "",
        "last_name": recipient.get("last_name") or "",
        "email": recipient.get("email") or "",
    }

    def replace(match):
        return values.get(match.group(1).lower(), "")

    return _VARIABLE_RE.sub(replace, text or "")


def _normalize_rows(rows: list[dict]) -> list[dict]:
    result: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        email = (row.get("email") or "").strip().lower()
        if not email or email in seen or invalid_recipients(email):
            continue
        seen.add(email)
        result.append(
            {
                "email": email,
                "first_name": (row.get("first_name") or "").strip()[:80],
                "last_name": (row.get("last_name") or "").strip()[:80],
            }
        )
    return result


def _parse_csv(contents: str | None) -> list[dict]:
    decoded = _decode_upload(contents)
    if decoded is None:
        return []
    _, raw = decoded
    if len(raw) > config.MAX_CSV_BYTES:
        return []
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []
    mapping = {name: _CSV_HEADER_MAP.get((name or "").strip().lower()) for name in reader.fieldnames}
    rows = []
    for raw_row in reader:
        row = {}
        for key, value in raw_row.items():
            target = mapping.get(key)
            if target:
                row[target] = value or ""
        rows.append(row)
    return _normalize_rows(rows)


def _parse_manual(text: str | None) -> list[dict]:
    rows = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [part.strip() for part in re.split(r"[,;\t]", line)]
        row = {"email": parts[0] if parts else ""}
        if len(parts) > 1:
            row["first_name"] = parts[1]
        if len(parts) > 2:
            row["last_name"] = parts[2]
        rows.append(row)
    return _normalize_rows(rows)


def _recipient_options(recipients: list[dict]) -> list[dict]:
    options = []
    for recipient in recipients:
        name = " ".join(part for part in (recipient.get("first_name"), recipient.get("last_name")) if part)
        label = f"{recipient['email']} — {name}" if name else recipient["email"]
        options.append({"label": label, "value": recipient["email"]})
    return options


def _summary(recipients: list[dict]) -> html.Div:
    if not recipients:
        return html.Div("Aucun destinataire personnalisé chargé.", className="mf-muted")
    preview = ", ".join(item["email"] for item in recipients[:4])
    suffix = "…" if len(recipients) > 4 else ""
    return html.Div(
        [
            icon("people-fill"),
            html.Span(
                f"{len(recipients)} destinataire(s) prêt(s) : {preview}{suffix}. "
                "Chaque message sera envoyé individuellement.",
            ),
        ],
        style={"display": "flex", "gap": "7px", "alignItems": "center"},
    )


def _attachments_from_store(store: list[dict] | None) -> list[email_sender.OutgoingAttachment]:
    attachments = []
    for item in store or []:
        try:
            data = base64.b64decode(item.get("data", ""))
        except Exception:
            continue
        attachments.append(
            email_sender.attachment_from_upload(
                item.get("filename", "fichier"),
                item.get("content_type", "application/octet-stream"),
                data,
            )
        )
    return attachments


def _draft_attachments_to_store(metadata: list[dict] | None) -> list[dict]:
    upload_root = (BASE_DIR / "uploads").resolve()
    restored = []
    total = 0
    for item in metadata or []:
        stored_path = item.get("stored_path") or ""
        path = (BASE_DIR / stored_path).resolve()
        if upload_root not in path.parents or not path.is_file():
            continue
        size = path.stat().st_size
        ok, _error = validate_attachment(item.get("filename", path.name), size, total)
        if not ok:
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        total += size
        restored.append(
            {
                "filename": safe_filename(item.get("filename", path.name)),
                "content_type": item.get("content_type", "application/octet-stream"),
                "size": size,
                "data": base64.b64encode(data).decode("ascii"),
            }
        )
    return restored


def _draft_body(draft: dict) -> str:
    return draft.get("body_html") or draft.get("body_text") or ""


def _attachment_chips(store: list[dict] | None):
    chips = []
    for index, item in enumerate(store or []):
        chips.append(
            html.Span(
                [
                    icon("paperclip"),
                    html.Span(item.get("filename", "fichier")),
                    html.Span(f"({human_size(item.get('size', 0))})", className="mf-muted"),
                    html.Button(
                        icon("x-lg"),
                        id={"type": "compose-remove-attachment", "index": index},
                        n_clicks=0,
                        title="Retirer",
                    ),
                ],
                className="mf-chip",
            )
        )
    return chips


def _preview_body(body: str, is_html: bool, dark: bool, recipient: dict | None = None) -> str:
    if recipient:
        body = _render_variables(body, recipient)
    fragment = sanitize_html(body) if is_html else text_to_html(body)
    return email_html_document(fragment, dark=dark)


def _draft_item(draft: dict):
    recipients = ", ".join(draft.get("recipients") or []) or "Aucun destinataire"
    created = draft.get("created_at")
    try:
        created_label = format_short_date(datetime.fromisoformat(created)) if created else "—"
    except Exception:
        created_label = "—"
    return html.Div(
        [
            html.Div(
                [
                    html.Div(draft.get("subject") or "(Sans objet)", className="mf-draft-subject"),
                    html.Div(f"{recipients} · {created_label}", className="mf-draft-meta"),
                ],
                className="mf-draft-main",
            ),
            html.Button(
                icon("pencil"),
                id={"type": "compose-load-draft", "id": draft["id"]},
                n_clicks=0,
                className="btn btn-sm btn-soft",
                title="Reprendre ce brouillon",
            ),
            html.Button(
                icon("trash"),
                id={"type": "compose-delete-draft", "id": draft["id"]},
                n_clicks=0,
                className="btn btn-sm btn-danger-soft",
                title="Supprimer le brouillon",
            ),
        ],
        className="mf-draft-item",
    )


def register(app):
    # ---- Panneau de personnalisation ----
    @app.callback(Output("compose-personal-panel", "style"), Input("compose-personalize", "value"))
    def toggle_personalize(enabled):
        return {"display": "block" if enabled else "none", "marginTop": "14px"}

    # ---- Signature ----
    @app.callback(
        Output("compose-body", "value", allow_duplicate=True),
        Input("compose-insert-signature", "n_clicks"),
        State("compose-body", "value"),
        prevent_initial_call=True,
    )
    def insert_signature(_n, body):
        from services.settings_service import get_signature

        signature = get_signature()
        if not signature:
            return no_update
        current = (body or "").rstrip()
        return f"{current}\n\n{signature}".strip()

    # ---- Aperçu principal ----
    @app.callback(
        Output("compose-preview-subject", "children"),
        Output("compose-preview-meta", "children"),
        Output("compose-preview-body", "srcDoc"),
        Input("compose-to", "value"),
        Input("compose-cc", "value"),
        Input("compose-subject", "value"),
        Input("compose-body", "value"),
        Input("compose-format", "value"),
        Input("compose-personalize", "value"),
        Input("compose-preview-recipient", "value"),
        Input("compose-recipients-store", "data"),
        Input("theme-store", "data"),
    )
    def update_preview(to, cc, subject, body, fmt, personalize, preview_email, recipients, theme):
        is_html = fmt == "html"
        dark = (theme or "light") == "dark"
        recipient = None
        if personalize and preview_email:
            recipient = next((item for item in recipients or [] if item.get("email") == preview_email), None)
        rendered_subject = _render_variables(subject or "", recipient) if recipient else (subject or "")
        meta = f"À : {to or '—'}"
        if cc:
            meta += f" · Cc : {cc}"
        if personalize:
            meta += f" · Mode personnalisé ({len(recipients or [])} destinataire(s))"
        return (
            rendered_subject or "Sans objet",
            meta,
            _preview_body(body or "", is_html, dark, recipient),
        )

    # ---- Analyse CSV / saisie manuelle ----
    @app.callback(
        Output("compose-recipients-store", "data"),
        Output("compose-recipients-summary", "children"),
        Output("compose-preview-recipient", "options"),
        Output("compose-preview-recipient", "value"),
        Output("compose-status-store", "data", allow_duplicate=True),
        Input("compose-csv", "contents"),
        Input("compose-parse-manual", "n_clicks"),
        State("compose-manual-recipients", "value"),
        State("compose-recipients-store", "data"),
        prevent_initial_call=True,
    )
    def parse_recipients_list(csv_contents, _n, manual_text, current):
        triggered = ctx.triggered_id
        if triggered == "compose-csv":
            decoded = _decode_upload(csv_contents)
            if decoded and len(decoded[1]) > config.MAX_CSV_BYTES:
                message = _status(
                    "danger",
                    "Fichier CSV trop volumineux",
                    f"La taille maximale autorisée est de {config.MAX_CSV_BYTES // (1024 * 1024)} Mo.",
                )
                current = current or []
                return current, _summary(current), _recipient_options(current), (current[0]["email"] if current else None), message
            recipients = _parse_csv(csv_contents)
        elif triggered == "compose-parse-manual":
            recipients = _parse_manual(manual_text)
        else:
            return no_update, no_update, no_update, no_update, no_update

        if not recipients:
            message = _status(
                "danger",
                "Aucun destinataire valide",
                "Vérifiez le format : une adresse par ligne, ou un CSV avec la colonne email.",
            )
            return [], html.Div("Aucun destinataire valide.", className="mf-danger-text"), [], None, message

        limit = config.MAX_RECIPIENTS_PER_SEND
        limited = recipients[:limit]
        warning = ""
        if len(recipients) > limit:
            warning = f" Seuls les {limit} premiers destinataires ont été conservés (limite par envoi)."
        message = _status(
            "success",
            "Liste analysée",
            f"{len(limited)} destinataire(s) valide(s).{warning}",
        )
        options = _recipient_options(limited)
        return (
            limited,
            _summary(limited),
            options,
            limited[0]["email"] if limited else None,
            message,
        )

    # ---- Aperçu du destinataire personnalisé ----
    @app.callback(
        Output("compose-personal-preview", "children"),
        Input("compose-preview-recipient", "value"),
        Input("compose-recipients-store", "data"),
        Input("compose-subject", "value"),
        Input("compose-body", "value"),
        Input("compose-format", "value"),
        Input("theme-store", "data"),
    )
    def update_personal_preview(email, recipients, subject, body, fmt, theme):
        recipient = next((item for item in recipients or [] if item.get("email") == email), None)
        if recipient is None:
            return html.Div("Sélectionnez un destinataire pour voir l'aperçu.", className="mf-muted mf-small")
        dark = (theme or "light") == "dark"
        return html.Div(
            [
                html.Div(_render_variables(subject or "", recipient) or "Sans objet", className="mf-preview-subject"),
                html.Div(
                    f"À : {recipient['email']}",
                    className="mf-preview-meta",
                ),
                html.Iframe(
                    srcDoc=_preview_body(body or "", fmt == "html", dark, recipient),
                    sandbox="",
                    style={"width": "100%", "height": "220px", "border": "0"},
                    className="mf-preview-frame",
                ),
            ]
        )

    # ---- Pièces jointes ----
    @app.callback(
        Output("compose-attachment-store", "data"),
        Output("compose-attachment-chips", "children"),
        Output("compose-status-store", "data", allow_duplicate=True),
        Input("compose-upload", "contents"),
        State("compose-upload", "filename"),
        State("compose-attachment-store", "data"),
        prevent_initial_call=True,
    )
    def add_attachments(contents, filenames, store):
        if not contents:
            return no_update, no_update, no_update
        entries = contents if isinstance(contents, list) else [contents]
        names = filenames if isinstance(filenames, list) else [filenames]
        store = list(store or [])
        errors = []
        added = 0
        for entry, name in zip(entries, names):
            decoded = _decode_upload(entry)
            if decoded is None:
                errors.append(f"{name or 'fichier'} : contenu illisible.")
                continue
            content_type, data = decoded
            ok, error = validate_attachment(
                safe_filename(name or "fichier"),
                len(data),
                sum(int(item.get("size", 0)) for item in store),
            )
            if not ok:
                errors.append(error)
                continue
            store.append(
                {
                    "filename": safe_filename(name or "fichier"),
                    "content_type": content_type,
                    "size": len(data),
                    "data": base64.b64encode(data).decode("ascii"),
                }
            )
            added += 1
        if errors:
            message = _status(
                "warning" if added else "danger",
                f"{added} fichier(s) ajouté(s)" if added else "Pièce jointe refusée",
                "Certains fichiers n'ont pas été ajoutés.",
                errors,
            )
        elif added:
            message = _status("success", "Pièce(s) jointe(s) ajoutée(s)", f"{added} fichier(s) prêt(s) à l'envoi.")
        else:
            message = no_update
        return store, _attachment_chips(store), message

    @app.callback(
        Output("compose-attachment-store", "data", allow_duplicate=True),
        Output("compose-attachment-chips", "children", allow_duplicate=True),
        Input({"type": "compose-remove-attachment", "index": ALL}, "n_clicks"),
        State("compose-attachment-store", "data"),
        prevent_initial_call=True,
    )
    def remove_attachment(_clicks, store):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update
        index = triggered.get("index")
        store = list(store or [])
        if index is None or index >= len(store):
            return no_update, no_update
        store.pop(index)
        return store, _attachment_chips(store)

    # ---- Confirmation d'envoi ----
    @app.callback(
        Output("compose-confirm-modal", "is_open"),
        Output("compose-confirm-body", "children"),
        Output("compose-confirm-check", "value"),
        Output("compose-status-store", "data", allow_duplicate=True),
        Input("compose-send", "n_clicks"),
        State("compose-to", "value"),
        State("compose-cc", "value"),
        State("compose-bcc", "value"),
        State("compose-subject", "value"),
        State("compose-body", "value"),
        State("compose-personalize", "value"),
        State("compose-recipients-store", "data"),
        State("compose-attachment-store", "data"),
        prevent_initial_call=True,
    )
    def open_confirmation(_n, to, cc, bcc, subject, body, personalize, recipients, attachments):
        if not (subject or "").strip():
            return False, no_update, False, _status("danger", "Sujet manquant", "Renseignez un objet avant l'envoi.")
        if not (body or "").strip():
            return False, no_update, False, _status("danger", "Message vide", "Le corps du message est vide.")

        if personalize:
            recipients = recipients or []
            if not recipients:
                return False, no_update, False, _status(
                    "danger",
                    "Aucun destinataire",
                    "Importez un CSV ou analysez votre liste manuelle avant l'envoi personnalisé.",
                )
            target_count = len(recipients)
            target_label = f"{target_count} destinataire(s), un message individuel chacun"
        else:
            valid = parse_recipients(to)
            invalid = invalid_recipients([to or "", cc or "", bcc or ""])
            if invalid:
                return False, no_update, False, _status(
                    "danger",
                    "Adresse(s) invalide(s)",
                    "Corrigez les adresses suivantes avant l'envoi.",
                    invalid[:8],
                )
            if not valid:
                return False, no_update, False, _status(
                    "danger",
                    "Destinataire manquant",
                    "Ajoutez au moins une adresse email valide.",
                )
            target_count = len(valid)
            target_label = ", ".join(valid[:5]) + ("…" if len(valid) > 5 else "")

        attachment_count = len(attachments or [])
        body_preview = html.Div(
            [
                html.Div(
                    [html.Span("Sujet", className="mf-meta-label"), html.Span(subject)],
                    className="mf-meta-item",
                ),
                html.Div(
                    [html.Span("Destinataires", className="mf-meta-label"), html.Span(target_label)],
                    className="mf-meta-item",
                ),
                html.Div(
                    [
                        html.Span("Pièces jointes", className="mf-meta-label"),
                        html.Span(str(attachment_count) if attachment_count else "Aucune"),
                    ],
                    className="mf-meta-item",
                ),
                html.Div(
                    [
                        html.Span("Mode", className="mf-meta-label"),
                        html.Span("Personnalisé" if personalize else "Standard"),
                    ],
                    className="mf-meta-item",
                ),
            ],
            className="mf-meta-grid",
        )
        if target_count > config.MAX_RECIPIENTS_PER_SEND:
            return False, no_update, False, _status(
                "danger",
                "Trop de destinataires",
                f"La limite est de {config.MAX_RECIPIENTS_PER_SEND} destinataires par envoi. Découpez votre liste.",
            )
        return True, body_preview, False, no_update

    @app.callback(
        Output("compose-confirm-send", "disabled"),
        Input("compose-confirm-check", "value"),
    )
    def toggle_confirm(value):
        return not bool(value)

    @app.callback(
        Output("compose-confirm-modal", "is_open", allow_duplicate=True),
        Input("compose-cancel-send", "n_clicks"),
        prevent_initial_call=True,
    )
    def cancel_send(_n):
        return False

    @app.callback(
        Output("compose-confirm-modal", "is_open", allow_duplicate=True),
        Output("compose-status-store", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Output("compose-reset-store", "data", allow_duplicate=True),
        Output("compose-drafts-refresh", "data", allow_duplicate=True),
        Input("compose-confirm-send", "n_clicks"),
        State("compose-sender", "value"),
        State("compose-format", "value"),
        State("compose-to", "value"),
        State("compose-cc", "value"),
        State("compose-bcc", "value"),
        State("compose-subject", "value"),
        State("compose-body", "value"),
        State("compose-personalize", "value"),
        State("compose-recipients-store", "data"),
        State("compose-attachment-store", "data"),
        State("compose-drafts-refresh", "data"),
        prevent_initial_call=True,
    )
    def confirm_send(
        _n, _sender, fmt, to, cc, bcc, subject, body, personalize, recipients, attachments, refresh
    ):
        is_html = fmt == "html"
        outgoing_attachments = _attachments_from_store(attachments)
        category = classify_category(subject or "", body or "")
        messages = []
        if personalize:
            for recipient in recipients or []:
                messages.append(
                    email_sender.OutgoingMessage(
                        to=[recipient["email"]],
                        subject=_render_variables(subject or "", recipient),
                        body=_render_variables(body or "", recipient),
                        is_html=is_html,
                        attachments=outgoing_attachments,
                        category=category,
                        from_address=_sender or "",
                    )
                )
        else:
            messages.append(
                email_sender.OutgoingMessage(
                    to=parse_recipients(to),
                    cc=parse_recipients(cc),
                    bcc=parse_recipients(bcc),
                    subject=subject or "",
                    body=body or "",
                    is_html=is_html,
                    attachments=outgoing_attachments,
                    category=category,
                    from_address=_sender or "",
                )
            )

        result = email_sender.send_messages(messages, category=category)
        statistics_service.invalidate_cache()

        if result.success:
            status = _status(
                "success",
                "Accepté par Gmail",
                result.message,
            )
            toast = toast_payload(result.message, "success", "Accepté par Gmail")
        elif result.sent_count:
            status = _status(
                "warning",
                "Envoi partiel",
                result.message,
                result.errors,
            )
            toast = toast_payload(result.message, "warning", "Envoi partiel")
        else:
            status = _status("danger", "Échec de l'envoi", result.message, result.errors)
            toast = toast_payload(result.message, "danger", "Envoi échoué")

        return False, status, toast, (refresh or 0) + 1, (refresh or 0) + 1

    # ---- Statut ----
    @app.callback(Output("compose-status", "children"), Input("compose-status-store", "data"))
    def render_status(payload):
        return _render_status(payload)

    # ---- Brouillon ----
    @app.callback(
        Output("compose-status-store", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Output("compose-drafts-refresh", "data", allow_duplicate=True),
        Input("compose-save-draft", "n_clicks"),
        State("compose-to", "value"),
        State("compose-cc", "value"),
        State("compose-bcc", "value"),
        State("compose-subject", "value"),
        State("compose-body", "value"),
        State("compose-format", "value"),
        State("compose-sender", "value"),
        State("compose-attachment-store", "data"),
        State("compose-drafts-refresh", "data"),
        prevent_initial_call=True,
    )
    def save_draft(_n, to, cc, bcc, subject, body, fmt, sender, attachments, refresh):
        if not (subject or "").strip() and not (body or "").strip():
            return (
                _status("danger", "Brouillon vide", "Ajoutez au moins un objet ou un message."),
                no_update,
                no_update,
            )
        email_id = email_sender.save_draft(
            to=to or "",
            cc=cc or "",
            bcc=bcc or "",
            subject=subject or "(Sans objet)",
            body=body or "",
            is_html=fmt == "html",
            attachments=_attachments_from_store(attachments),
            from_address=sender or "",
        )
        return (
            _status("success", "Brouillon enregistré", f"Brouillon #{email_id} sauvegardé localement."),
            toast_payload("Brouillon enregistré.", "success"),
            (refresh or 0) + 1,
        )

    # ---- Liste des brouillons ----
    @app.callback(
        Output("compose-drafts", "children"),
        Input("compose-drafts-refresh", "data"),
        Input("url", "pathname"),
    )
    def render_drafts(_refresh, _path):
        drafts = inbox_service.list_drafts(8)
        if not drafts:
            return html.Div(
                [
                    icon("file-earmark", "mf-empty-icon"),
                    html.Div("Aucun brouillon", className="mf-empty-title"),
                    html.Div("Vos brouillons apparaîtront ici.", className="mf-empty-text"),
                ],
                className="mf-empty mf-empty-compact",
            )
        return html.Div([_draft_item(draft) for draft in drafts], className="mf-drafts-list")

    @app.callback(
        Output("compose-to", "value", allow_duplicate=True),
        Output("compose-cc", "value", allow_duplicate=True),
        Output("compose-bcc", "value", allow_duplicate=True),
        Output("compose-subject", "value", allow_duplicate=True),
        Output("compose-body", "value", allow_duplicate=True),
        Output("compose-format", "value", allow_duplicate=True),
        Output("compose-sender", "value", allow_duplicate=True),
        Output("compose-attachment-store", "data", allow_duplicate=True),
        Output("compose-attachment-chips", "children", allow_duplicate=True),
        Output("compose-status-store", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input({"type": "compose-load-draft", "id": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def load_draft(_clicks):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return (no_update,) * 11
        draft = inbox_service.get_email(int(triggered["id"]))
        if not draft:
            return (no_update,) * 11
        attachments = _draft_attachments_to_store(draft.get("attachments") or [])
        return (
            ", ".join(draft.get("recipients") or []),
            ", ".join(draft.get("cc") or []),
            ", ".join(draft.get("bcc") or []),
            draft.get("subject") or "",
            _draft_body(draft),
            "html" if draft.get("body_html") else "text",
            draft.get("sender") or "",
            attachments,
            _attachment_chips(attachments),
            _status("info", "Brouillon chargé", f"Le brouillon #{draft['id']} a été repris dans l'éditeur."),
            no_update,
        )

    @app.callback(
        Output("compose-drafts-refresh", "data", allow_duplicate=True),
        Output("compose-status-store", "data", allow_duplicate=True),
        Output("toast-store", "data", allow_duplicate=True),
        Input({"type": "compose-delete-draft", "id": ALL}, "n_clicks"),
        State("compose-drafts-refresh", "data"),
        prevent_initial_call=True,
    )
    def delete_draft(_clicks, refresh):
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            return no_update, no_update, no_update
        result = inbox_service.delete_draft(int(triggered["id"]))
        if not result.get("success"):
            return no_update, _status("danger", "Suppression impossible", result.get("message", "")), no_update
        return (
            (refresh or 0) + 1,
            _status("success", "Brouillon supprimé", result.get("message", "")),
            toast_payload(result.get("message", ""), "success"),
        )

    # ---- Préremplissage depuis la boîte de réception ----
    @app.callback(
        Output("compose-to", "value", allow_duplicate=True),
        Output("compose-subject", "value", allow_duplicate=True),
        Output("compose-body", "value", allow_duplicate=True),
        Output("compose-status-store", "data", allow_duplicate=True),
        Input("compose-prefill", "data"),
        prevent_initial_call=True,
    )
    def apply_prefill(payload):
        if not payload:
            return no_update, no_update, no_update, no_update
        return (
            payload.get("to", ""),
            payload.get("subject", ""),
            payload.get("body", ""),
            _status("info", "Réponse préparée", "Le message d'origine a été repris dans l'éditeur."),
        )

    # ---- Réinitialisation ----
    @app.callback(
        Output("compose-to", "value", allow_duplicate=True),
        Output("compose-cc", "value", allow_duplicate=True),
        Output("compose-bcc", "value", allow_duplicate=True),
        Output("compose-subject", "value", allow_duplicate=True),
        Output("compose-body", "value", allow_duplicate=True),
        Output("compose-personalize", "value", allow_duplicate=True),
        Output("compose-recipients-store", "data", allow_duplicate=True),
        Output("compose-attachment-store", "data", allow_duplicate=True),
        Output("compose-attachment-chips", "children", allow_duplicate=True),
        Output("compose-recipients-summary", "children", allow_duplicate=True),
        Output("compose-preview-recipient", "options", allow_duplicate=True),
        Output("compose-preview-recipient", "value", allow_duplicate=True),
        Input("compose-clear", "n_clicks"),
        Input("compose-reset-store", "data"),
        prevent_initial_call=True,
    )
    def reset_compose(_n, _reset):
        return "", "", "", "", "", False, [], [], [], html.Div(), [], None
