"""
AURIC - Activity Logger
Records all significant AURIC events to the database for auditing.
"""

from database.models import SystemEvent
from memory.database import Database


class ActivityLogger:
    """Writes and retrieves activity events from MySQL."""

    def __init__(self, db: Database = None):
        self.db = db or Database()

    def log(self, event_type: str, details: str) -> None:
        """
        Persist an activity event.

        Args:
            event_type: Category string (e.g. "APP_OPEN", "FILE_DELETE", "ERROR").
            details:    Human-readable description of the event.
        """
        try:
            with self.db.session() as session:
                session.add(SystemEvent(user_id=self.db.settings.user_id, event_type=event_type, details=details))
        except Exception:
            # Logging must never crash the main application
            pass

    def get_recent_activity(self, limit: int = 50) -> list[dict]:
        """Return the most recent *limit* activity log entries, newest first."""
        with self.db.session() as session:
            return [{"id": row.id, "timestamp": row.timestamp, "event_type": row.event_type, "details": row.details} for row in session.query(SystemEvent).order_by(SystemEvent.id.desc()).limit(limit).all()]
