import json
import logging
from pathlib import Path

import pytest

from auric_logging import LOGGER_NAME, configure_logging


@pytest.fixture(autouse=True)
def clean_auric_handlers():
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    yield
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def test_structured_redaction_and_exception_traceback(tmp_path: Path, monkeypatch, capsys):
    secrets = {
        "DB_PASSWORD": "db-password-known-123",
        "GROQ_API_KEY": "groq-key-known-456",
        "GEMINI_API_KEY": "gemini-key-known-789",
    }
    for name, value in secrets.items():
        monkeypatch.setenv(name, value)

    configure_logging(tmp_path)
    logger = logging.getLogger(LOGGER_NAME)
    try:
        raise RuntimeError(f"failure with token={secrets['GROQ_API_KEY']}")
    except RuntimeError:
        logger.exception(
            "password=%s api_key=generic-key token=generic-token "
            "Authorization: Bearer bearer-known database=postgresql://user:db-url-secret@host/db "
            "env=%s",
            secrets["DB_PASSWORD"],
            secrets["GEMINI_API_KEY"],
        )

    output = (tmp_path / "auric.jsonl").read_text(encoding="utf-8")
    record = json.loads(output)
    assert record["level"] == "ERROR"
    assert record["logger"] == LOGGER_NAME
    assert "exception" in record
    combined = output + capsys.readouterr().err
    for secret in (*secrets.values(), "bearer-known", "db-url-secret"):
        assert secret not in combined
    assert "[REDACTED]" in combined
    assert "RuntimeError" in record["exception"]


def test_configuration_is_idempotent_and_rotating(tmp_path: Path):
    configure_logging(tmp_path, "DEBUG")
    configure_logging(tmp_path, "INFO")
    logger = logging.getLogger(LOGGER_NAME)
    owned = [handler for handler in logging.getLogger().handlers if getattr(handler, "_auric_owned", False)]
    assert len(owned) == 2
    assert logging.getLogger().level == logging.INFO
    file_handler = next(handler for handler in owned if getattr(handler, "_auric_kind") == "file")
    assert file_handler.maxBytes == 2_000_000
    assert file_handler.backupCount == 3
