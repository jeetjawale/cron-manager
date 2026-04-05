import json
import subprocess
import threading as _thr
from contextlib import suppress

from models.database import get_connection

_ACTIVE_PROCS: dict = {}
_ACTIVE_LOCK = _thr.Lock()
_RUNNING_JOBS: set = set()
_RUNNING_LOCK = _thr.Lock()
_LOG_CONTEXT: dict = {}
_LOG_CONTEXT_LOCK = _thr.Lock()
_socketio = None


def _socket_rooms_for_user(user):
    rooms = set()
    if not user:
        return rooms
    role = (user.get("role") or "").strip().lower()
    if role in {"admin", "manager"}:
        rooms.add("role:privileged")
    user_id = user.get("id")
    if user_id:
        rooms.add(f"user:{user_id}")
    return rooms


def socket_rooms_for_job(job_id):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT j.user_id, u.role
            FROM jobs j
            LEFT JOIN users u ON u.id = j.user_id
            WHERE j.id=?
            """,
            (job_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return {"role:privileged"}
    return _socket_rooms_for_user(dict(row)) | {"role:privileged"}


def register_proc(job_id: int, proc, container_name=None) -> None:
    with _ACTIVE_LOCK:
        _ACTIVE_PROCS[job_id] = {
            "proc": proc,
            "container_name": container_name,
        }


def deregister_proc(job_id: int) -> None:
    with _ACTIVE_LOCK:
        _ACTIVE_PROCS.pop(job_id, None)


def is_job_running(job_id: int) -> bool:
    with _RUNNING_LOCK:
        return job_id in _RUNNING_JOBS


def mark_running(job_id: int) -> bool:
    with _RUNNING_LOCK:
        if job_id in _RUNNING_JOBS:
            return False
        _RUNNING_JOBS.add(job_id)
        return True


def mark_done(job_id: int) -> None:
    with _RUNNING_LOCK:
        _RUNNING_JOBS.discard(job_id)


def cancel_job(job_id: int) -> tuple:
    with _ACTIVE_LOCK:
        active = _ACTIVE_PROCS.get(job_id)
    if active is None:
        return False, "Job is not currently running"

    proc = active.get("proc")
    container_name = active.get("container_name")
    if container_name:
        with suppress(Exception):
            subprocess.run(
                ["docker", "rm", "-f", container_name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=10,
            )
    try:
        import os as _os
        import signal as _sig

        _os.killpg(_os.getpgid(proc.pid), _sig.SIGKILL)
    except Exception:
        with suppress(Exception):
            proc.kill()
    return True, ""


def set_socketio(sio):
    global _socketio
    _socketio = sio


def set_log_context(job_id, queue_id):
    with _LOG_CONTEXT_LOCK:
        _LOG_CONTEXT[job_id] = queue_id


def clear_log_context(job_id):
    with _LOG_CONTEXT_LOCK:
        _LOG_CONTEXT.pop(job_id, None)


def emit_log(job_id, data):
    with _LOG_CONTEXT_LOCK:
        queue_id = _LOG_CONTEXT.get(job_id)
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO execution_log_events (job_id, queue_id, event_type, payload)
            VALUES (?, ?, ?, ?)
            """,
            (
                job_id,
                queue_id,
                data.get("type", "info"),
                json.dumps(data),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    if _socketio:
        payload = {"job_id": job_id, "queue_id": queue_id, **data}
        for room in socket_rooms_for_job(job_id):
            _socketio.emit("job_log", payload, to=room)
