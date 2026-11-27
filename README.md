# MailFlow

MailFlow is a small local email application with two pages: **Send Email** and **Mini Dashboard**. It uses Gmail SMTP for real messages and SQLite for successful-send history and dashboard statistics.

The dashboard can display six clearly fictional `example.test` demo records when no real emails have been sent, or whenever `DEMO_MODE=true`. Demo records are stored separately and never count as real sends. Demo mode does not disable real SMTP sending.

## Run

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
.venv/bin/python app.py
```

Open <http://127.0.0.1:8050>. Set `SMTP_USERNAME` and `SMTP_PASSWORD` in `.env` to your Gmail address and Google App Password. Keep `.env` private. MailFlow does not send anything at startup.

`SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, and `SMTP_USE_SSL` default to Gmail's STARTTLS endpoint. `DATABASE_URL`, `HOST`, `PORT`, `DEMO_MODE`, and `MAX_ATTACHMENT_MB` can also be configured in `.env`.

The database is created at `instance/mailflow.db` by default. Existing `emails` rows are copied into the simplified sent-email table without deleting the original table or records.

## Tests

```bash
.venv/bin/python -m pytest -q
```

SMTP is mocked in tests; no real messages are sent.
