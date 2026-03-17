import sqlite3
from config import Config

def get_connection():
    conn = sqlite3.connect(Config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT NOT NULL UNIQUE,
            password   TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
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

        CREATE TABLE IF NOT EXISTS alerts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id     INTEGER REFERENCES jobs(id),
            type       TEXT,
            target     TEXT,
            on_fail    INTEGER DEFAULT 1,
            on_success INTEGER DEFAULT 0
        );
    """)

    # Safe migrations
    migrations = [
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
        "ALTER TABLE jobs ADD COLUMN notify_on_fail INTEGER DEFAULT 0",
        "ALTER TABLE jobs ADD COLUMN notify_on_recover INTEGER DEFAULT 0",
        "ALTER TABLE jobs ADD COLUMN last_status TEXT DEFAULT 'unknown'",
        "ALTER TABLE executions ADD COLUMN triggered_by TEXT DEFAULT 'scheduler'",
    ]
    for m in migrations:
        try: c.execute(m)
        except: pass

    conn.commit()
    conn.close()
    print("✅ Database initialized")