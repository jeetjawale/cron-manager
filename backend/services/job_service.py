from pathlib import Path

from config import Config
from models.database import get_connection

from services.executor import encrypt_field, require_field_encryption
from services.sanitizer import sanitize_command
from services.ssh_credentials import (
    SSHCredentialPermissionError,
    load_accessible_credential,
)


class JobValidationError(Exception):
    pass


class JobPermissionError(Exception):
    pass


def _validate_cron(expr: str):
    parts = (expr or "").strip().split()
    if len(parts) != 5:
        raise JobValidationError(
            "Cron expression must have exactly 5 fields (minute hour day month weekday)"
        )
    try:
        from apscheduler.triggers.cron import CronTrigger

        CronTrigger(
            minute=parts[0], hour=parts[1], day=parts[2], month=parts[3], day_of_week=parts[4]
        )
    except Exception as exc:
        raise JobValidationError(str(exc))


def sanitize_job_response(job):
    if not job:
        return None
    item = dict(job)
    item["ssh_password"] = bool(item.get("ssh_password"))
    item["has_env_vars"] = (item.get("env_vars") or "") not in {"", "{}"}
    item.pop("env_vars", None)
    item["webhook_enabled"] = bool(item.get("webhook_secret"))
    item.pop("webhook_secret", None)
    item["has_ssh_credential"] = bool(item.get("ssh_credential_id"))
    return item


def _normalize_ssh_key_path(raw_path):
    ssh_key_path = (raw_path or "").strip()
    if not ssh_key_path:
        return ""

    candidate = Path(ssh_key_path).expanduser()
    if not candidate.is_absolute():
        raise JobValidationError("ssh_key_path must be an absolute path")

    resolved = candidate.resolve(strict=False)
    if Config.DEBUG:
        return str(resolved)

    if not Config.SSH_KEY_ROOT:
        raise JobValidationError("SSH key paths are disabled until SSH_KEY_ROOT is configured")

    root = Path(Config.SSH_KEY_ROOT).expanduser().resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise JobValidationError(f"ssh_key_path must stay within {root}") from exc
    return str(resolved)


def _validate_node_access(node_id, user, conn):
    if not node_id:
        return None
    row = conn.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()
    if not row:
        raise JobValidationError("node_id does not exist")
    node = dict(row)
    if user and user["role"] not in ("admin", "manager") and node.get("user_id") != user["id"]:
        raise JobPermissionError("node_id is not accessible")
    return node


def _validate_credential_access(credential_id, user, conn):
    if not credential_id:
        return None
    try:
        credential = load_accessible_credential(credential_id, user=user, conn=conn)
    except SSHCredentialPermissionError as exc:
        raise JobPermissionError(str(exc)) from exc
    if not credential:
        raise JobValidationError("SSH credential not found")
    return credential


def load_job_payload(data, existing_job=None, user=None, conn=None):
    if data is None:
        data = {}
    ssh_password = data.get("ssh_password", "")
    env_vars = data.get("env_vars", "{}")
    require_field_encryption("ssh_password", ssh_password)
    require_field_encryption("env_vars", env_vars, allow_empty_json=True)

    owns_connection = conn is None
    conn = conn or get_connection()
    node_id = data.get("node_id") or None
    credential_id = data.get("ssh_credential_id") or None
    try:
        _validate_node_access(node_id, user, conn)
        _validate_credential_access(credential_id, user, conn)
    finally:
        if owns_connection:
            conn.close()

    payload = {
        "name": data.get("name", ""),
        "command": data.get("command", ""),
        "job_type": data.get("job_type", "shell"),
        "node_id": node_id,
        "http_url": data.get("http_url", ""),
        "http_method": data.get("http_method", "GET"),
        "http_headers": data.get("http_headers", "{}"),
        "http_body": data.get("http_body", ""),
        "ssh_host": data.get("ssh_host", ""),
        "ssh_port": data.get("ssh_port", 22),
        "ssh_user": data.get("ssh_user", ""),
        "ssh_password": encrypt_field(ssh_password),
        "ssh_key_path": _normalize_ssh_key_path(data.get("ssh_key_path", "")),
        "ssh_credential_id": int(credential_id) if credential_id not in (None, "", False) else None,
        "cron_expr": data.get("cron_expr", ""),
        "enabled": data.get("enabled", 1),
        "depends_on": data.get("depends_on") or None,
        "retry_count": data.get("retry_count", 0),
        "retry_delay": data.get("retry_delay", 60),
        "timeout_seconds": data.get("timeout_seconds", 0),
        "env_vars": encrypt_field(env_vars),
        "tags": data.get("tags", "[]"),
        "notify_on_fail": data.get("notify_on_fail", 0),
        "notify_on_recover": data.get("notify_on_recover", 0),
    }

    if not payload["name"].strip():
        raise JobValidationError("name is required")
    if not payload["cron_expr"].strip():
        raise JobValidationError("cron_expr is required")
    _validate_cron(payload["cron_expr"])

    if payload["job_type"] == "shell":
        is_safe, reason = sanitize_command(payload.get("command", ""))
        if not is_safe:
            raise JobValidationError(f"Command blocked: {reason}")

    if existing_job:
        if "env_vars" not in data or payload["env_vars"] in ("", "{}", encrypt_field("{}")):
            payload["env_vars"] = existing_job.get("env_vars") or "{}"

    return payload


def ensure_can_modify(user, job):
    if not user:
        raise JobPermissionError("User not found")
    if user["role"] in ("admin", "manager"):
        return
    if job["user_id"] != user["id"]:
        raise JobPermissionError("Permission denied")
