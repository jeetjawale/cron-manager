from services.execution_crypto import encrypt_field, require_field_encryption


class BackupValidationError(ValueError):
    pass


SYSTEM_MANAGED_IMPORT_FIELDS = {
    "id",
    "user_id",
    "created_at",
    "last_status",
}


def validate_backup_payload(data):
    if not data or "jobs" not in data:
        raise BackupValidationError("Invalid backup format")
    if not isinstance(data.get("jobs"), list):
        raise BackupValidationError("Invalid backup format")
    return data["jobs"]


def serialize_export_job(job):
    item = dict(job)
    env_vars = item.get("env_vars") or ""
    has_env_vars = env_vars not in {"", "{}"}
    item.pop("id", None)
    item.pop("created_at", None)
    item.pop("last_status", None)
    item.pop("webhook_secret", None)
    item.pop("ssh_password", None)
    item.pop("ssh_credential_id", None)
    item.pop("env_vars", None)
    item.pop("user_id", None)
    item["has_env_vars"] = has_env_vars
    return item


def validate_import_job(job):
    if not isinstance(job, dict):
        raise BackupValidationError("Each imported job must be an object")

    for field in SYSTEM_MANAGED_IMPORT_FIELDS:
        if field in job:
            raise BackupValidationError(f"Imported jobs must not include managed field '{field}'")

    if job.get("ssh_password"):
        raise BackupValidationError("Imported jobs must not include raw ssh_password values")
    if job.get("webhook_secret"):
        raise BackupValidationError("Imported jobs must not include webhook_secret values")
    if job.get("ssh_credential_id"):
        raise BackupValidationError(
            "Imported jobs must not include managed ssh_credential_id values"
        )

    env_vars = job.get("env_vars")
    if env_vars not in (None, "", "{}"):
        raise BackupValidationError(
            "Imported jobs must not include raw env_vars; re-enter secrets after import"
        )

    require_field_encryption("ssh_password", job.get("ssh_password", ""))
    require_field_encryption("env_vars", job.get("env_vars", "{}"), allow_empty_json=True)


def import_job_params(job, user_id):
    validate_import_job(job)
    return {
        "user_id": user_id,
        "name": job.get("name", "Imported Job"),
        "command": job.get("command", ""),
        "job_type": job.get("job_type", "shell"),
        "http_url": job.get("http_url", ""),
        "http_method": job.get("http_method", "GET"),
        "http_headers": job.get("http_headers", "{}"),
        "http_body": job.get("http_body", ""),
        "ssh_host": job.get("ssh_host", ""),
        "ssh_port": job.get("ssh_port", 22),
        "ssh_user": job.get("ssh_user", ""),
        "ssh_password": job.get("ssh_password", ""),
        "ssh_key_path": job.get("ssh_key_path", ""),
        "ssh_credential_id": None,
        "cron_expr": job.get("cron_expr", "* * * * *"),
        "enabled": 0,
        "depends_on": None,
        "retry_count": job.get("retry_count", 0),
        "retry_delay": job.get("retry_delay", 60),
        "timeout_seconds": job.get("timeout_seconds", 0),
        "env_vars": encrypt_field(job.get("env_vars", "{}")),
        "tags": job.get("tags", "[]"),
        "notify_on_fail": job.get("notify_on_fail", 0),
        "notify_on_recover": job.get("notify_on_recover", 0),
    }


def summarize_import_result(requested, imported, errors):
    return {
        "requested": requested,
        "imported": imported,
        "rejected": len(errors),
        "errors": errors,
    }
