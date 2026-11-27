from services.settings_service import get_public_settings, set_settings
from utils.crypto import decrypt_secret, encrypt_secret


def test_secret_with_encryption_prefix_is_still_encrypted():
    secret = "enc:literal-provider-password"

    encrypted = encrypt_secret(secret)

    assert encrypted != secret
    assert decrypt_secret(encrypted) == secret


def test_public_settings_never_return_stored_passwords():
    set_settings({"smtp_password": "smtp-test-secret", "imap_password": "imap-test-secret"})

    public = get_public_settings()

    assert public["smtp_password"] == ""
    assert public["imap_password"] == ""
    assert public["smtp_password_set"] is True
    assert public["imap_password_set"] is True
