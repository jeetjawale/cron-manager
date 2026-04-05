import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import models.database as database_module
from config import Config
from services.execution_runtime import emit_log, set_socketio, socket_rooms_for_job


class _FakeSocketIO:
    def __init__(self):
        self.emitted = []

    def emit(self, event, payload, to=None):
        self.emitted.append({"event": event, "payload": payload, "to": to})


def test_websocket_job_logs_target_only_authorized_rooms(api):
    Config.DATABASE_URL = os.environ["TEST_DATABASE_URL"]
    database_module._POSTGRES_POOL = None

    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    alice = api.register("alice", "Alice123!")
    assert alice.status_code == 201
    users = api.get("/api/auth/users", token=admin_token)
    assert users.status_code == 200
    alice_id = next(row["id"] for row in users.json() if row["username"] == "alice")

    created = api.post_json(
        "/api/jobs/",
        {
            "name": "Admin Socket Job",
            "command": "echo socket_visible_to_owner_only",
            "job_type": "shell",
            "cron_expr": "* * * * *",
            "enabled": 0,
            "env_vars": "{}",
            "tags": "[]",
            "retry_count": 0,
            "retry_delay": 1,
            "timeout_seconds": 10,
            "notify_on_fail": 0,
            "notify_on_recover": 0,
        },
        token=admin_token,
    )
    assert created.status_code == 201
    job_id = created.json()["id"]

    fake_socketio = _FakeSocketIO()
    set_socketio(fake_socketio)
    try:
        rooms = socket_rooms_for_job(job_id)
        assert "role:privileged" in rooms
        assert f"user:{alice_id}" not in rooms

        emit_log(job_id, {"type": "stdout", "data": "secret output"})

        assert fake_socketio.emitted
        assert all(item["event"] == "job_log" for item in fake_socketio.emitted)
        emitted_rooms = {item["to"] for item in fake_socketio.emitted}
        assert emitted_rooms == rooms
        assert f"user:{alice_id}" not in emitted_rooms
        assert all(item["payload"]["job_id"] == job_id for item in fake_socketio.emitted)
    finally:
        set_socketio(None)
