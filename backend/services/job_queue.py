import logging
import socket
import threading
import time

from config import Config
from models.database import get_connection

log = logging.getLogger(__name__)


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
    delay_seconds=0,
):
    owns_connection = conn is None
    conn = conn or get_connection()
    if delay_seconds and delay_seconds > 0:
        query = """
            INSERT INTO execution_queue (target_type, job_id, triggered_by, requested_by_user_id, created_at)
            VALUES ('job', ?, ?, ?, CURRENT_TIMESTAMP + (? * INTERVAL '1 second'))
        """
        params = (job_id, triggered_by, requested_by_user_id, delay_seconds)
    else:
        query = """
            INSERT INTO execution_queue (target_type, job_id, triggered_by, requested_by_user_id)
            VALUES ('job', ?, ?, ?)
        """
        params = (job_id, triggered_by, requested_by_user_id)

    queue_id = conn.execute(query, params).lastrowid
    if owns_connection:
        conn.commit()
        conn.close()
        if not delay_seconds:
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
                WHERE status = 'pending' AND cancel_requested = 0 AND created_at <= CURRENT_TIMESTAMP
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


def check_queue_backlog():
    """Get metrics about current queue backlog."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE status = 'pending') AS pending,
                EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MIN(created_at) FILTER (WHERE status = 'pending'))) AS oldest_pending_seconds
            FROM execution_queue
            WHERE status = 'pending'
            """
        ).fetchone()
        return {
            "pending": row["pending"] or 0,
            "oldest_pending_seconds": int(row["oldest_pending_seconds"] or 0),
        }
    finally:
        conn.close()


def run_worker_loop(run_once=False, poll_seconds=1.0, handler=None):
    if run_once:
        item = claim_next_queue_item()
        if item and handler:
            handler(item)
        return

    # For continuous loop, use LISTEN if possible
    conn = get_connection()
    try:
        conn.set_isolation_level(0) # Autocommit mode for LISTEN
        cur = conn.cursor()
        cur.execute("LISTEN execution_queue_new_item")
        log.info("Worker listening for PostgreSQL notifications on 'execution_queue_new_item'")
        
        import select
        
        while True:
            # First try to claim any existing items (drain the queue)
            item = claim_next_queue_item()
            if item:
                if handler:
                    handler(item)
                continue
            
            # If no items, wait for notification or timeout
            if select.select([conn], [], [], poll_seconds) == ([], [], []):
                # Timeout occurred, just continue and poll once just in case
                pass
            else:
                conn.poll()
                while conn.notifies:
                    conn.notifies.pop(0)
                    # We got a notification, continue loop to claim item
    except Exception as e:
        log.error("Worker notification loop failed: %s. Falling back to polling.", e)
        # Fallback to simple polling if LISTEN fails
        while True:
            item = claim_next_queue_item()
            if not item:
                time.sleep(poll_seconds)
                continue
            if handler:
                handler(item)
    finally:
        conn.close()
