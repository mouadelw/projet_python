"""Point d'entrée MailFlow — Flask + Dash.

Lancement :
    .venv/bin/python app.py

Le serveur Flask sert l'application Dash sur toutes les routes : l'accès direct
à /compose, /inbox, etc. fonctionne donc sans 404.
"""

from __future__ import annotations

import dash

from callbacks import (
    archive_callbacks,
    automation_callbacks,
    compose_callbacks,
    dashboard_callbacks,
    filters_callbacks,
    inbox_callbacks,
    navigation_callbacks,
    settings_callbacks,
    statistics_callbacks,
)
from config import config
from database.db import init_db
from database.migrations import remove_legacy_demo_records
from layouts import main_layout
from services.email_archiver import ensure_default_categories

# ---------------------------------------------------------------------------
# Initialisation base de données
# ---------------------------------------------------------------------------
init_db()
remove_legacy_demo_records()
ensure_default_categories()


# ---------------------------------------------------------------------------
# Application Dash
# ---------------------------------------------------------------------------
app = dash.Dash(
    __name__,
    title="MailFlow — Email Automation & Analytics",
    update_title=None,
    suppress_callback_exceptions=True,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
        {"name": "description", "content": "MailFlow — tableau de bord d'automatisation et d'analyse d'emails."},
    ],
)
app.config.suppress_callback_exceptions = True
app.layout = main_layout.layout()
app.validation_layout = main_layout.layout()

# Enregistrement de tous les callbacks.
navigation_callbacks.register(app)
dashboard_callbacks.register(app)
compose_callbacks.register(app)
inbox_callbacks.register(app)
filters_callbacks.register(app)
automation_callbacks.register(app)
archive_callbacks.register(app)
statistics_callbacks.register(app)
settings_callbacks.register(app)

server = app.server
server.config["SECRET_KEY"] = config.SECRET_KEY
server.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

@app.server.route("/health")
def health():
    return {"status": "ok", "app": config.APP_NAME}


if __name__ == "__main__":
    app.run(
        host=config.HOST,
        port=config.PORT,
        debug=config.DEBUG,
        use_reloader=False,
    )
