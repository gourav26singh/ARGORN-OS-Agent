"""Check MySQL connectivity and schema status without mutating data."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database.connection import Database


if __name__ == "__main__":
    db = Database()
    try:
        result = db.health_check()
        print(result["message"])
        raise SystemExit(0 if result["ok"] else 1)
    finally:
        db.close()
