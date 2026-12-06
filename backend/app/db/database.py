from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def normalize_database_url(database_url: str) -> str:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or url.database in (None, "", ":memory:"):
        return database_url
    database = Path(url.database)
    if not database.is_absolute():
        database = Path(__file__).resolve().parents[2] / database
    database.parent.mkdir(parents=True, exist_ok=True)
    return url.set(database=str(database)).render_as_string(hide_password=False)


def make_engine(database_url: str | None = None) -> Engine:
    resolved_url = normalize_database_url(database_url or get_settings().database_url)
    kwargs: dict[str, object] = {"pool_pre_ping": True}
    if resolved_url.startswith("sqlite:"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}
    engine = create_engine(resolved_url, **kwargs)
    if resolved_url.startswith("sqlite:"):
        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
