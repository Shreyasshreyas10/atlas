import logging
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _ensure_data_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def get_engine():
    settings = get_settings()
    _ensure_data_dir(settings.data_dir)
    _ensure_data_dir(settings.embeddings_dir)
    url = f"sqlite:///{settings.db_path.resolve()}"
    return create_engine(url, connect_args={"check_same_thread": False})


engine = get_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Columns to add via ALTER TABLE if they don't exist yet (SQLite safe migration).
_MIGRATIONS: list[tuple[str, str, str]] = [
    # (table, column, definition)
    ("papers", "countries_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("ideas", "gap_item_id", "INTEGER REFERENCES gap_items(id)"),
    ("ideas", "suggestion_id", "INTEGER REFERENCES topic_suggestions(id)"),
]


def _run_migrations() -> None:
    """Add new columns to existing tables without touching existing data."""
    with engine.connect() as conn:
        for table, column, definition in _MIGRATIONS:
            try:
                # PRAGMA table_info returns rows even if no rows in table
                rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
                existing_cols = {row[1] for row in rows}
                if column not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))
                    conn.commit()
                    logger.info("Migration: added column %s.%s", table, column)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Migration warning for %s.%s: %s", table, column, exc)


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _run_migrations()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
