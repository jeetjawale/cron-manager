import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psycopg2
import pytest
import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
TEST_PORT = int(os.getenv("TEST_PORT", "5001"))
BASE_URL = f"http://127.0.0.1:{TEST_PORT}"
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "").strip()
TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN = os.getenv(
    "TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN", "example-test-bootstrap-token"
)


def _require_test_database_url():
    if not TEST_DATABASE_URL:
        raise RuntimeError("TEST_DATABASE_URL must be set for backend/tests")


def _reset_database():
    _require_test_database_url()
    conn = psycopg2.connect(TEST_DATABASE_URL)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    finally:
        conn.close()


def _run_migrations(env):
    subprocess.run(
        [sys.executable, "scripts/run_migrations.py"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
    )


def _wait_for_server():
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            response = requests.get(f"{BASE_URL}/api/health", timeout=0.5)
            if response.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.25)
    raise RuntimeError("Timed out waiting for backend test server")


@pytest.fixture()
def server_env():
    _require_test_database_url()
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": TEST_DATABASE_URL,
            "PORT": str(TEST_PORT),
            "DEBUG": "false",
            "ENFORCE_RUNTIME_GUARDS": "false",
            "PASSWORD_RESET_DEBUG_TOKENS": "true",
            "RUN_SCHEDULER": "false",
            "WORKER_MODE": "inline",
            "SHELL_RUNNER": "local",
            "ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK": "false",
            "JWT_SECRET_KEY": "example-test-jwt-secret",
            "FIELD_ENCRYPT_KEY": "example-test-field-key",
            "SSH_KEY_ROOT": "/tmp",
            "FRONTEND_URL": "http://localhost:5173",
            "INITIAL_ADMIN_BOOTSTRAP_TOKEN": TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN,
        }
    )
    return env


@pytest.fixture()
def server(server_env):
    _reset_database()
    _run_migrations(server_env)
    proc = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=BACKEND_DIR,
        env=server_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        preexec_fn=os.setsid,
    )
    try:
        _wait_for_server()
        yield {"base_url": BASE_URL}
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=5)


@pytest.fixture()
def api(server):
    class ApiClient:
        def __init__(self, base_url):
            self.base_url = base_url
            self.session = requests.Session()

        def request(self, method, path, token=None, api_key=None, **kwargs):
            headers = kwargs.pop("headers", {})
            if token:
                headers["Authorization"] = f"Bearer {token}"
            if api_key:
                headers["X-API-Key"] = api_key
            return self.session.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                timeout=10,
                **kwargs,
            )

        def post_json(self, path, payload, token=None, api_key=None):
            return self.request("POST", path, token=token, api_key=api_key, json=payload)

        def put_json(self, path, payload, token=None):
            return self.request("PUT", path, token=token, json=payload)

        def get(self, path, token=None, api_key=None):
            return self.request("GET", path, token=token, api_key=api_key)

        def delete(self, path, token=None):
            return self.request("DELETE", path, token=token)

        def register(self, username, password, invite_token=None, bootstrap_token=None):
            payload = {"username": username, "password": password}
            if invite_token:
                payload["invite_token"] = invite_token
            if bootstrap_token is None:
                bootstrap_token = TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN
            if bootstrap_token:
                payload["bootstrap_token"] = bootstrap_token
            return self.post_json("/api/auth/register", payload)

        def login(self, username, password):
            return self.post_json("/api/auth/login", {"username": username, "password": password})

    return ApiClient(server["base_url"])


def wait_until(predicate, timeout=10, interval=0.25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(interval)
    return None
