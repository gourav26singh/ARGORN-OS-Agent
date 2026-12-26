"""Per-operation transactions; sessions are never shared between threads."""

from contextlib import contextmanager
from collections.abc import Iterator

from sqlalchemy.orm import Session, sessionmaker


@contextmanager
def session_scope(factory: sessionmaker) -> Iterator[Session]:
    with factory.begin() as session:
        yield session
