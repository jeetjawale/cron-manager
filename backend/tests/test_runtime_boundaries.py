import importlib
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _reload_config():
    module = sys.modules.get("config")
    if module is None:
        import config as module  # type: ignore

        return module
    return importlib.reload(module)


def test_production_api_cannot_embed_scheduler(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/test")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("RUN_SCHEDULER", "true")
    monkeypatch.setenv("WORKER_MODE", "external")
    monkeypatch.setenv("SHELL_RUNNER", "docker")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("FRONTEND_URL", "https://cron.example.com")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("FIELD_ENCRYPT_KEY", "y" * 40)
    monkeypatch.setenv("ENFORCE_RUNTIME_GUARDS", "true")

    config = _reload_config()

    try:
        config.validate_runtime("api")
        assert False, "validate_runtime(api) should reject embedded scheduler startup"
    except RuntimeError as exc:
        assert "dedicated scheduler process" in str(exc)


def test_worker_mode_external_rejects_sync_job_runs(monkeypatch):
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("WORKER_MODE", "external")

    config = _reload_config()
    import services.execution_requests as execution_requests

    importlib.reload(execution_requests)

    assert execution_requests.can_run_job_directly_from_api() is False


def test_shell_jobs_use_runner_process(monkeypatch):
    import services.executor as executor

    calls = []

    def fake_runner(job, triggered_by, queue_id=None):
        calls.append((job["id"], triggered_by, queue_id))
        return {
            "job_id": job["id"],
            "started_at": "2026-01-01T00:00:00+00:00",
            "ended_at": "2026-01-01T00:00:01+00:00",
            "exit_code": 0,
            "stdout": "ok",
            "stderr": "",
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }

    monkeypatch.setattr(executor, "run_shell_via_runner", fake_runner)
    monkeypatch.setattr(executor, "emit_log", lambda *args, **kwargs: None)

    job = {"id": 42, "job_type": "shell", "retry_count": 0, "retry_delay": 1}
    result = executor.run_job(job, triggered_by="manual", queue_id=77)

    assert result["exit_code"] == 0
    assert calls == [(42, "manual", 77)]
