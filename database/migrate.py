"""
PostgreSQL migration runner for Relay.
Applies raw SQL files from database/init-scripts/ sequentially and idempotently.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

import psycopg

INIT_SCRIPTS_DIR = Path(__file__).resolve().parent / "init-scripts"
DEFAULT_DSN = "postgresql://chat_user:chat_pass@postgres:5432/chat_db"


def clean_dsn(dsn: str) -> str:
    """Normalize SQLAlchemy-style driver URLs to standard PostgreSQL connection strings."""
    if dsn.startswith("postgresql+psycopg://"):
        return dsn.replace("postgresql+psycopg://", "postgresql://", 1)
    return dsn


def apply_migrations(
    conn: psycopg.Connection,
    include_seed: bool = False,
    scripts_dir: Path | None = None,
) -> list[str]:
    """
    Applies unapplied migration scripts in alphabetical order.
    Returns the list of migration filenames applied during this invocation.
    """
    if scripts_dir is None:
        scripts_dir = INIT_SCRIPTS_DIR

    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT filename FROM schema_migrations;")
        applied_files = {row[0] for row in cur.fetchall()}

    sql_files = sorted(scripts_dir.glob("*.sql"), key=lambda p: p.name)
    newly_applied: list[str] = []

    for sql_file in sql_files:
        filename = sql_file.name

        if filename == "03-seed-data.sql":
            if not include_seed:
                continue

            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.tables 
                        WHERE table_schema = 'public' AND table_name = 'users'
                    );
                    """
                )
                table_exists = cur.fetchone()[0]
                if table_exists:
                    cur.execute("SELECT COUNT(*) FROM users;")
                    user_count = cur.fetchone()[0]
                    if user_count > 0:
                        continue

        if filename in applied_files:
            continue

        sql_content = sql_file.read_text(encoding="utf-8")

        try:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(sql_content)
                    cur.execute(
                        """
                        INSERT INTO schema_migrations (filename, applied_at)
                        VALUES (%s, NOW());
                        """,
                        (filename,),
                    )
            newly_applied.append(filename)
            print(f"Applied migration: {filename}")
        except Exception as exc:
            print(f"Failed to apply migration {filename}: {exc}", file=sys.stderr)
            raise

    return newly_applied


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Relay PostgreSQL migrations.")
    parser.add_argument(
        "--dsn",
        type=str,
        default=os.environ.get("DATABASE_URL", DEFAULT_DSN),
        help=f"PostgreSQL connection string (default: DATABASE_URL or {DEFAULT_DSN})",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Include 03-seed-data.sql when running migrations",
    )
    args = parser.parse_args()

    dsn = clean_dsn(args.dsn)
    print("Connecting to database...")
    with psycopg.connect(dsn) as conn:
        applied = apply_migrations(conn, include_seed=args.seed)
        print(f"Migrations complete. {len(applied)} new migration(s) applied.")


if __name__ == "__main__":
    main()
