from dash import dcc, html


def layout():
    return html.Main(
        [
            html.Div(
                [
                    html.H1("Send Email"),
                    html.P("Compose and send an email using your Gmail account."),
                ],
                className="page-heading",
            ),
            html.Section(
                [
                    html.Label("Recipient", htmlFor="email-recipient"),
                    dcc.Input(
                        id="email-recipient",
                        type="email",
                        placeholder="name@example.com",
                        required=True,
                        className="form-control",
                    ),
                    html.Label("Subject", htmlFor="email-subject"),
                    dcc.Input(
                        id="email-subject",
                        type="text",
                        placeholder="Subject",
                        maxLength=998,
                        required=True,
                        className="form-control",
                    ),
                    html.Label("Message", htmlFor="email-body"),
                    dcc.Textarea(
                        id="email-body",
                        placeholder="Write your message...",
                        required=True,
                        className="form-control message-input",
                    ),
                    html.Label("Attachment (optional)", htmlFor="email-attachment"),
                    dcc.Upload(
                        id="email-attachment",
                        children=html.Div("Choose a file or drag it here"),
                        className="upload-box",
                        multiple=False,
                    ),
                    html.Button("Send email", id="email-send", n_clicks=0, className="primary-button"),
                    html.Div(id="email-feedback", role="status", className="feedback"),
                ],
                className="panel compose-form",
            ),
        ],
        className="send-page",
    )
