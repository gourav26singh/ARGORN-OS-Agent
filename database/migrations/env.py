from alembic import context
from sqlalchemy import create_engine, pool

from database.base import Base
import database.models  # noqa: F401

config = context.config
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=__import__('database.settings', fromlist=['DatabaseSettings']).DatabaseSettings.from_env().url.render_as_string(hide_password=False), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    settings = __import__('database.settings', fromlist=['DatabaseSettings']).DatabaseSettings.from_env()
    connectable = create_engine(settings.url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
