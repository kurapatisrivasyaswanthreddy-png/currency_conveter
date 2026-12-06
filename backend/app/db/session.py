"""Database engine and sessions."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker


@lru_cache
def get_engine(url: str) -> Engine:
    kwargs = {}
    if url.startswith("sqlite"):
        # FastAPI may use the connection from another thread than the one that opened it.
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_conn, _record):  # SQLite ignores FOREIGN KEYs unless asked
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    return engine


def new_session(url: str) -> Session:
    return sessionmaker(bind=get_engine(url), expire_on_commit=False)()


def safe_url(url: str) -> str:
    """The URL without any password, for logs and the status endpoint."""
    from sqlalchemy.engine import make_url

    return make_url(url).render_as_string(hide_password=True)
