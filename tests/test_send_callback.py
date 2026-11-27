import base64

import pytest

from callbacks.send_email import decode_attachment
from config import config


def test_decode_attachment_reads_data_uri():
    contents = "data:text/plain;base64," + base64.b64encode(b"hello").decode()

    attachment = decode_attachment(contents, "notes.txt")

    assert attachment == {
        "filename": "notes.txt",
        "content_type": "text/plain",
        "data": b"hello",
    }


def test_decode_attachment_rejects_malformed_and_oversized_data(monkeypatch):
    with pytest.raises(ValueError, match="could not be read"):
        decode_attachment("not-a-data-uri", "notes.txt")

    monkeypatch.setattr(config, "MAX_ATTACHMENT_BYTES", 3)
    contents = "data:text/plain;base64," + base64.b64encode(b"four").decode()

    with pytest.raises(ValueError, match="size limit"):
        decode_attachment(contents, "notes.txt")
