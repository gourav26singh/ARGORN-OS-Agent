"""Structured, rotating application logs with conservative secret redaction."""

import json
import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "AURIC"
_SECRET_KEYS = re.compile(r"(?i)(password|api[_-]?key|token|secret)\s*([=:])\s*([^\s,;]+)")
_BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+")
_URL_PASSWORD = re.compile(r"(?i)(://[^:/\s]+:)[^@/\s]+(@)")


def redact(value: str) -> str:
    value = _SECRET_KEYS.sub(lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]", value)
    value = _BEARER.sub(r"\1[REDACTED]", value)
    value = _URL_PASSWORD.sub(r"\1[REDACTED]\2", value)
    for name, secret in os.environ.items():
        if secret and any(marker in name.upper() for marker in ("PASSWORD", "API_KEY", "TOKEN", "SECRET", "CREDENTIAL")):
            value = value.replace(secret, "[REDACTED]")
    return value


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        if record.exc_info:
            record.exc_text = redact(logging.Formatter().formatException(record.exc_info))
            record.exc_info = None
        elif record.exc_text:
            record.exc_text = redact(record.exc_text)
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if record.exc_text:
            payload["exception"] = redact(record.exc_text)
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(log_dir: str | Path, level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    for handler in tuple(root.handlers):
        if getattr(handler, "_auric_owned", False):
            root.removeHandler(handler)
            handler.close()
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    formatter = JsonFormatter()
    file_handler = RotatingFileHandler(Path(log_dir) / "auric.jsonl", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    file_handler._auric_owned = True
    file_handler._auric_kind = "file"
    file_handler.setFormatter(formatter)
    file_handler.addFilter(RedactionFilter())
    console_handler = logging.StreamHandler()
    console_handler._auric_owned = True
    console_handler._auric_kind = "console"
    console_handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    console_handler.addFilter(RedactionFilter())
    root.addHandler(file_handler)
    root.addHandler(console_handler)
