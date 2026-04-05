import json
import socket
import time

from config import Config
from models.database import get_connection


def enqueue_runner_task(job_id, triggered_by, queue_id=None, conn=None):
    owns_connection = conn is None
    conn = conn or get_connection()
    task_id = conn.execute(
        """
        INSERT INTO runner_tasks (job_id, queue_id, triggered_by)
        VALUES (?, ?, ?)
        """,
        (job_id, queue_id, triggered_by),
    ).lastrowid
    if owns_connection:
        conn.commit()
        conn.close()
    return task_id


def claim_next_runner_task(runner_id=None):
    runner_id = runner_id or socket.gethostname()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            WITH next_item AS (
                SELECT id
                FROM runner_tasks
                WHERE status = 'pending'
                ORDER BY created_at ASC, id ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE runner_tasks t
            SET status = 'running',
                runner_id = ?,
                started_at = CURRENT_TIMESTAMP
            FROM next_item
            WHERE t.id = next_item.id
            RETURNING t.*
            """,
            (runner_id,),
        ).fetchone()
        conn.commit()
        return dict(row) if row else None
    finally:
        conn.close()


def load_runner_job(task_id):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT j.*, rt.id AS runner_task_id, rt.queue_id, rt.triggered_by
            FROM runner_tasks rt
            JOIN jobs j ON j.id = rt.job_id
            WHERE rt.id = ?
            """,
            (task_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def mark_runner_task_finished(task_id, result):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE runner_tasks
            SET status = 'completed',
                result_payload = ?,
                error = NULL,
                finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (json.dumps(result), task_id),
        )
        conn.commit()
    finally:
        conn.close()


def mark_runner_task_failed(task_id, error, result=None):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE runner_tasks
            SET status = 'failed',
                result_payload = ?,
                error = ?,
                finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (json.dumps(result) if result else None, error, task_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_runner_task(task_id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM runner_tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def wait_for_runner_task(task_id, timeout_seconds, poll_seconds=0.25):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        row = get_runner_task(task_id)
        if row and row.get("status") in {"completed", "failed"}:
            return row
        time.sleep(poll_seconds)
    return get_runner_task(task_id)


def run_runner_loop(run_once=False, poll_seconds=1.0, handler=None):
    while True:
        item = claim_next_runner_task()
        if not item:
            if run_once:
                return
            time.sleep(poll_seconds)
            continue
        if handler:
            handler(item)
        if run_once:
            return
