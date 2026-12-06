"""Alembic environment: connects to DATABASE_URL and runs the migrations in versions/."""

from alembic import context
from sqlalchemy import pool

from app.core.config import get_settings
from app.db.models import Base
from app.db.session import get_engine

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    # create_app()/tests pass the URL in; the alembic command line uses the settings.
    return config.attributes.get("database_url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = config.attributes.get("connection")
    if connectable is None:
        engine = get_engine(_url())
        with engine.connect() as connection:
            _run(connection)
    else:
        _run(connectable)


def _run(connection) -> None:
    # render_as_batch: lets later migrations ALTER tables on SQLite too.
    context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

_ = pool  # imported for alembic templates that expect it
