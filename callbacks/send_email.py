import base64
import binascii

from dash import Input, Output, State, html

from config import config
from services.email_sender import send_email


def decode_attachment(contents: str | None, filename: str | None) -> dict | None:
    if not contents:
        return None
    maximum_encoded_size = ((config.MAX_ATTACHMENT_BYTES + 2) // 3) * 4 + 512
    if not isinstance(contents, str) or len(contents) > maximum_encoded_size:
        raise ValueError("Attachment exceeds the configured size limit.")
    header, separator, encoded_data = contents.partition(",")
    if not separator or not header.startswith("data:") or not header.endswith(";base64"):
        raise ValueError("The attachment could not be read.")
    content_type = header[5:-7] or "application/octet-stream"
    try:
        data = base64.b64decode(encoded_data, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("The attachment could not be read.") from None
    if len(data) > config.MAX_ATTACHMENT_BYTES:
        raise ValueError("Attachment exceeds the configured size limit.")
    return {"filename": filename or "", "content_type": content_type, "data": data}


def register(app):
    @app.callback(
        Output("email-feedback", "children"),
        Input("email-send", "n_clicks"),
        State("email-recipient", "value"),
        State("email-subject", "value"),
        State("email-body", "value"),
        State("email-attachment", "contents"),
        State("email-attachment", "filename"),
        prevent_initial_call=True,
    )
    def handle_send(n_clicks, recipient, subject, body, attachment_contents, filename):
        if not n_clicks:
            return ""
        try:
            attachment = decode_attachment(attachment_contents, filename)
        except ValueError as exc:
            return html.Div(str(exc), className="notice error")
        result = send_email(recipient, subject, body, attachment)
        status_class = "success" if result.success else "error"
        return html.Div(result.message, className=f"notice {status_class}")
