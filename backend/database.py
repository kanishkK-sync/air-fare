"""SQLAlchemy engine and session management supporting local SQLite and Neon PostgreSQL."""

from collections.abc import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import settings


def create_db_engine(database_url: str):
    """Build SQLAlchemy engine tuned for either SQLite or Neon serverless PostgreSQL."""
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        eng = create_engine(database_url, connect_args={"check_same_thread": False}, future=True)

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.close()

        return eng

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        future=True,
    )


engine = create_db_engine(settings.effective_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
