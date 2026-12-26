import logging

from auric_logging import configure_logging, redact
from database.settings import DatabaseSettings


def test_redacts_secrets_and_database_passwords():
    text = "GROQ_API_KEY=gsk-secret Bearer abc123 mysql://user:pass@localhost/auric"
    result = redact(text)
    assert "gsk-secret" not in result
    assert "abc123" not in result
    assert "user:pass" not in result
    assert "[REDACTED]" in result


def test_settings_url_hides_password_in_default_rendering():
    settings = DatabaseSettings(user="auric", password="super-secret")
    assert "super-secret" not in str(settings)
    assert settings.url.get_backend_name() == "mysql"


def test_logging_setup_is_idempotent(tmp_path):
    configure_logging(tmp_path, "INFO")
    configure_logging(tmp_path, "INFO")
    owned = [handler for handler in logging.getLogger().handlers if getattr(handler, "_auric_owned", False)]
    assert len(owned) == 2
