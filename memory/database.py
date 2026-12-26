"""Existing import path for the single official MySQL database service."""

from database.connection import Database, DatabaseUnavailable

__all__ = ["Database", "DatabaseUnavailable"]
