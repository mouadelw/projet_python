import dash
from flask import Flask

from callbacks import navigation, send_email
from config import config
from database.db import init_db
from database.migrations import migrate_legacy_sent_emails
from layouts import main_layout
from services.dashboard_service import ensure_demo_data

engine = init_db()
migrate_legacy_sent_emails(engine)
ensure_demo_data()

app = dash.Dash(
    __name__,
    title="MailFlow",
    update_title=None,
    suppress_callback_exceptions=True,
    meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
)
app.layout = main_layout.layout()
app.server.config["MAX_CONTENT_LENGTH"] = config.MAX_ATTACHMENT_BYTES * 4 // 3 + 1024 * 1024


@app.server.get("/health")
def health():
    return {"status": "ok"}


navigation.register(app)
send_email.register(app)
server: Flask = app.server


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=False, use_reloader=False)
