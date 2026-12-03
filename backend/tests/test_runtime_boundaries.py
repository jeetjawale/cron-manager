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


def test_field_encrypt_key_enforced_in_debug(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/test")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("FIELD_ENCRYPT_KEY", "")
    monkeypatch.setenv("ENFORCE_RUNTIME_GUARDS", "true")

    config = _reload_config()

    try:
        config.validate_runtime("api")
        assert False, "validate_runtime should require FIELD_ENCRYPT_KEY even in DEBUG mode"
    except RuntimeError as exc:
        assert "FIELD_ENCRYPT_KEY is required" in str(exc)


def test_worker_mode_external_rejects_sync_job_runs(monkeypatch):
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("WORKER_MODE", "external")

    _reload_config()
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
    monkeypatch.setattr(executor, "_mark_running", lambda job_id: True)
    monkeypatch.setattr(executor, "_mark_done", lambda job_id: None)

    job = {"id": 42, "job_type": "shell", "retry_count": 0, "retry_delay": 1}
    result = executor.run_job(job, triggered_by="manual", queue_id=77)

    assert result["exit_code"] == 0
    assert calls == [(42, "manual", 77)]


def test_local_shell_blocks_complex_shell_syntax(monkeypatch):
    import services.execution_runners as execution_runners

    saved = []
    logs = []

    monkeypatch.setattr(execution_runners.Config, "SHELL_RUNNER", "local")
    monkeypatch.setattr(
        execution_runners, "save_and_notify", lambda job, result: saved.append(result)
    )
    monkeypatch.setattr(
        execution_runners, "emit_log", lambda job_id, data: logs.append((job_id, data))
    )
    monkeypatch.setattr(
        execution_runners,
        "run_monitored_subprocess",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("subprocess should not run")),
    )

    result = execution_runners.run_shell(
        {"id": 11, "command": "echo safe && whoami", "timeout_seconds": 5},
        triggered_by="manual",
    )

    assert result["exit_code"] == -2
    assert "Docker sandbox runner" in result["stderr"]
    assert saved and saved[0]["exit_code"] == -2
    assert any("Command blocked" in entry["data"] for _, entry in logs if entry["type"] == "stderr")


def test_local_shell_expands_environment_references_without_shell(monkeypatch):
    import services.execution_runners as execution_runners

    calls = []
    monkeypatch.setenv("TEST_VAR", "injected")
    monkeypatch.setenv("SECOND_VAR", "done")

    monkeypatch.setattr(
        execution_runners,
        "run_monitored_subprocess",
        lambda job_id, popen_args, **kwargs: (
            calls.append((job_id, popen_args, kwargs))
            or {
                "stdout": "ok\n",
                "stderr": "",
                "exit_code": 0,
                "cpu_used": 0,
                "mem_used": 0,
                "timed_out": False,
                "cancelled": False,
            }
        ),
    )
    monkeypatch.setattr(execution_runners, "emit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(execution_runners, "save_and_notify", lambda *args, **kwargs: None)

    execution_runners._run_shell_locally(
        {
            "id": 12,
            "command": "echo val_is_$TEST_VAR ${SECOND_VAR}",
            "env_vars": "{}",
            "timeout_seconds": 5,
        },
        triggered_by="manual",
        persist_result=False,
    )

    assert calls
    assert calls[0][1] == ["echo", "val_is_injected", "done"]


def test_local_shell_keeps_single_quoted_and_escaped_dollar_literals(monkeypatch):
    import services.execution_runners as execution_runners

    calls = []
    monkeypatch.setenv("TEST_VAR", "injected")

    monkeypatch.setattr(
        execution_runners,
        "run_monitored_subprocess",
        lambda job_id, popen_args, **kwargs: (
            calls.append((job_id, popen_args, kwargs))
            or {
                "stdout": "ok\n",
                "stderr": "",
                "exit_code": 0,
                "cpu_used": 0,
                "mem_used": 0,
                "timed_out": False,
                "cancelled": False,
            }
        ),
    )
    monkeypatch.setattr(execution_runners, "emit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(execution_runners, "save_and_notify", lambda *args, **kwargs: None)

    execution_runners._run_shell_locally(
        {
            "id": 13,
            "command": "echo '$TEST_VAR' \\$TEST_VAR \"$TEST_VAR\"",
            "env_vars": "{}",
            "timeout_seconds": 5,
        },
        triggered_by="manual",
        persist_result=False,
    )

    assert calls
    assert calls[0][1] == ["echo", "$TEST_VAR", "$TEST_VAR", "injected"]


def test_run_ssh_reports_specific_configuration_errors(monkeypatch):
    import services.execution_runners as execution_runners

    def _capture_result(job):
        saved = []
        monkeypatch.setattr(execution_runners, "emit_log", lambda *args, **kwargs: None)
        monkeypatch.setattr(
            execution_runners, "save_and_notify", lambda _job, result: saved.append(result)
        )
        result = execution_runners.run_ssh(job, triggered_by="manual")
        assert saved and saved[0]["stderr"] == result["stderr"]
        return result

    monkeypatch.setattr(
        execution_runners,
        "_load_ssh_target",
        lambda job: ({"hostname": "", "username": "root", "port": 22}, "", "", None),
    )
    missing_host = _capture_result({"id": 21})
    assert missing_host["stderr"] == "SSH host is required for remote SSH execution."

    monkeypatch.setattr(
        execution_runners,
        "_load_ssh_target",
        lambda job: ({"hostname": "srv", "username": "root", "port": 22}, "", "secret", None),
    )
    password_only = _capture_result({"id": 22})
    assert "Password-based SSH is no longer supported" in password_only["stderr"]


def test_deregister_proc_clears_log_context():
    import services.execution_runtime as execution_runtime

    execution_runtime.set_log_context(44, 99)
    execution_runtime.deregister_proc(44)

    assert 44 not in execution_runtime._LOG_CONTEXT
