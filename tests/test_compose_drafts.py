import base64

from callbacks import compose_callbacks
from config import config


def test_draft_attachments_restore_from_uploads_only(monkeypatch, tmp_path):
    upload_root = tmp_path / "uploads"
    upload_root.mkdir()
    attachment = upload_root / "notes.txt"
    attachment.write_bytes(b"draft attachment")
    monkeypatch.setattr(compose_callbacks, "BASE_DIR", tmp_path)

    restored = compose_callbacks._draft_attachments_to_store(
        [
            {
                "filename": "notes.txt",
                "content_type": "text/plain",
                "stored_path": "uploads/notes.txt",
            },
            {
                "filename": "secret.txt",
                "content_type": "text/plain",
                "stored_path": "../secret.txt",
            },
        ]
    )

    assert len(restored) == 1
    assert restored[0]["filename"] == "notes.txt"
    assert base64.b64decode(restored[0]["data"]) == b"draft attachment"


def test_csv_import_enforces_configured_upload_limit(monkeypatch):
    monkeypatch.setattr(config, "MAX_CSV_BYTES", 8)
    contents = "data:text/csv;base64," + base64.b64encode(b"email\na@example.com\n").decode("ascii")

    assert compose_callbacks._parse_csv(contents) == []


def test_loading_html_draft_uses_original_html_not_plaintext_snippet():
    original_html = "<p>Full <strong>HTML</strong> content</p>"

    assert compose_callbacks._draft_body(
        {"body_html": original_html, "body_text": "Plain fallback snippet"}
    ) == original_html
