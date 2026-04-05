import socket
import threading
import time

from config import Config
from models.database import get_connection


def kick_worker_once():
    if Config.WORKER_MODE != "inline":
        return
    if not Config.DEBUG and Config.ENFORCE_RUNTIME_GUARDS:
        raise RuntimeError("WORKER_MODE=inline is only supported when DEBUG=true")

    def _runner():
        from services.worker import start_worker

        start_worker(run_once=True)

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()


def run_worker_once_sync():
    if Config.WORKER_MODE != "inline":
        return
    if not Config.DEBUG and Config.ENFORCE_RUNTIME_GUARDS:
        raise RuntimeError("WORKER_MODE=inline is only supported when DEBUG=true")

    from services.worker import start_worker

    start_worker(run_once=True)


def enqueue_job(
    job_id,
    triggered_by,
    requested_by_user_id=None,
    conn=None,
    run_inline_sync=False,
):
    owns_connection = conn is None
    conn = conn or get_connection()
    queue_id = conn.execute(
        """
        INSERT INTO execution_queue (target_type, job_id, triggered_by, requested_by_user_id)
        VALUES ('job', ?, ?, ?)
        """,
        (job_id, triggered_by, requested_by_user_id),
    ).lastrowid
    if owns_connection:
        conn.commit()
        conn.close()
        if run_inline_sync and Config.WORKER_MODE == "inline":
            run_worker_once_sync()
        else:
            kick_worker_once()
    return queue_id


def enqueue_pipeline_run(pipeline_run_id, triggered_by, requested_by_user_id=None, conn=None):
    owns_connection = conn is None
    conn = conn or get_connection()
    queue_id = conn.execute(
        """
        INSERT INTO execution_queue (target_type, pipeline_run_id, triggered_by, requested_by_user_id)
        VALUES ('pipeline', ?, ?, ?)
        """,
        (pipeline_run_id, triggered_by, requested_by_user_id),
    ).lastrowid
    if owns_connection:
        conn.commit()
        conn.close()
        kick_worker_once()
    return queue_id


def claim_next_queue_item(worker_id=None):
    worker_id = worker_id or socket.gethostname()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            WITH next_item AS (
                SELECT id
                FROM execution_queue
                WHERE status = 'pending' AND cancel_requested = 0
                ORDER BY created_at ASC, id ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE execution_queue q
            SET status = 'running',
                worker_id = ?,
                started_at = CURRENT_TIMESTAMP
            FROM next_item
            WHERE q.id = next_item.id
            RETURNING q.*
            """,
            (worker_id,),
        ).fetchone()
        conn.commit()
        return dict(row) if row else None
    finally:
        conn.close()


def load_job_for_queue(queue_item_id):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT j.*
            FROM execution_queue q
            JOIN jobs j ON j.id = q.job_id
            WHERE q.id = ?
            """,
            (queue_item_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def load_pipeline_run_for_queue(queue_item_id):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                pr.*,
                p.user_id,
                p.name AS pipeline_name,
                p.steps
            FROM execution_queue q
            JOIN pipeline_runs pr ON pr.id = q.pipeline_run_id
            JOIN pipelines p ON p.id = pr.pipeline_id
            WHERE q.id = ?
            """,
            (queue_item_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def mark_queue_finished(queue_id, exit_code, error=None):
    status = "completed" if exit_code == 0 else "failed"
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE execution_queue
            SET status = ?, error = ?, finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, error, queue_id),
        )
        conn.commit()
    finally:
        conn.close()


def mark_queue_cancelled(queue_id, error="Cancelled"):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE execution_queue
            SET status = 'cancelled', error = ?, finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (error, queue_id),
        )
        conn.commit()
    finally:
        conn.close()


def mark_queue_missing_job(queue_id):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE execution_queue
            SET status = 'failed',
                error = 'Job no longer exists',
                finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (queue_id,),
        )
        conn.commit()
    finally:
        conn.close()


def mark_queue_failed(queue_id, error):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE execution_queue
            SET status = 'failed',
                error = ?,
                finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (error, queue_id),
        )
        conn.commit()
    finally:
        conn.close()


def request_job_cancel(job_id):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            UPDATE execution_queue
            SET cancel_requested = 1,
                status = CASE WHEN status = 'pending' THEN 'cancelled' ELSE status END,
                error = CASE WHEN status = 'pending' THEN 'Cancelled before execution' ELSE error END,
                finished_at = CASE WHEN status = 'pending' THEN CURRENT_TIMESTAMP ELSE finished_at END
            WHERE job_id = ? AND status IN ('pending', 'running')
            RETURNING id, status
            """,
            (job_id,),
        ).fetchall()
        conn.commit()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def request_pipeline_cancel(run_id):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            UPDATE execution_queue
            SET cancel_requested = 1,
                status = CASE WHEN status = 'pending' THEN 'cancelled' ELSE status END,
                error = CASE WHEN status = 'pending' THEN 'Cancelled before execution' ELSE error END,
                finished_at = CASE WHEN status = 'pending' THEN CURRENT_TIMESTAMP ELSE finished_at END
            WHERE pipeline_run_id = ? AND target_type = 'pipeline' AND status IN ('pending', 'running')
            RETURNING id, status
            """,
            (run_id,),
        ).fetchall()
        conn.commit()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def is_cancel_requested(queue_id):
    if not queue_id:
        return False
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT cancel_requested FROM execution_queue WHERE id = ?",
            (queue_id,),
        ).fetchone()
        return bool(row and row["cancel_requested"])
    finally:
        conn.close()


def run_worker_loop(run_once=False, poll_seconds=1.0, handler=None):
    while True:
        item = claim_next_queue_item()
        if not item:
            if run_once:
                return
            time.sleep(poll_seconds)
            continue
        if handler:
            handler(item)
        if run_once:
            return
