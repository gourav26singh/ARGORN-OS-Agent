"""
AURIC - User Preferences
Key-value preference store backed by SQLite.
"""

from database.models import Preference
from memory.database import Database


class UserPreferences:
    """Persistent key-value store for AURIC user preferences."""

    def __init__(self, db: Database = None):
        self.db = db or Database()

    def set(self, key: str, value: str) -> bool:
        """Create or update a preference entry."""
        try:
            with self.db.session() as session:
                preference = session.get(Preference, (self.db.settings.user_id, key))
                if preference:
                    preference.value = value
                else:
                    session.add(Preference(user_id=self.db.settings.user_id, key=key, value=value))
            return True
        except Exception:
            return False

    def get(self, key: str, default=None) -> str | None:
        """Retrieve a preference value by key."""
        with self.db.session() as session:
            row = session.get(Preference, (self.db.settings.user_id, key))
            return row.value if row else default

    def get_all(self) -> dict:
        """Return all preferences as a {key: value} dict."""
        with self.db.session() as session:
            rows = session.query(Preference).filter(Preference.user_id == self.db.settings.user_id).all()
            return {row.key: row.value for row in rows}

    def delete(self, key: str) -> bool:
        """Remove a preference entry by key."""
        try:
            with self.db.session() as session:
                row = session.get(Preference, (self.db.settings.user_id, key))
                if row:
                    session.delete(row)
            return True
        except Exception:
            return False
