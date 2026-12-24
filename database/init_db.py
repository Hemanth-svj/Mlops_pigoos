"""Database initialization utility.

Creates all 18 SQLAlchemy tables in the configured database (SQLite by default,
PostgreSQL-ready via DATABASE_URL).
"""

from __future__ import annotations

from sqlalchemy import inspect

import database.models  # noqa: F401 - ensures all models register with Base.metadata
from database.base import Base, DATABASE_URL, engine


def init_db() -> list[str]:
    """Create all database tables if they do not exist and return table names."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    return sorted(inspector.get_table_names())


if __name__ == "__main__":
    tables = init_db()
    print(f"Database initialized at: {DATABASE_URL}")
    print(f"Tables verified ({len(tables)}): {', '.join(tables)}")
