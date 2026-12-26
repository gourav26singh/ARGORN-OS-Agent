"""Small conversion helpers shared by MySQL-backed memory services."""

import json


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)


def decode(value):
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value
