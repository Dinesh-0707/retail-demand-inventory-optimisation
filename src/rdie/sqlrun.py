"""Executes sql/*.sql in order against a DuckDB database and returns a connection."""
from __future__ import annotations

import duckdb

from .config import DATA_PROC, DATA_RAW, DB_PATH, SQL_DIR


def build_database(raw_dir=DATA_RAW, db_path=DB_PATH) -> duckdb.DuckDBPyConnection:
    DATA_PROC.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    for f in sorted(SQL_DIR.glob("*.sql")):
        con.execute(f.read_text().replace("{RAW}", raw_dir.as_posix()))
    return con


def connect(db_path=DB_PATH, read_only=True) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(db_path), read_only=read_only)
