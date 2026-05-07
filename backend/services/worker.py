import json
import logging

from config import Config
from models.database import get_connection

from services.executor import run_job
from services.job_queue import (
    is_cancel_requested,
    load_job_for_queue,
    load_pipeline_run_for_queue,
    mark_queue_cancelled,
    mark_queue_failed,
    mark_queue_finished,
    mark_queue_missing_job,
    run_worker_loop,
)

log = logging.getLogger(__name__)


def _process_job_item(item):
    queue_id = item["id"]
    try:
        payload = load_job_for_queue(queue_id)
        if not payload:
            mark_queue_missing_job(queue_id)
            return

        if item.get("cancel_requested"):
            mark_queue_cancelled(queue_id)
            return

        # ── Dependency Check ──────────────────────────────────────────────────
        depends_on = payload.get("depends_on")
        if depends_on:
            with get_connection() as conn:
                parent = conn.execute(
                    "SELECT name, last_status FROM jobs WHERE id = ?", (depends_on,)
                ).fetchone()
            
            if not parent:
                mark_queue_failed(queue_id, f"Dependency job {depends_on} not found")
                return
            
            if parent["last_status"] != "success":
                msg = f"Dependency failed: parent job '{parent['name']}' status is '{parent['last_status']}'"
                log.info("Queue item %s: %s", queue_id, msg)
                mark_queue_finished(queue_id, -5, msg)
                return
        # ──────────────────────────────────────────────────────────────────────

        result = run_job(payload, triggered_by=item["triggered_by"], queue_id=queue_id)

        if result["exit_code"] == -4:
            mark_queue_cancelled(queue_id, result.get("stderr") or "Cancelled")
        else:
            mark_queue_finished(queue_id, result["exit_code"], result.get("stderr"))
    except Exception as exc:
        log.exception("Queue item %s failed unexpectedly", queue_id)
        mark_queue_failed(queue_id, str(exc))


def _update_pipeline_run(run_id, **fields):
    if not fields:
        return
    conn = get_connection()
    try:
        assignments = ", ".join(f"{key}=:{key}" for key in fields)
        fields["id"] = run_id
        conn.execute(f"UPDATE pipeline_runs SET {assignments} WHERE id=:id", fields)
        conn.commit()
    finally:
        conn.close()


def _set_pipeline_run_status(run_id, status, ended=False):
    conn = get_connection()
    try:
        if ended:
            conn.execute(
                "UPDATE pipeline_runs SET status=?, ended_at=CURRENT_TIMESTAMP WHERE id=?",
                (status, run_id),
            )
        else:
            conn.execute("UPDATE pipeline_runs SET status=? WHERE id=?", (status, run_id))
        conn.commit()
    finally:
        conn.close()


def _claim_pipeline_step(run_id):
    """Atomically confirm the pipeline run is still active before starting a step."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            UPDATE pipeline_runs
            SET status = 'running'
            WHERE id = ? AND status = 'running'
            RETURNING id
            """,
            (run_id,),
        ).fetchone()
        conn.commit()
        return bool(row)
    finally:
        conn.close()


def _process_pipeline_item(item):
    queue_id = item["id"]
    try:
        pipeline_run = load_pipeline_run_for_queue(queue_id)
        if not pipeline_run:
            mark_queue_missing_job(queue_id)
            return

        if item.get("cancel_requested"):
            _set_pipeline_run_status(pipeline_run["id"], "cancelled", ended=True)
            mark_queue_cancelled(queue_id)
            return

        _set_pipeline_run_status(pipeline_run["id"], "running")
        steps = json.loads(pipeline_run.get("steps") or "[]")
        step_results = []
        status = "success"

        for step in steps:
            if is_cancel_requested(queue_id) or not _claim_pipeline_step(pipeline_run["id"]):
                status = "cancelled"
                break

            job_id = step.get("job_id")
            # BUG-007 fix: Use context manager for guaranteed connection cleanup
            try:
                with get_connection() as conn:
                    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            except Exception as e:
                log.error("Failed to load job %s for pipeline: %s", job_id, e)
                job = None

            if not job:
                step_results.append(
                    {
                        "job_id": job_id,
                        "exit_code": -1,
                        "error": "Job not found",
                        "skipped": False,
                    }
                )
                status = "failed"
                break

            result = run_job(dict(job), triggered_by="pipeline", queue_id=queue_id)
            step_results.append(
                {
                    "job_id": job_id,
                    "job_name": job["name"],
                    "exit_code": result["exit_code"],
                    "stdout": result["stdout"][:500],
                    "stderr": result["stderr"][:200],
                }
            )

            _update_pipeline_run(
                pipeline_run["id"],
                step_results=json.dumps(step_results),
            )

            if result["exit_code"] == -4:
                status = "cancelled"
                break
            if result["exit_code"] != 0:
                status = "failed"
                if step.get("stop_on_fail", True):
                    break

        _update_pipeline_run(pipeline_run["id"], step_results=json.dumps(step_results))
        _set_pipeline_run_status(pipeline_run["id"], status, ended=True)

        if status == "cancelled":
            mark_queue_cancelled(queue_id, "Cancelled")
        else:
            mark_queue_finished(
                queue_id, 0 if status == "success" else 1, status if status != "success" else None
            )
    except Exception as exc:
        log.exception("Pipeline queue item %s failed unexpectedly", queue_id)
        if 'pipeline_run' in locals() and pipeline_run:
            _set_pipeline_run_status(pipeline_run["id"], "failed", ended=True)
        mark_queue_failed(queue_id, str(exc))


def _process_queue_item(item):
    if item.get("target_type") == "pipeline":
        _process_pipeline_item(item)
        return
    _process_job_item(item)


def start_worker(run_once=False):
    log.info("Worker started")
    run_worker_loop(
        run_once=run_once,
        poll_seconds=Config.WORKER_POLL_SECONDS,
        handler=_process_queue_item,
    )
