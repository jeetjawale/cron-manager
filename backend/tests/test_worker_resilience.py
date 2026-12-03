import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def test_worker_marks_failed_when_job_runner_raises(monkeypatch):
    import services.worker as worker

    recorded = {}

    monkeypatch.setattr(
        worker, "load_job_for_queue", lambda queue_id: {"id": 9, "job_type": "shell"}
    )
    monkeypatch.setattr(
        worker, "run_job", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("boom"))
    )
    monkeypatch.setattr(worker, "mark_queue_missing_job", lambda queue_id: None)
    monkeypatch.setattr(worker, "mark_queue_cancelled", lambda *args, **kwargs: None)
    monkeypatch.setattr(worker, "mark_queue_finished", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        worker,
        "mark_queue_failed",
        lambda queue_id, error: recorded.update({"queue_id": queue_id, "error": error}),
    )

    worker._process_job_item({"id": 17, "triggered_by": "scheduler"})

    assert recorded == {"queue_id": 17, "error": "boom"}


def test_pipeline_item_stops_when_run_can_no_longer_claim_step(monkeypatch):
    import services.worker as worker

    pipeline_run = {"id": 12, "steps": '[{"job_id": 3, "stop_on_fail": true}]'}
    queue_updates = []
    status_updates = []

    monkeypatch.setattr(worker, "load_pipeline_run_for_queue", lambda queue_id: pipeline_run)
    monkeypatch.setattr(worker, "is_cancel_requested", lambda queue_id: False)
    monkeypatch.setattr(worker, "_claim_pipeline_step", lambda run_id: False)
    monkeypatch.setattr(
        worker,
        "run_job",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("job should not run")),
    )
    monkeypatch.setattr(worker, "_update_pipeline_run", lambda *args, **kwargs: None)
    monkeypatch.setattr(worker, "mark_queue_missing_job", lambda queue_id: None)
    monkeypatch.setattr(worker, "mark_queue_failed", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        worker,
        "mark_queue_finished",
        lambda *args, **kwargs: queue_updates.append(("finished", args, kwargs)),
    )
    monkeypatch.setattr(
        worker,
        "mark_queue_cancelled",
        lambda *args, **kwargs: queue_updates.append(("cancelled", args, kwargs)),
    )
    monkeypatch.setattr(
        worker,
        "_set_pipeline_run_status",
        lambda run_id, status, ended=False: status_updates.append((run_id, status, ended)),
    )

    worker._process_pipeline_item({"id": 77, "target_type": "pipeline"})

    assert (12, "running", False) in status_updates
    assert (12, "cancelled", True) in status_updates
    assert queue_updates == [("cancelled", (77, "Cancelled"), {})]
