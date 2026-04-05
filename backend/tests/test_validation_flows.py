import os
import sys
import importlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as config_module
from services.execution_crypto import MissingFieldEncryptionKeyError, require_field_encryption


def test_cron_validation_matrix(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    admin_token = admin.json()["token"]

    four_fields = api.post_json(
        "/api/jobs/",
        {
            "name": "Bad Cron 1",
            "command": "echo x",
            "job_type": "shell",
            "cron_expr": "* * * *",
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
    assert four_fields.status_code == 400

    out_of_range = api.post_json(
        "/api/jobs/",
        {
            "name": "Bad Cron 2",
            "command": "echo x",
            "job_type": "shell",
            "cron_expr": "99 * * * *",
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
    assert out_of_range.status_code == 400

    nonsense = api.post_json(
        "/api/jobs/",
        {
            "name": "Bad Cron 3",
            "command": "echo x",
            "job_type": "shell",
            "cron_expr": "not valid at all",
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
    assert nonsense.status_code == 400

    valid = api.post_json(
        "/api/jobs/",
        {
            "name": "Step Cron",
            "command": "echo step",
            "job_type": "shell",
            "cron_expr": "*/15 * * * *",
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
    assert valid.status_code == 201


def test_require_field_encryption_rejects_secret_values_without_key(monkeypatch):
    monkeypatch.setenv("FIELD_ENCRYPT_KEY", "")
    assert os.getenv("FIELD_ENCRYPT_KEY", "") == ""

    try:
        require_field_encryption("env_vars", '{"SECRET":"value"}', allow_empty_json=True)
    except MissingFieldEncryptionKeyError as exc:
        assert "FIELD_ENCRYPT_KEY" in str(exc)
    else:
        raise AssertionError("expected MissingFieldEncryptionKeyError")

    require_field_encryption("env_vars", "{}", allow_empty_json=True)
    require_field_encryption("ssh_password", "")


def test_unsafe_local_shell_fallback_requires_explicit_acknowledgement(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK", "true")
    monkeypatch.delenv("UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED", raising=False)

    reloaded = importlib.reload(config_module)
    try:
        try:
            reloaded.validate_runtime("api")
        except RuntimeError as exc:
            assert "UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED" in str(exc)
        else:
            raise AssertionError("expected RuntimeError")
    finally:
        importlib.reload(config_module)


def test_iter_runtime_warnings_describes_shell_trust_model(monkeypatch):
    monkeypatch.setenv("SHELL_RUNNER", "docker")
    monkeypatch.setenv("ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK", "true")
    monkeypatch.setenv("UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED", "true")

    reloaded = importlib.reload(config_module)
    try:
        warnings = list(reloaded.iter_runtime_warnings("worker"))
        assert any("Docker-backed shell execution" in item for item in warnings)
        assert any("Unsafe local shell fallback is enabled" in item for item in warnings)
    finally:
        importlib.reload(config_module)
