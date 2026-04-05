import json

from services.auth_helpers import ROLE_PERMISSIONS
from services.executor import encrypt_field, decrypt_field, require_field_encryption
from services.sanitizer import sanitize_command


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
    item["env_vars"] = decrypt_field(item.get("env_vars") or "{}") or "{}"
    item["webhook_enabled"] = bool(item.get("webhook_secret"))
    item.pop("webhook_secret", None)
    return item


def load_job_payload(data, existing_job=None):
    if data is None:
        data = {}
    ssh_password = data.get("ssh_password", "")
    env_vars = data.get("env_vars", "{}")
    require_field_encryption("ssh_password", ssh_password)
    require_field_encryption("env_vars", env_vars, allow_empty_json=True)

    payload = {
        "name": data.get("name", ""),
        "command": data.get("command", ""),
        "job_type": data.get("job_type", "shell"),
        "node_id": data.get("node_id") or None,
        "http_url": data.get("http_url", ""),
        "http_method": data.get("http_method", "GET"),
        "http_headers": data.get("http_headers", "{}"),
        "http_body": data.get("http_body", ""),
        "ssh_host": data.get("ssh_host", ""),
        "ssh_port": data.get("ssh_port", 22),
        "ssh_user": data.get("ssh_user", ""),
        "ssh_password": encrypt_field(ssh_password),
        "ssh_key_path": data.get("ssh_key_path", ""),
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
