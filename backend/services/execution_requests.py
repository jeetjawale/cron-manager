import time

from config import Config
from models.database import get_connection

from services.executor import run_job
from services.job_queue import enqueue_job


def can_run_job_directly_from_api():
    return Config.DEBUG and Config.WORKER_MODE == "inline"


def request_job_run(job, actor, wait=False):
    if wait:
        if can_run_job_directly_from_api():
            return {
                "mode": "sync",
                "result": run_job(job, triggered_by="manual"),
            }

        queue_id = enqueue_job(job["id"], "manual", requested_by_user_id=actor["id"])
        timeout = min(int(job.get("timeout_seconds") or 30), 30)
        deadline = time.time() + timeout

        while time.time() < deadline:
            conn = get_connection()
            try:
                q_row = conn.execute(
                    "SELECT status, error FROM execution_queue WHERE id=?", (queue_id,)
                ).fetchone()
                if q_row and q_row["status"] in ("completed", "failed", "cancelled"):
                    exec_row = conn.execute(
                        """
                        SELECT * FROM executions
                        WHERE job_id=?
                        ORDER BY id DESC LIMIT 1
                        """,
                        (job["id"],),
                    ).fetchone()
                    if exec_row:
                        return {"mode": "sync", "result": dict(exec_row)}
                    return {
                        "mode": "sync",
                        "result": {
                            "job_id": job["id"],
                            "exit_code": 0 if q_row["status"] == "completed" else 1,
                            "stdout": "",
                            "stderr": q_row["error"] or "",
                            "triggered_by": "manual",
                        },
                    }
            finally:
                conn.close()
            time.sleep(0.2)

        return {
            "mode": "sync",
            "result": {
                "job_id": job["id"],
                "exit_code": -9,
                "stdout": "",
                "stderr": f"Timed out waiting for test execution ({timeout}s)",
                "triggered_by": "manual",
            },
        }

    queue_id = enqueue_job(job["id"], "manual", requested_by_user_id=actor["id"])
    return {
        "mode": "async",
        "queue_id": queue_id,
    }
