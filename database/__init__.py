"""MySQL persistence, session ownership, and schema lifecycle."""

from database.connection import Database, DatabaseUnavailable

__all__ = ["Database", "DatabaseUnavailable"]
