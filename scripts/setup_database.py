"""Explicit MySQL foundation setup. Never runs automatically from the app."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database.connection import Database, DatabaseUnavailable
from database.models import User


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare AURIC's configured MySQL database.")
    parser.add_argument("--apply", action="store_true", help="Create the foundation schema and local user record.")
    args = parser.parse_args()
    if not args.apply:
        parser.error("refusing to change the database without --apply")
    database = Database()
    try:
        database.setup_schema()
        with database.session() as session:
            if not session.get(User, database.settings.user_id):
                session.add(User(id=database.settings.user_id, display_name="Local user"))
        print("AURIC MySQL foundation schema is ready.")
        return 0
    except DatabaseUnavailable as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1
    finally:
        database.close()


if __name__ == "__main__":
    raise SystemExit(main())
