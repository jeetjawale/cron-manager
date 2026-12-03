import json
import os
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import models.database


def setup_test_env(monkeypatch, worker_mode="external"):
    test_db = os.environ.get("TEST_DATABASE_URL")
    if not test_db:
        pytest.skip("TEST_DATABASE_URL not set")

    os.environ["DATABASE_URL"] = test_db
    os.environ["FIELD_ENCRYPT_KEY"] = "test-encryption-key-must-be-long-enough-32-chars"
    os.environ["WORKER_MODE"] = worker_mode
    os.environ["SHELL_RUNNER"] = "local"

    # Update the existing Config class object in place
    from config import Config

    Config.DATABASE_URL = test_db
    Config.FIELD_ENCRYPT_KEY = os.environ["FIELD_ENCRYPT_KEY"]
    Config.WORKER_MODE = worker_mode
    Config.SHELL_RUNNER = "local"
    Config.DB_POOL_MIN = 1
    Config.DB_POOL_MAX = 10

    # Reset the pool in the database module
    if hasattr(models.database, "_POSTGRES_POOL") and models.database._POSTGRES_POOL:
        with suppress(Exception):
            models.database._POSTGRES_POOL.closeall()
    models.database._POSTGRES_POOL = None


@pytest.fixture
def runner_service(monkeypatch):
    setup_test_env(monkeypatch, worker_mode="external")

    stop_event = threading.Event()

    def _run():
        from services.execution_runner_queue import claim_next_runner_task
        from services.runner import _process_runner_task

        while not stop_event.is_set():
            try:
                task = claim_next_runner_task()
                if task:
                    _process_runner_task(task)
                else:
                    time.sleep(0.1)
            except Exception:
                time.sleep(0.5)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    yield
    stop_event.set()
    thread.join(timeout=2)


def test_full_worker_execution_flow(api, monkeypatch, runner_service):
    """
    Integration test for the full worker -> executor -> runner -> result flow.
    """
    from services.job_queue import enqueue_job
    from services.worker import start_worker

    admin = api.register("admin_int", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    job_payload = {
        "name": "Integration Test Job",
        "command": "echo INTEGRATION_SUCCESS",
        "job_type": "shell",
        "cron_expr": "* * * * *",
        "enabled": 1,
    }
    created = api.post_json("/api/jobs/", job_payload, token=token)
    assert created.status_code == 201
    job_id = created.json()["id"]

    queue_id = enqueue_job(job_id, triggered_by="integration_test")
    assert queue_id is not None

    start_worker(run_once=True)

    # Wait for completion if it was handled by background thread
    def check_status():
        conn = models.database.get_connection()
        try:
            row = conn.execute(
                "SELECT status FROM execution_queue WHERE id = ?", (queue_id,)
            ).fetchone()
            return (
                row["status"]
                if row and row["status"] in ("completed", "failed", "cancelled")
                else None
            )
        finally:
            conn.close()

    from conftest import wait_until

    status = wait_until(check_status, timeout=10)
    assert status == "completed"

    conn = models.database.get_connection()
    try:
        exec_row = conn.execute(
            "SELECT * FROM executions WHERE job_id = ? ORDER BY id DESC LIMIT 1", (job_id,)
        ).fetchone()
        assert exec_row is not None
        assert exec_row["exit_code"] == 0
        assert "INTEGRATION_SUCCESS" in exec_row["stdout"]
    finally:
        conn.close()


def test_pipeline_execution_flow_inline(api, monkeypatch):
    """
    Integration test for a pipeline run using INLINE worker for simplicity.
    """
    setup_test_env(monkeypatch, worker_mode="inline")
    from services.worker import start_worker

    admin = api.register("admin_pipe", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    job1 = api.post_json(
        "/api/jobs/",
        {
            "name": "Pipe Job 1",
            "command": "echo STEP1",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
        },
        token=token,
    ).json()

    job2 = api.post_json(
        "/api/jobs/",
        {
            "name": "Pipe Job 2",
            "command": "echo STEP2",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
        },
        token=token,
    ).json()

    pipeline = api.post_json(
        "/api/pipelines/",
        {
            "name": "Test Pipeline",
            "steps": [
                {"job_id": job1["id"], "stop_on_fail": True},
                {"job_id": job2["id"], "stop_on_fail": True},
            ],
        },
        token=token,
    )
    assert pipeline.status_code == 201
    pipeline_id = pipeline.json()["id"]

    run = api.post_json(f"/api/pipelines/{pipeline_id}/run", {}, token=token)
    assert run.status_code == 200
    queue_id = run.json()["queue_id"]

    # In inline mode, the pipeline may already be running in background via kick_worker_once
    start_worker(run_once=True)

    def check_status():
        conn = models.database.get_connection()
        try:
            row = conn.execute(
                "SELECT status FROM execution_queue WHERE id = ?", (queue_id,)
            ).fetchone()
            return (
                row["status"]
                if row and row["status"] in ("completed", "failed", "cancelled")
                else None
            )
        finally:
            conn.close()

    from conftest import wait_until

    status = wait_until(check_status, timeout=10)
    assert status == "completed"

    conn = models.database.get_connection()
    try:
        run_row = conn.execute(
            "SELECT id, status, step_results FROM pipeline_runs WHERE id = (SELECT pipeline_run_id FROM execution_queue WHERE id = ?)",
            (queue_id,),
        ).fetchone()
        assert run_row["status"] == "success"
        results = json.loads(run_row["step_results"])
        assert len(results) == 2
        assert "STEP1" in results[0]["stdout"]
        assert "STEP2" in results[1]["stdout"]
    finally:
        conn.close()
