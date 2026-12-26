"""Bounded MySQL pool, safe diagnostics, and explicit schema checks."""

from contextlib import contextmanager
from collections.abc import Iterator

from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from database.session import session_scope
from database.settings import DatabaseSettings

SCHEMA_REVISION = "0001_foundation"


class DatabaseUnavailable(RuntimeError):
    """A safe user-facing database error, without driver details or secrets."""


def database_error_message(error: Exception) -> str:
    original = getattr(error, "orig", error)
    args = getattr(original, "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    if code == 1045:
        return "MySQL authentication failed. Check DB_USER and DB_PASSWORD and the user's grants."
    if code == 1049:
        return "MySQL database is missing. Create DB_NAME using docs/database.md, then run python scripts/setup_database.py --apply."
    if code in (2002, 2003, 2006, 2013):
        return "MySQL is unreachable. Start MySQL80 and check DB_HOST, DB_PORT, and firewall settings."
    return "MySQL operation failed. Check DB_* configuration, service availability, and migration status."


class Database:
    def __init__(self, settings: DatabaseSettings | None = None):
        self.settings = settings or DatabaseSettings.from_env()
        self.engine = create_engine(
            self.settings.url, pool_size=self.settings.pool_size,
            max_overflow=self.settings.max_overflow, pool_pre_ping=True,
            pool_recycle=1800, pool_timeout=self.settings.connect_timeout,
            hide_parameters=True,
            connect_args={"connect_timeout": self.settings.connect_timeout,
                          "read_timeout": self.settings.connect_timeout,
                          "write_timeout": self.settings.connect_timeout},
        )
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def session(self) -> Iterator[Session]:
        try:
            with session_scope(self.session_factory) as session:
                yield session
        except SQLAlchemyError as error:
            raise DatabaseUnavailable(database_error_message(error)) from None

    def initialize(self) -> None:
        """Verify connectivity and revision. Never auto-migrate or create users."""
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                revision = MigrationContext.configure(connection).get_current_revision()
                if revision != SCHEMA_REVISION:
                    raise DatabaseUnavailable(
                        "MySQL schema requires setup. Run python scripts/setup_database.py --apply "
                        "against the configured development database."
                    )
        except SQLAlchemyError as error:
            raise DatabaseUnavailable(database_error_message(error)) from None

    def setup_schema(self) -> None:
        """Create the foundation schema when explicitly requested by setup tooling."""
        from database.base import Base
        import database.models  # noqa: F401 - register mapped tables

        try:
            Base.metadata.create_all(self.engine)
            with self.engine.begin() as connection:
                connection.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
                connection.execute(text("DELETE FROM alembic_version"))
                connection.execute(text("INSERT INTO alembic_version (version_num) VALUES (:revision)"), {"revision": SCHEMA_REVISION})
        except SQLAlchemyError as error:
            raise DatabaseUnavailable(database_error_message(error)) from None

    def health_check(self) -> dict:
        try:
            self.initialize()
            return {"ok": True, "message": "MySQL connected; schema is current."}
        except DatabaseUnavailable as error:
            return {"ok": False, "message": str(error)}

    def close(self) -> None:
        self.engine.dispose()
