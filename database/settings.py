"""Validated environment configuration; secrets never appear in repr."""

import os
import re
from dataclasses import dataclass, field

from sqlalchemy.engine import URL


@dataclass(frozen=True)
class DatabaseSettings:
    host: str = "localhost"
    port: int = 3306
    name: str = "auric_db"
    user: str = "auric_user"
    password: str = field(default="", repr=False)
    connect_timeout: int = 5
    pool_size: int = 3
    max_overflow: int = 2
    user_id: int = 1

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", self.name):
            raise ValueError("DB_NAME must contain 1-64 letters, digits, or underscores.")
        if not self.host or not self.user:
            raise ValueError("DB_HOST and DB_USER must be configured.")
        if not 1 <= self.port <= 65535:
            raise ValueError("DB_PORT must be between 1 and 65535.")
        if not 1 <= self.connect_timeout <= 60:
            raise ValueError("DB_CONNECT_TIMEOUT must be between 1 and 60 seconds.")
        if not 1 <= self.pool_size <= 10 or not 0 <= self.max_overflow <= 10:
            raise ValueError("Database pool settings exceed supported bounds.")
        if self.user_id < 1:
            raise ValueError("AURIC_USER_ID must be a positive integer.")

    @classmethod
    def from_env(cls) -> "DatabaseSettings":
        import config  # Load the project's .env without overriding process settings.

        try:
            return cls(
                host=os.getenv("DB_HOST", "localhost"),
                port=int(os.getenv("DB_PORT", "3306")),
                name=os.getenv("DB_NAME", "auric_db"),
                user=os.getenv("DB_USER", "auric_user"),
                password=os.getenv("DB_PASSWORD", ""),
                connect_timeout=int(os.getenv("DB_CONNECT_TIMEOUT", "5")),
                pool_size=int(os.getenv("DB_POOL_SIZE", "3")),
                max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "2")),
                user_id=int(os.getenv("AURIC_USER_ID", "1")),
            )
        except ValueError:
            raise ValueError("Invalid DB_* configuration; check database setup documentation.") from None

    @property
    def url(self) -> URL:
        return URL.create(
            "mysql+pymysql", username=self.user, password=self.password,
            host=self.host, port=self.port, database=self.name,
            query={"charset": "utf8mb4"},
        )
