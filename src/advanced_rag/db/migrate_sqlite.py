"""SQLite to PostgreSQL data migration utility.

Safely copies existing records from SQLite (e.g., data/ops.db) into PostgreSQL
without losing data, maintaining referential integrity and handling conflicts idempotently.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import Engine

from advanced_rag.config import get_settings
from advanced_rag.db.models import Base
from advanced_rag.db.session import get_engine as get_pg_engine

logger = logging.getLogger(__name__)


def migrate_sqlite_to_postgres(sqlite_path: str | Path | None = None) -> dict[str, int]:
    """Migrate all matching tables and rows from SQLite into PostgreSQL.

    Returns:
        dict[str, int]: Mapping of table_name -> migrated_row_count
    """
    settings = get_settings()
    path = Path(sqlite_path) if sqlite_path else settings.absolute(settings.sqlite_path)

    if not path.exists():
        logger.info("No SQLite database found at %s. Nothing to migrate.", path)
        return {}

    sqlite_url = f"sqlite+pysqlite:///{path.as_posix()}"
    logger.info("Starting migration from SQLite (%s) to PostgreSQL", path)

    sqlite_engine = create_engine(sqlite_url, connect_args={"check_same_thread": False})
    pg_engine = get_pg_engine()

    # Ensure tables exist in PostgreSQL
    Base.metadata.create_all(bind=pg_engine)

    sqlite_insp = inspect(sqlite_engine)
    pg_insp = inspect(pg_engine)

    sqlite_tables = set(sqlite_insp.get_table_names())
    pg_tables = set(pg_insp.get_table_names())
    common_tables = sqlite_tables.intersection(pg_tables)

    # Order tables to respect foreign keys
    dependency_order = [
        "document_metadata",
        "ingestion_runs",
        "approval_audit",
        "clusters",
        "namespaces",
        "nodes",
        "deployments",
        "pods",
        "k8s_services",
        "k8s_events",
        "container_log_metadata",
        "incidents",
        "slo_breaches",
        "conversation_sessions",
        "user_queries",
    ]
    tables_to_migrate = [t for t in dependency_order if t in common_tables] + [
        t for t in common_tables if t not in dependency_order
    ]

    migrated_counts: dict[str, int] = {}

    with sqlite_engine.connect() as src_conn, pg_engine.begin() as dst_conn:
        for table_name in tables_to_migrate:
            table_obj = Base.metadata.tables.get(table_name)
            if table_obj is None:
                continue

            rows = src_conn.execute(select(table_obj)).mappings().all()
            if not rows:
                migrated_counts[table_name] = 0
                continue

            count = 0
            for row in rows:
                row_dict = dict(row)
                pk_cols = [c.name for c in table_obj.primary_key.columns]

                # Check if record already exists in destination
                where_clauses = [table_obj.c[pk] == row_dict[pk] for pk in pk_cols if pk in row_dict]
                if where_clauses:
                    existing = dst_conn.execute(select(table_obj).where(*where_clauses)).first()
                    if existing:
                        continue

                dst_conn.execute(table_obj.insert().values(**row_dict))
                count += 1

            migrated_counts[table_name] = count
            logger.info("Migrated %d rows for table '%s'", count, table_name)

    logger.info("SQLite to PostgreSQL migration completed: %s", migrated_counts)
    return migrated_counts


def main():
    parser = argparse.ArgumentParser(description="Migrate SQLite data to PostgreSQL")
    parser.add_argument("--sqlite-path", help="Path to SQLite database file", default=None)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    counts = migrate_sqlite_to_postgres(args.sqlite_path)
    print(f"Migration completed. Summary: {counts}")


if __name__ == "__main__":
    main()

