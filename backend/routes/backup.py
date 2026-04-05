from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.executor import encrypt_field, require_field_encryption

backup_bp = Blueprint("backup", __name__)


@backup_bp.route("/export", methods=["GET"])
@auth_required()
def export_jobs():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    # Admin/manager export everything; regular users export only their own jobs
    if user["role"] in ("admin", "manager"):
        jobs = [dict(r) for r in conn.execute("SELECT * FROM jobs ORDER BY id").fetchall()]
    else:
        jobs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM jobs WHERE user_id=? ORDER BY id", (user["id"],)
            ).fetchall()
        ]
    conn.close()

    for j in jobs:
        has_env_vars = bool(j.get("env_vars"))
        j.pop("id", None)
        j.pop("created_at", None)
        j.pop("last_status", None)
        j.pop("webhook_secret", None)
        j.pop("ssh_password", None)
        j.pop("env_vars", None)
        j.pop("user_id", None)
        j["has_env_vars"] = has_env_vars

    return jsonify({"version": "1.0", "jobs": jobs, "count": len(jobs)})


@backup_bp.route("/import", methods=["POST"])
@auth_required()
def import_jobs():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "backup_restore"):
        return jsonify({"error": "Permission denied"}), 403

    data = request.json
    if not data or "jobs" not in data:
        return jsonify({"error": "Invalid backup format"}), 400
    if not isinstance(data.get("jobs"), list):
        return jsonify({"error": "Invalid backup format"}), 400

    conn = get_connection()
    jobs = data["jobs"]
    created = 0
    errors = []

    for j in jobs:
        try:
            require_field_encryption("ssh_password", j.get("ssh_password", ""))
            require_field_encryption("env_vars", j.get("env_vars", "{}"), allow_empty_json=True)
            conn.execute(
                """
                INSERT INTO jobs
                (user_id, name, command, job_type,
                 http_url, http_method, http_headers, http_body,
                 ssh_host, ssh_port, ssh_user, ssh_password, ssh_key_path,
                 cron_expr, enabled, depends_on,
                 retry_count, retry_delay, timeout_seconds,
                 env_vars, tags, notify_on_fail, notify_on_recover)
                VALUES
                (:user_id, :name, :command, :job_type,
                 :http_url, :http_method, :http_headers, :http_body,
                 :ssh_host, :ssh_port, :ssh_user, :ssh_password, :ssh_key_path,
                 :cron_expr, :enabled, :depends_on,
                 :retry_count, :retry_delay, :timeout_seconds,
                 :env_vars, :tags, :notify_on_fail, :notify_on_recover)
            """,
                {
                    "user_id": user["id"],
                    "name": j.get("name", "Imported Job"),
                    "command": j.get("command", ""),
                    "job_type": j.get("job_type", "shell"),
                    "http_url": j.get("http_url", ""),
                    "http_method": j.get("http_method", "GET"),
                    "http_headers": j.get("http_headers", "{}"),
                    "http_body": j.get("http_body", ""),
                    "ssh_host": j.get("ssh_host", ""),
                    "ssh_port": j.get("ssh_port", 22),
                    "ssh_user": j.get("ssh_user", ""),
                    "ssh_password": j.get("ssh_password", ""),
                    "ssh_key_path": j.get("ssh_key_path", ""),
                    "cron_expr": j.get("cron_expr", "* * * * *"),
                    "enabled": 0,
                    "depends_on": None,
                    "retry_count": j.get("retry_count", 0),
                    "retry_delay": j.get("retry_delay", 60),
                    "timeout_seconds": j.get("timeout_seconds", 0),
                    "env_vars": encrypt_field(j.get("env_vars", "{}")),
                    "tags": j.get("tags", "[]"),
                    "notify_on_fail": j.get("notify_on_fail", 0),
                    "notify_on_recover": j.get("notify_on_recover", 0),
                },
            )
            created += 1
        except Exception as e:
            errors.append(f"{j.get('name', '?')}: {str(e)}")

    conn.commit()
    conn.close()
    record_audit_event(
        "backup.imported",
        "backup",
        actor=user,
        target_name="jobs",
        details={"imported": created, "errors": len(errors)},
    )
    return jsonify({"imported": created, "errors": errors})
