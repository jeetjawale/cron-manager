import logging
import sqlite3

from config import Config

log = logging.getLogger(__name__)


def get_connection():
    conn = sqlite3.connect(Config.DB_PATH)
    conn.row_factory = sqlite3.Row
    # WAL mode: readers don't block writers and vice versa.
    # Essential for concurrent API requests + background scheduler.
    conn.execute("PRAGMA journal_mode=WAL")
    # Wait up to 5 s instead of raising "database is locked" immediately.
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT NOT NULL UNIQUE,
            password   TEXT NOT NULL,
            role       TEXT DEFAULT 'user',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id           INTEGER REFERENCES users(id),
            name              TEXT NOT NULL,
            command           TEXT,
            job_type          TEXT DEFAULT 'shell',
            http_url          TEXT,
            http_method       TEXT DEFAULT 'GET',
            http_headers      TEXT DEFAULT '{}',
            http_body         TEXT DEFAULT '',
            ssh_host          TEXT,
            ssh_port          INTEGER DEFAULT 22,
            ssh_user          TEXT,
            ssh_password      TEXT,
            ssh_key_path      TEXT,
            cron_expr         TEXT NOT NULL,
            enabled           INTEGER DEFAULT 1,
            depends_on        INTEGER REFERENCES jobs(id),
            retry_count       INTEGER DEFAULT 0,
            retry_delay       INTEGER DEFAULT 60,
            timeout_seconds   INTEGER DEFAULT 0,
            webhook_secret    TEXT,
            env_vars          TEXT DEFAULT '{}',
            tags              TEXT DEFAULT '[]',
            notify_on_fail    INTEGER DEFAULT 0,
            notify_on_recover INTEGER DEFAULT 0,
            last_status       TEXT DEFAULT 'unknown',
            created_at        DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS executions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id       INTEGER REFERENCES jobs(id),
            started_at   DATETIME,
            ended_at     DATETIME,
            exit_code    INTEGER,
            stdout       TEXT,
            stderr       TEXT,
            cpu_used     REAL,
            mem_used     REAL,
            triggered_by TEXT DEFAULT 'scheduler'
        );

        CREATE TABLE IF NOT EXISTS pipelines (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER REFERENCES users(id),
            name       TEXT NOT NULL,
            steps      TEXT DEFAULT '[]',
            enabled    INTEGER DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            pipeline_id INTEGER REFERENCES pipelines(id),
            started_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            ended_at    DATETIME,
            status      TEXT DEFAULT 'running',
            step_results TEXT DEFAULT '[]'
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id     INTEGER REFERENCES jobs(id),
            type       TEXT,
            target     TEXT,
            on_fail    INTEGER DEFAULT 1,
            on_success INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS nodes (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER REFERENCES users(id),
            name         TEXT NOT NULL,
            host         TEXT NOT NULL,
            port         INTEGER DEFAULT 22,
            username     TEXT NOT NULL,
            password     TEXT,
            ssh_key_path TEXT,
            created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)

    migrations = [
        "ALTER TABLE jobs ADD COLUMN user_id INTEGER",
        "ALTER TABLE jobs ADD COLUMN job_type TEXT DEFAULT 'shell'",
        "ALTER TABLE jobs ADD COLUMN http_url TEXT",
        "ALTER TABLE jobs ADD COLUMN http_method TEXT DEFAULT 'GET'",
        "ALTER TABLE jobs ADD COLUMN http_headers TEXT DEFAULT '{}'",
        "ALTER TABLE jobs ADD COLUMN http_body TEXT DEFAULT ''",
        "ALTER TABLE jobs ADD COLUMN ssh_host TEXT",
        "ALTER TABLE jobs ADD COLUMN ssh_port INTEGER DEFAULT 22",
        "ALTER TABLE jobs ADD COLUMN ssh_user TEXT",
        "ALTER TABLE jobs ADD COLUMN ssh_password TEXT",
        "ALTER TABLE jobs ADD COLUMN ssh_key_path TEXT",
        "ALTER TABLE jobs ADD COLUMN timeout_seconds INTEGER DEFAULT 0",
        "ALTER TABLE jobs ADD COLUMN webhook_secret TEXT",
        "ALTER TABLE jobs ADD COLUMN env_vars TEXT DEFAULT '{}'",
        "ALTER TABLE jobs ADD COLUMN tags TEXT DEFAULT '[]'",
        "ALTER TABLE jobs ADD COLUMN notify_on_fail INTEGER DEFAULT 0",
        "ALTER TABLE jobs ADD COLUMN notify_on_recover INTEGER DEFAULT 0",
        "ALTER TABLE jobs ADD COLUMN last_status TEXT DEFAULT 'unknown'",
        "ALTER TABLE executions ADD COLUMN triggered_by TEXT DEFAULT 'scheduler'",
        "ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'user'",
        "ALTER TABLE users ADD COLUMN onboarded INTEGER DEFAULT 0",
        "ALTER TABLE jobs ADD COLUMN docker_container TEXT",
        "CREATE TABLE IF NOT EXISTS login_attempts (ip TEXT PRIMARY KEY, timestamps TEXT DEFAULT '[]')",
        "CREATE TABLE IF NOT EXISTS token_blocklist (jti TEXT PRIMARY KEY, expires_at INTEGER)",
        # Per-user notification contact details
        "ALTER TABLE users ADD COLUMN email TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN telegram_chat_id TEXT DEFAULT ''",
        "CREATE TABLE IF NOT EXISTS nodes (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER REFERENCES users(id), name TEXT NOT NULL, host TEXT NOT NULL, port INTEGER DEFAULT 22, username TEXT NOT NULL, password TEXT, ssh_key_path TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)",
        "ALTER TABLE jobs ADD COLUMN node_id INTEGER REFERENCES nodes(id)",
    ]
    for m in migrations:
        try:
            c.execute(m)
        except Exception:
            pass

    conn.commit()
    conn.close()
    log.info("Database initialized")
