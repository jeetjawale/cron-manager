from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.backup_service import (
    BackupValidationError,
    import_job_params,
    serialize_export_job,
    summarize_import_result,
    validate_backup_payload,
)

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

    jobs = [serialize_export_job(j) for j in jobs]

    return jsonify({"version": "1.0", "jobs": jobs, "count": len(jobs)})


@backup_bp.route("/import", methods=["POST"])
@auth_required()
def import_jobs():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "backup_restore"):
        return jsonify({"error": "Permission denied"}), 403

    try:
        jobs = validate_backup_payload(request.json)
    except BackupValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    conn = get_connection()
    created = 0
    errors = []

    for j in jobs:
        try:
            conn.execute(
                """
                INSERT INTO jobs
                (user_id, name, command, job_type,
                 http_url, http_method, http_headers, http_body,
                 ssh_host, ssh_port, ssh_user, ssh_password, ssh_key_path,
                 ssh_credential_id,
                 cron_expr, enabled, depends_on,
                 retry_count, retry_delay, timeout_seconds,
                 env_vars, tags, notify_on_fail, notify_on_recover)
                VALUES
                (:user_id, :name, :command, :job_type,
                 :http_url, :http_method, :http_headers, :http_body,
                 :ssh_host, :ssh_port, :ssh_user, :ssh_password, :ssh_key_path,
                 :ssh_credential_id,
                 :cron_expr, :enabled, :depends_on,
                 :retry_count, :retry_delay, :timeout_seconds,
                 :env_vars, :tags, :notify_on_fail, :notify_on_recover)
            """,
                import_job_params(j, user["id"]),
            )
            created += 1
        except Exception as e:
            conn.rollback()
            errors.append(f"{j.get('name', '?')}: {str(e)}")

    conn.commit()
    conn.close()
    record_audit_event(
        "backup.imported",
        "backup",
        actor=user,
        target_name="jobs",
        details={"imported": created, "errors": len(errors), "requested": len(jobs)},
    )
    return jsonify(summarize_import_result(len(jobs), created, errors))
