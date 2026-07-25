import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import services.job_queue as job_queue
import services.scheduler as scheduler


def test_enqueue_job_runs_inline_worker_synchronously_when_requested(monkeypatch):
    events = []

    class FakeCursor:
        lastrowid = 17

    class FakeConn:
        def execute(self, query, params):
            events.append(("execute", query, params))
            return FakeCursor()

        def commit(self):
            events.append(("commit",))

        def close(self):
            events.append(("close",))

    monkeypatch.setattr(job_queue.Config, "WORKER_MODE", "inline", raising=False)
    monkeypatch.setattr(job_queue.Config, "DEBUG", True, raising=False)
    monkeypatch.setattr(job_queue, "get_connection", lambda: FakeConn())
    monkeypatch.setattr(job_queue, "kick_worker_once", lambda: events.append(("async",)))
    monkeypatch.setattr(job_queue, "run_worker_once_sync", lambda: events.append(("sync",)))

    queue_id = job_queue.enqueue_job(9, "scheduler", run_inline_sync=True)

    assert queue_id == 17
    assert ("sync",) in events
    assert ("async",) not in events


def test_scheduler_registers_inline_sync_enqueue(monkeypatch):
    recorded = {}

    class FakeScheduler:
        def add_job(self, **kwargs):
            recorded.update(kwargs)

    monkeypatch.setattr(scheduler, "scheduler", FakeScheduler())
    monkeypatch.setattr(scheduler, "is_scheduler_running", lambda: True)

    scheduler.schedule_job(
        {
            "id": 12,
            "name": "Hello World",
            "cron_expr": "* * * * *",
        }
    )

    assert recorded["kwargs"]["run_inline_sync"] is True
    assert recorded["args"] == [12, "scheduler"]
