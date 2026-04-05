import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

import psycopg2
import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _require_env(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required")
    return value


def _base_env():
    database_url = _require_env("TEST_DATABASE_URL")
    shell_runner = os.getenv("PROD_TEST_SHELL_RUNNER", "local").strip().lower()
    if shell_runner not in {"local", "docker"}:
        raise RuntimeError("PROD_TEST_SHELL_RUNNER must be 'local' or 'docker'")

    enforce_guards = "true" if shell_runner == "docker" else "false"
    api_port = os.getenv("PROD_TEST_API_PORT", "5002")
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": database_url,
            "PORT": api_port,
            "DEBUG": "false",
            "WORKER_MODE": "external",
            "SCHEDULER_SYNC_SECONDS": os.getenv("SCHEDULER_SYNC_SECONDS", "5"),
            "SHELL_RUNNER": shell_runner,
            "ENFORCE_RUNTIME_GUARDS": enforce_guards,
            "ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK": "false",
            "UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED": "false",
            "RUN_SCHEDULER": "false",
            "COOKIE_SECURE": "false",
            "SKIP_SANDBOX_WARMUP": "true",
            "FRONTEND_URL": "http://localhost:4173",
            "JWT_SECRET_KEY": "example-prod-integration-jwt-secret",
            "FIELD_ENCRYPT_KEY": "example-prod-integration-field-key",
        }
    )
    return env


def _reset_database(database_url):
    conn = psycopg2.connect(database_url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    finally:
        conn.close()


def _run_migrations(env):
    subprocess.run(
        [str(BACKEND_DIR / "venv" / "bin" / "python"), "scripts/run_migrations.py"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
    )


def _start_process(name, cmd, env):
    log_path = Path(tempfile.gettempdir()) / f"cronmanager-{name}.log"
    handle = open(log_path, "w")
    proc = subprocess.Popen(
        cmd,
        cwd=BACKEND_DIR,
        env=env,
        stdout=handle,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )
    return {"name": name, "proc": proc, "handle": handle, "log_path": log_path}


def _stop_process(proc_info):
    proc = proc_info["proc"]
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
    finally:
        proc_info["handle"].close()


def _dump_logs(proc_info):
    try:
        text = Path(proc_info["log_path"]).read_text()
    except Exception:
        return f"[{proc_info['name']}] <log unavailable>"
    tail = "\n".join(text.strip().splitlines()[-40:])
    return f"[{proc_info['name']}] {proc_info['log_path']}\n{tail}"


def _wait_for(predicate, timeout, interval=0.5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(interval)
    return None


def _wait_for_api(base_url):
    def _check():
        try:
            resp = requests.get(f"{base_url}/api/health", timeout=1)
        except requests.RequestException:
            return None
        return resp if resp.status_code == 200 else None

    response = _wait_for(_check, timeout=20, interval=0.5)
    if not response:
        raise RuntimeError("Timed out waiting for API health")


def _wait_for_services(base_url):
    def _check():
        try:
            health = requests.get(f"{base_url}/api/health", timeout=2).json()
        except Exception:
            return None
        if (
            health["services"]["worker"] >= 1
            and health["services"]["scheduler"] >= 1
            and health["services"]["runner"] >= 1
        ):
            return health
        return None

    health = _wait_for(_check, timeout=20, interval=1)
    if not health:
        raise RuntimeError("Timed out waiting for worker/scheduler/runner heartbeats")
    return health


def _register_admin(base_url):
    resp = requests.post(
        f"{base_url}/api/auth/register",
        json={"username": "prod_admin", "password": "Admin123!"},
        timeout=10,
    )
    if resp.status_code != 201:
        raise RuntimeError(f"Admin registration failed: {resp.status_code} {resp.text}")
    body = resp.json()
    return body["token"]


def _auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def _create_job(base_url, token, payload):
    resp = requests.post(
        f"{base_url}/api/jobs/",
        json=payload,
        headers=_auth_headers(token),
        timeout=10,
    )
    if resp.status_code != 201:
        raise RuntimeError(f"Job creation failed: {resp.status_code} {resp.text}")
    return resp.json()["id"]


def _poll_executions(base_url, token, job_id, timeout=30):
    def _check():
        resp = requests.get(
            f"{base_url}/api/executions/job/{job_id}",
            headers=_auth_headers(token),
            timeout=5,
        )
        if resp.status_code == 200 and resp.json():
            return resp.json()
        return None

    return _wait_for(_check, timeout=timeout, interval=1)


def _build_shell_job(name, command, cron_expr, enabled):
    return {
        "name": name,
        "command": command,
        "job_type": "shell",
        "cron_expr": cron_expr,
        "enabled": enabled,
        "env_vars": "{}",
        "tags": "[]",
        "retry_count": 0,
        "retry_delay": 1,
        "timeout_seconds": 15,
        "notify_on_fail": 0,
        "notify_on_recover": 0,
    }


def main():
    env = _base_env()
    base_url = f"http://127.0.0.1:{env['PORT']}"
    _reset_database(env["DATABASE_URL"])
    _run_migrations(env)

    procs = []
    try:
        procs.append(
            _start_process(
                "api",
                [str(BACKEND_DIR / "venv" / "bin" / "python"), "app.py"],
                env,
            )
        )
        worker_env = env.copy()
        worker_env["RUN_SCHEDULER"] = "false"
        procs.append(
            _start_process(
                "worker",
                [str(BACKEND_DIR / "venv" / "bin" / "python"), "scripts/run_worker.py"],
                worker_env,
            )
        )
        runner_env = env.copy()
        runner_env["RUN_SCHEDULER"] = "false"
        procs.append(
            _start_process(
                "runner",
                [str(BACKEND_DIR / "venv" / "bin" / "python"), "scripts/run_runner.py"],
                runner_env,
            )
        )
        scheduler_env = env.copy()
        scheduler_env["RUN_SCHEDULER"] = "true"
        procs.append(
            _start_process(
                "scheduler",
                [str(BACKEND_DIR / "venv" / "bin" / "python"), "scripts/run_scheduler.py"],
                scheduler_env,
            )
        )

        _wait_for_api(base_url)
        _wait_for_services(base_url)
        token = _register_admin(base_url)

        manual_job_id = _create_job(
            base_url,
            token,
            _build_shell_job("Prod Manual", "echo manual-prod-check", "* * * * *", 0),
        )
        run_resp = requests.post(
            f"{base_url}/api/jobs/{manual_job_id}/run",
            json={},
            headers=_auth_headers(token),
            timeout=10,
        )
        if run_resp.status_code != 200:
            raise RuntimeError(f"Manual run request failed: {run_resp.status_code} {run_resp.text}")

        executions = _poll_executions(base_url, token, manual_job_id, timeout=30)
        if not executions or "manual-prod-check" not in executions[0]["stdout"]:
            raise RuntimeError("Manual execution did not complete through API + worker + runner")

        next_minute = datetime.now() + timedelta(minutes=1)
        cron_expr = f"{next_minute.minute} {next_minute.hour} {next_minute.day} {next_minute.month} *"
        scheduled_job_id = _create_job(
            base_url,
            token,
            _build_shell_job("Prod Scheduled", "echo scheduled-prod-check", cron_expr, 1),
        )

        scheduled = _poll_executions(base_url, token, scheduled_job_id, timeout=90)
        if not scheduled or "scheduled-prod-check" not in scheduled[0]["stdout"]:
            raise RuntimeError(
                "Scheduled execution did not complete through dedicated scheduler + worker + runner"
            )

        print(
            json.dumps(
                {
                    "status": "ok",
                    "manual_job_id": manual_job_id,
                    "scheduled_job_id": scheduled_job_id,
                    "shell_runner": env["SHELL_RUNNER"],
                }
            )
        )
    except Exception:
        for proc_info in procs:
            print(_dump_logs(proc_info), file=sys.stderr)
        raise
    finally:
        for proc_info in reversed(procs):
            _stop_process(proc_info)


if __name__ == "__main__":
    main()
