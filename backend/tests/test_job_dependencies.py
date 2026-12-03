import os
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import models.database
import services.worker as worker_module
from services.job_queue import enqueue_job


def setup_test_env(monkeypatch):
    test_db = os.environ.get("TEST_DATABASE_URL")
    if not test_db:
        pytest.skip("TEST_DATABASE_URL not set")

    os.environ["DATABASE_URL"] = test_db
    os.environ["FIELD_ENCRYPT_KEY"] = "test-encryption-key-must-be-long-enough-32-chars"
    from config import Config

    Config.DATABASE_URL = test_db
    Config.FIELD_ENCRYPT_KEY = os.environ["FIELD_ENCRYPT_KEY"]
    Config.WORKER_MODE = "inline"

    # Reset pool
    if hasattr(models.database, "_POSTGRES_POOL") and models.database._POSTGRES_POOL:
        models.database._POSTGRES_POOL.closeall()
    models.database._POSTGRES_POOL = None


def wait_for_status(queue_id, timeout=5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with models.database.get_connection() as conn:
            row = conn.execute(
                "SELECT status, error FROM execution_queue WHERE id = ?", (queue_id,)
            ).fetchone()
            if row and row["status"] in ("completed", "failed", "cancelled"):
                return row
        time.sleep(0.1)
    return None


def test_job_dependency_skips_on_parent_failure(api, monkeypatch):
    """If Job B depends on Job A, and Job A failed, Job B should be skipped."""
    setup_test_env(monkeypatch)

    admin = api.register("admin_dep_fail_mock", "Admin123!")
    token = admin.json()["token"]

    # 1. Create Parent Job (A) and manually set it to failed
    job_a = api.post_json(
        "/api/jobs/",
        {
            "name": "Parent Job A",
            "command": "exit 1",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
        },
        token=token,
    ).json()

    with models.database.get_connection() as conn:
        conn.execute("UPDATE jobs SET last_status = 'failed' WHERE id = ?", (job_a["id"],))
        conn.commit()

    # 2. Create Child Job (B) depending on A
    job_b = api.post_json(
        "/api/jobs/",
        {
            "name": "Child Job B",
            "command": "echo 'SHOULD_NOT_RUN'",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
            "depends_on": job_a["id"],
        },
        token=token,
    ).json()

    # 3. Mock run_job so we don't actually run anything
    mock_run = MagicMock(return_value={"exit_code": 0, "stdout": "Mocked", "stderr": ""})
    monkeypatch.setattr(worker_module, "run_job", mock_run)

    # 4. Enqueue Child Job B and run worker
    queue_id_b = enqueue_job(job_b["id"], triggered_by="test")
    worker_module.start_worker(run_once=True)

    # 5. Verify Job B was skipped
    row_q_b = wait_for_status(queue_id_b)
    assert row_q_b is not None
    assert row_q_b["status"] == "failed"
    assert "Dependency failed" in (row_q_b["error"] or "")

    # Verify run_job was NOT called for B
    assert mock_run.call_count == 0


def test_job_dependency_runs_on_parent_success(api, monkeypatch):
    """If Job B depends on Job A, and Job A succeeded, Job B should run."""
    setup_test_env(monkeypatch)

    admin = api.register("admin_dep_ok_mock", "Admin123!")
    token = admin.json()["token"]

    # 1. Create Parent Job (A) and manually set it to success
    job_a = api.post_json(
        "/api/jobs/",
        {
            "name": "Parent Job A Succeeded",
            "command": "echo 'A_OK'",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
        },
        token=token,
    ).json()

    with models.database.get_connection() as conn:
        conn.execute("UPDATE jobs SET last_status = 'success' WHERE id = ?", (job_a["id"],))
        conn.commit()

    # 2. Create Child Job (B) depending on A
    job_b = api.post_json(
        "/api/jobs/",
        {
            "name": "Child Job B Run",
            "command": "echo 'B_OK'",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 1,
            "depends_on": job_a["id"],
        },
        token=token,
    ).json()

    # 3. Mock run_job to simulate successful run of B
    mock_run = MagicMock(return_value={"exit_code": 0, "stdout": "B_OK", "stderr": ""})
    monkeypatch.setattr(worker_module, "run_job", mock_run)

    # 4. Enqueue Child Job B and run worker
    queue_id_b = enqueue_job(job_b["id"], triggered_by="test")
    worker_module.start_worker(run_once=True)

    # 5. Verify Job B ran
    row_q_b = wait_for_status(queue_id_b)
    assert row_q_b is not None
    assert row_q_b["status"] == "completed"

    # Verify run_job WAS called for B
    assert mock_run.call_count == 1
