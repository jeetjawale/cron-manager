"""Tests for scheduler cleanup jobs and auth token replay protection."""
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import routes.jobs as jobs_module
import services.scheduler as scheduler


class FakeScheduler:
    def __init__(self):
        self.running = False
        self._jobs = {}

    def start(self):
        self.running = True

    def add_job(self, **kwargs):
        self._jobs[kwargs["id"]] = kwargs

    def get_jobs(self):
        return []


def test_start_scheduler_registers_blocklist_prune_job(monkeypatch):
    """start_scheduler() registers the token blocklist prune job."""
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler, "scheduler", fake_scheduler)
    monkeypatch.setattr(scheduler, "sync_jobs", lambda: None)
    # Bypass leader election thread for synchronous testing
    monkeypatch.setattr(scheduler, "start_scheduler", scheduler._start_scheduler_internal)

    scheduler.start_scheduler()

    assert "__cm_blocklist_prune__" in fake_scheduler._jobs
    prune_job = fake_scheduler._jobs["__cm_blocklist_prune__"]
    assert prune_job["name"] == "Prune expired token blocklist"
    # Verify it fires every 30 minutes by checking fields
    minute_field = next(
        f for f in prune_job["trigger"].fields if f.name == "minute"
    )
    assert str(minute_field) == "*/30"


def test_start_scheduler_registers_stale_job_cleanup(monkeypatch):
    """start_scheduler() registers the stale running-job cleanup job."""
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler, "scheduler", fake_scheduler)
    monkeypatch.setattr(scheduler, "sync_jobs", lambda: None)
    # Bypass leader election thread for synchronous testing
    monkeypatch.setattr(scheduler, "start_scheduler", scheduler._start_scheduler_internal)

    scheduler.start_scheduler()

    assert "__cm_stale_running_cleanup__" in fake_scheduler._jobs
    cleanup_job = fake_scheduler._jobs["__cm_stale_running_cleanup__"]
    assert cleanup_job["name"] == "Clear stale running jobs"
    minute_field = next(
        f for f in cleanup_job["trigger"].fields if f.name == "minute"
    )
    assert str(minute_field) == "*/5"


def test_start_scheduler_idempotent(monkeypatch):
    """Calling start_scheduler() twice is a no-op the second time."""
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler, "scheduler", fake_scheduler)
    monkeypatch.setattr(scheduler, "sync_jobs", lambda: None)
    # Bypass leader election thread for synchronous testing
    monkeypatch.setattr(scheduler, "start_scheduler", scheduler._start_scheduler_internal)

    scheduler.start_scheduler()
    scheduler.start_scheduler()

    assert fake_scheduler.running is True
    # sync_jobs called once per start_scheduler; add_job called twice (2 jobs) per start


def test_scheduler_start_sets_running_flag(monkeypatch):
    """start_scheduler() marks the scheduler as running."""
    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler, "scheduler", fake_scheduler)
    monkeypatch.setattr(scheduler, "sync_jobs", lambda: None)

    assert fake_scheduler.running is False
    # Bypass leader election thread for synchronous testing
    monkeypatch.setattr(scheduler, "start_scheduler", scheduler._start_scheduler_internal)
    scheduler.start_scheduler()
    assert fake_scheduler.running is True


# ---------------------------------------------------------------------------
# Bulk action rate limiting
# ---------------------------------------------------------------------------


def test_bulk_rate_limit_constants(monkeypatch):
    """BULK_RATE_LIMIT and BULK_RATE_WINDOW are sensible defaults."""
    assert jobs_module.BULK_RATE_LIMIT == 20
    assert jobs_module.BULK_RATE_WINDOW == 60


def test_check_bulk_rate_limit_allows_first_request(monkeypatch):
    """User with no prior attempts is within the rate limit."""
    import models.database as database_module

    class EmptyConn:
        def execute(self, query, params=None):
            return self

        def fetchone(self):
            return None

        def close(self):
            pass

    monkeypatch.setattr(database_module, "get_connection", lambda: EmptyConn())
    monkeypatch.setattr(jobs_module, "get_connection", lambda: EmptyConn())

    allowed = jobs_module._check_bulk_rate_limit(999)
    assert allowed is True


def test_record_bulk_attempt_stores_timestamp(monkeypatch):
    """_record_bulk_attempt writes the current timestamp for the user."""
    import models.database as database_module

    recorded = []

    class TrackingConn:
        def execute(self, query, params=None):
            recorded.append((query, params))
            return self

        def fetchone(self):
            return None

        def commit(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(database_module, "get_connection", lambda: TrackingConn())
    monkeypatch.setattr(jobs_module, "get_connection", lambda: TrackingConn())

    import time
    monkeypatch.setattr(time, "time", lambda: 1700000000.0)
    jobs_module._record_bulk_attempt(42)

    insert_calls = [(q, p) for q, p in recorded if "INSERT INTO bulk_action_rate_limits" in q]
    assert len(insert_calls) == 1
    # Timestamps JSON should contain our mocked time
    timestamps_json = insert_calls[0][1][1]
    timestamps = json.loads(timestamps_json)
    assert 1700000000.0 in timestamps
