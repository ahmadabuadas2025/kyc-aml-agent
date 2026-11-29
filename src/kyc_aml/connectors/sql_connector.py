"""SQL connector: works with Postgres (production) and SQLite (tests) via SQLAlchemy.

SQLAlchemy gives one API over many databases; only the URL changes:
    postgresql+psycopg://user:pass@host:5432/db
    sqlite:///data/synthetic/gulf_bank.db
"""
from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, text


class SqlConnector:
    def __init__(self, url: str, table: str, limit: int | None = None):
        if not table.replace("_", "").isalnum():
            # Table names can't be bind parameters, so we whitelist characters
            # to block SQL injection through the table name.
            raise ValueError(f"invalid table name: {table!r}")
        self.engine = create_engine(url)
        self.table = table
        self.limit = limit

    def read(self) -> Iterator[dict[str, Any]]:
        sql = f"SELECT * FROM {self.table}"
        params = {}
        if self.limit:
            sql += " LIMIT :limit"
            params["limit"] = self.limit
        with self.engine.connect() as conn:
            for row in conn.execute(text(sql), params).mappings():
                # Mapper expects strings like a CSV gives; keep None as None
                yield {k: (None if v is None else str(v)) for k, v in row.items()}
