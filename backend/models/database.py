import logging
import re
from contextlib import contextmanager, suppress
from pathlib import Path

from config import Config

log = logging.getLogger(__name__)

try:
    from psycopg2.pool import ThreadedConnectionPool as ConnectionPool
except Exception:  # pragma: no cover - dependency failure is surfaced at runtime
    ConnectionPool = None


_POSTGRES_POOL = None
_MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"
_TABLES_WITH_ID = {
    "users",
    "jobs",
    "executions",
    "pipelines",
    "pipeline_runs",
    "alerts",
    "nodes",
    "refresh_tokens",
    "audit_logs",
    "execution_queue",
    "invites",
    "api_keys",
    "password_reset_tokens",
    "execution_log_events",
    "runner_tasks",
    "ssh_credentials",
}


class DBRow:
    def __init__(self, columns, values):
        self._columns = list(columns)
        self._values = list(values)
        self._mapping = dict(zip(self._columns, self._values))

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return self._mapping[key]

    def __iter__(self):
        return iter(self._mapping)

    def __len__(self):
        return len(self._mapping)

    def get(self, key, default=None):
        return self._mapping.get(key, default)

    def keys(self):
        return self._mapping.keys()

    def values(self):
        return self._mapping.values()

    def items(self):
        return self._mapping.items()

    def __repr__(self):
        return repr(self._mapping)


class CursorWrapper:
    def __init__(self, cursor):
        self._cursor = cursor
        self.lastrowid = getattr(cursor, "lastrowid", None)

    def execute(self, query, params=None):
        query, params, returning_id = _prepare_query(query, params)
        self._cursor.execute(query, params)
        if returning_id:
            inserted = self._cursor.fetchone()
            self.lastrowid = inserted[0] if inserted else None
        else:
            self.lastrowid = getattr(self._cursor, "lastrowid", None)
        return self

    def fetchone(self):
        row = self._cursor.fetchone()
        return _convert_row(self._cursor, row)

    def fetchall(self):
        return [_convert_row(self._cursor, row) for row in self._cursor.fetchall()]

    def executescript(self, script):
        self._cursor.execute(script)
        return self

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class ConnectionWrapper:
    def __init__(self, conn, from_pool=False):
        self._conn = conn
        self._from_pool = from_pool

    def cursor(self):
        return CursorWrapper(self._conn.cursor())

    def execute(self, query, params=None):
        return self.cursor().execute(query, params)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        if self._from_pool:
            with suppress(Exception):
                self._conn.rollback()
            _get_postgres_pool().putconn(self._conn)
            return
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            with suppress(Exception):
                self.rollback()
        self.close()


def _get_postgres_pool():
    global _POSTGRES_POOL
    if _POSTGRES_POOL is None:
        if not Config.DATABASE_URL:
            raise RuntimeError("DATABASE_URL must be set. SQLite is no longer supported.")
        if ConnectionPool is None:
            raise RuntimeError(
                "psycopg2 is required for PostgreSQL support. Install backend requirements."
            )
        _POSTGRES_POOL = ConnectionPool(
            Config.DB_POOL_MIN,
            Config.DB_POOL_MAX,
            Config.DATABASE_URL,
        )
    return _POSTGRES_POOL


def _convert_row(cursor, row):
    if row is None:
        return None
    columns = [desc[0] for desc in cursor.description or []]
    return DBRow(columns, row)


def _rewrite_named_params(query):
    return re.sub(r":([a-zA-Z_][a-zA-Z0-9_]*)", r"%(\1)s", query)


def _rewrite_positional_params(query: str) -> str:
    if "?" not in query:
        return query

    result = []
    in_single = False
    in_double = False
    i = 0
    n = len(query)

    while i < n:
        ch = query[i]

        if ch == "'" and not in_double:
            if in_single and i + 1 < n and query[i + 1] == "'":
                result.append("''")
                i += 2
                continue
            in_single = not in_single
            result.append(ch)
            i += 1
            continue

        if ch == '"' and not in_single:
            if in_double and i + 1 < n and query[i + 1] == '"':
                result.append('""')
                i += 2
                continue
            in_double = not in_double
            result.append(ch)
            i += 1
            continue

        if ch == "?" and not in_single and not in_double:
            result.append("%s")
            i += 1
            continue

        result.append(ch)
        i += 1

    return "".join(result)


def _prepare_query(query, params):
    returning_id = False
    if isinstance(params, dict):
        query = _rewrite_named_params(query)
    else:
        query = _rewrite_positional_params(query)
        if params is None:
            params = ()

    match = re.match(r"^\s*INSERT\s+INTO\s+([a-zA-Z_][a-zA-Z0-9_]*)\b", query, re.I)
    if match and "RETURNING" not in query.upper():
        table_name = match.group(1).lower()
        if table_name in _TABLES_WITH_ID:
            query = f"{query.rstrip().rstrip(';')} RETURNING id"
            returning_id = True

    return query, params, returning_id


def get_connection():
    conn = _get_postgres_pool().getconn()
    with suppress(Exception):
        cursor = conn.cursor()
        cursor.execute("SET TIME ZONE 'UTC'")
        cursor.close()
    return ConnectionWrapper(conn, from_pool=True)


@contextmanager
def connection_context():
    """Context manager for database connections with guaranteed cleanup.

    Usage:
        with connection_context() as conn:
            row = conn.execute("SELECT ...").fetchone()

    Ensures connection is always returned to pool, even on exceptions.
    Automatically rolls back uncommitted transactions on exit.
    """
    conn = get_connection()
    try:
        yield conn
    except Exception:
        with suppress(Exception):
            conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_migrations_table(conn):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            name TEXT PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def _applied_migrations(conn):
    rows = conn.execute("SELECT name FROM schema_migrations ORDER BY name").fetchall()
    return {row["name"] for row in rows}


def _migration_files():
    if not _MIGRATIONS_DIR.exists():
        return []
    return sorted(path for path in _MIGRATIONS_DIR.glob("*.sql") if path.is_file())


def run_migrations():
    conn = get_connection()
    try:
        _ensure_migrations_table(conn)
        applied = _applied_migrations(conn)

        for path in _migration_files():
            if path.name in applied:
                continue
            sql = path.read_text(encoding="utf-8")
            cursor = conn.cursor()
            cursor.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations (name) VALUES (?)",
                (path.name,),
            )
            conn.commit()
            log.info("Applied migration %s", path.name)
    finally:
        conn.close()


def init_db():
    run_migrations()
    log.info("Database initialized")
