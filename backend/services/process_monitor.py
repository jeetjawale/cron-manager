import json
import os
import socket
import threading
import time
import uuid
from contextlib import suppress

from config import Config
from models.database import get_connection

_HEARTBEAT_THREADS = {}
_HEARTBEAT_LOCK = threading.Lock()


def _details_payload(details_provider=None):
    if not details_provider:
        return "{}"
    try:
        return json.dumps(details_provider() or {})
    except Exception:
        return "{}"


def upsert_heartbeat(process_type, process_id, details_provider=None):
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO process_heartbeats (process_type, process_id, hostname, pid, details, updated_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT (process_type, process_id)
            DO UPDATE SET
                hostname = EXCLUDED.hostname,
                pid = EXCLUDED.pid,
                details = EXCLUDED.details,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                process_type,
                process_id,
                socket.gethostname(),
                os.getpid(),
                _details_payload(details_provider),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def start_process_heartbeat(process_type, details_provider=None):
    with _HEARTBEAT_LOCK:
        if process_type in _HEARTBEAT_THREADS:
            return _HEARTBEAT_THREADS[process_type]

        process_id = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"

        def _run():
            while True:
                with suppress(Exception):
                    upsert_heartbeat(process_type, process_id, details_provider=details_provider)
                time.sleep(max(1, Config.PROCESS_HEARTBEAT_SECONDS))

        thread = threading.Thread(target=_run, daemon=True, name=f"{process_type}-heartbeat")
        thread.start()
        _HEARTBEAT_THREADS[process_type] = thread
        return thread
