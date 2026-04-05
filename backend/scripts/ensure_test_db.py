import os
from urllib.parse import urlparse

import psycopg2
from psycopg2 import sql


def _maintenance_url(database_url: str):
    parsed = urlparse(database_url)
    db_name = parsed.path.lstrip("/")
    if not db_name:
        raise RuntimeError("TEST_DATABASE_URL must include a database name")
    maintenance_db = os.getenv("TEST_DB_MAINTENANCE_DB", "postgres")
    return parsed._replace(path=f"/{maintenance_db}").geturl(), db_name


def main():
    test_database_url = os.getenv("TEST_DATABASE_URL", "").strip()
    if not test_database_url:
        raise RuntimeError("TEST_DATABASE_URL is required")

    maintenance_url, database_name = _maintenance_url(test_database_url)
    conn = psycopg2.connect(maintenance_url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database_name,))
            exists = cur.fetchone() is not None
            if exists:
                print(f"Test database already exists: {database_name}")
                return
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
            print(f"Created test database: {database_name}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
