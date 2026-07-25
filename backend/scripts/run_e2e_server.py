import os
import sys
from pathlib import Path

import psycopg2

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _configure_env():
    test_database_url = os.getenv("TEST_DATABASE_URL", "").strip()
    if not test_database_url:
        raise RuntimeError("TEST_DATABASE_URL is required for browser e2e tests")

    os.environ.setdefault("DATABASE_URL", test_database_url)
    os.environ.setdefault("PORT", os.getenv("E2E_BACKEND_PORT", "5001"))
    os.environ.setdefault("DEBUG", "false")
    os.environ.setdefault("ENFORCE_RUNTIME_GUARDS", "false")
    os.environ.setdefault("PASSWORD_RESET_DEBUG_TOKENS", "true")
    os.environ.setdefault("RUN_SCHEDULER", "false")
    os.environ.setdefault("WORKER_MODE", "inline")
    os.environ.setdefault("SHELL_RUNNER", "local")
    os.environ.setdefault("SKIP_SANDBOX_WARMUP", "true")
    os.environ.setdefault("JWT_SECRET_KEY", "example-e2e-jwt-secret")
    os.environ.setdefault(
        "INITIAL_ADMIN_BOOTSTRAP_TOKEN",
        os.getenv("TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN", "example-test-bootstrap-token"),
    )
    os.environ.setdefault(
        "FIELD_ENCRYPT_KEY",
        "example-e2e-field-key",
    )
    os.environ.setdefault(
        "FRONTEND_URL",
        os.getenv("E2E_FRONTEND_URL", "http://127.0.0.1:4173"),
    )


def _reset_database():
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    finally:
        conn.close()


def main():
    _configure_env()

    from models.database import run_migrations

    _reset_database()
    run_migrations()

    from app import app, socketio
    from config import Config

    socketio.run(
        app,
        debug=False,
        port=Config.PORT,
        allow_unsafe_werkzeug=True,
    )


if __name__ == "__main__":
    main()
