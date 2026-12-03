import json

from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.execution_requests import request_job_run
from services.executor import cancel_job, is_job_running
from services.job_queue import request_job_cancel
from services.job_service import (
    JobPermissionError,
    JobValidationError,
    ensure_can_modify,
    load_job_payload,
    sanitize_job_response,
)
from services.scheduler import schedule_job, unschedule_job

jobs_bp = Blueprint("jobs", __name__)

# Per-user bulk action rate limiting: max bulk requests per window
BULK_RATE_LIMIT = 20  # max requests
BULK_RATE_WINDOW = 60  # seconds


def _check_bulk_rate_limit(user_id):
    """Return True if user is within bulk action rate limit, False if limited."""
    import time

    now = time.time()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT timestamps FROM bulk_action_rate_limits WHERE user_id=?",
            (user_id,),
        ).fetchone()
        timestamps = []
        if row:
            timestamps = json.loads(row["timestamps"])
        # Keep only timestamps within the window
        recent = [t for t in timestamps if now - t < BULK_RATE_WINDOW]
        return len(recent) < BULK_RATE_LIMIT
    finally:
        conn.close()


def _record_bulk_attempt(user_id):
    """Record a bulk action attempt for rate limiting purposes."""
    import time

    now = time.time()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT timestamps FROM bulk_action_rate_limits WHERE user_id=?",
            (user_id,),
        ).fetchone()
        timestamps = []
        if row:
            timestamps = json.loads(row["timestamps"])
        # Keep only timestamps within the lockout window
        recent = [t for t in timestamps if now - t < BULK_RATE_WINDOW * 2]
        recent.append(now)
        conn.execute(
            """
            INSERT INTO bulk_action_rate_limits (user_id, timestamps)
            VALUES (?, ?)
            ON CONFLICT (user_id) DO UPDATE SET timestamps = EXCLUDED.timestamps
            """,
            (user_id, json.dumps(recent)),
        )
        conn.commit()
    finally:
        conn.close()


def _row(row):
    return dict(row) if row else None


def _enrich_owner(jobs, conn):
    uid_set = list({j["user_id"] for j in jobs if j.get("user_id")})
    if not uid_set:
        return jobs
    ph = ",".join("?" * len(uid_set))
    users = conn.execute(f"SELECT id, username FROM users WHERE id IN ({ph})", uid_set).fetchall()
    uid_map = {u["id"]: u["username"] for u in users}
    for j in jobs:
        j["owner_username"] = uid_map.get(j["user_id"], "unknown")
    return jobs


def _job_audit_details(job):
    return {
        "job_type": job.get("job_type"),
        "enabled": bool(job.get("enabled")),
        "cron_expr": job.get("cron_expr"),
    }


@jobs_bp.route("/", methods=["GET"])
@auth_required()
def get_jobs():
    user = get_request_user()
    tag = request.args.get("tag", "").strip()
    conn = get_connection()

    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404

    if user["role"] in ("admin", "manager"):
        rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
        jobs = [dict(r) for r in rows]
        jobs = _enrich_owner(jobs, conn)
    else:
        # BUG FIX: removed "OR user_id IS NULL" — users see only their own jobs
        rows = conn.execute(
            "SELECT * FROM jobs WHERE user_id=? ORDER BY created_at DESC", (user["id"],)
        ).fetchall()
        jobs = [dict(r) for r in rows]
        for j in jobs:
            j["owner_username"] = user["username"]

    conn.close()

    if tag:
        jobs = [j for j in jobs if tag in json.loads(j.get("tags") or "[]")]

    return jsonify([sanitize_job_response(job) for job in jobs])


@jobs_bp.route("/", methods=["POST"])
@auth_required()
def create_job():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "create_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    try:
        p = load_job_payload(request.json or {}, user=user, conn=conn)
    except JobPermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403
    except JobValidationError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 400

    p["user_id"] = user["id"]
    cur = conn.execute(
        """
        INSERT INTO jobs
        (user_id,node_id,name,command,job_type,http_url,http_method,http_headers,http_body,
         ssh_host,ssh_port,ssh_user,ssh_password,ssh_key_path,ssh_credential_id,
         cron_expr,enabled,depends_on,retry_count,retry_delay,
         timeout_seconds,env_vars,tags,notify_on_fail,notify_on_recover)
        VALUES
        (:user_id,:node_id,:name,:command,:job_type,:http_url,:http_method,:http_headers,:http_body,
         :ssh_host,:ssh_port,:ssh_user,:ssh_password,:ssh_key_path,:ssh_credential_id,
         :cron_expr,:enabled,:depends_on,:retry_count,:retry_delay,
         :timeout_seconds,:env_vars,:tags,:notify_on_fail,:notify_on_recover)
    """,
        p,
    )
    conn.commit()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()
    if job and job["enabled"]:
        schedule_job(job)
    if job:
        record_audit_event(
            "job.created",
            "job",
            actor=user,
            target_id=job["id"],
            target_name=job["name"],
            details=_job_audit_details(job),
        )
    return jsonify(sanitize_job_response(job)), 201


@jobs_bp.route("/<int:jid>", methods=["PUT"])
@auth_required()
def update_job(jid):
    user = get_request_user()
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "edit_jobs"):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    try:
        ensure_can_modify(user, job)
    except JobPermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    incoming = request.json or {}
    try:
        p = load_job_payload(incoming, existing_job=job, user=user, conn=conn)
        p["id"] = jid
    except JobPermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403
    except JobValidationError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 400

    before = _job_audit_details(job)
    conn.execute(
        """
        UPDATE jobs SET node_id=:node_id,name=:name,command=:command,job_type=:job_type,
        http_url=:http_url,http_method=:http_method,http_headers=:http_headers,
        http_body=:http_body,ssh_host=:ssh_host,ssh_port=:ssh_port,
        ssh_user=:ssh_user,ssh_password=:ssh_password,ssh_key_path=:ssh_key_path,
        ssh_credential_id=:ssh_credential_id,
        cron_expr=:cron_expr,enabled=:enabled,depends_on=:depends_on,
        retry_count=:retry_count,retry_delay=:retry_delay,
        timeout_seconds=:timeout_seconds,env_vars=:env_vars,tags=:tags,
        notify_on_fail=:notify_on_fail,notify_on_recover=:notify_on_recover
        WHERE id=:id
    """,
        p,
    )
    conn.commit()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    conn.close()
    if not job:
        return jsonify({"error": "Not found"}), 404
    unschedule_job(jid)
    if job["enabled"]:
        schedule_job(job)
    record_audit_event(
        "job.updated",
        "job",
        actor=user,
        target_id=job["id"],
        target_name=job["name"],
        details={"before": before, "after": _job_audit_details(job)},
    )
    return jsonify(sanitize_job_response(job))


@jobs_bp.route("/<int:jid>", methods=["DELETE"])
@auth_required()
def delete_job(jid):
    user = get_request_user()
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "delete_jobs"):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    try:
        ensure_can_modify(user, job)
    except JobPermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    unschedule_job(jid)
    conn.execute("DELETE FROM executions WHERE job_id=?", (jid,))
    conn.execute("DELETE FROM jobs WHERE id=?", (jid,))
    conn.commit()
    conn.close()
    record_audit_event(
        "job.deleted",
        "job",
        actor=user,
        target_id=job["id"],
        target_name=job["name"],
        details=_job_audit_details(job),
    )
    return jsonify({"message": "deleted"})


@jobs_bp.route("/<int:jid>/toggle", methods=["POST"])
@auth_required()
def toggle_job(jid):
    user = get_request_user()
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "edit_jobs"):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    try:
        ensure_can_modify(user, job)
    except JobPermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    new = 0 if job["enabled"] else 1
    conn.execute("UPDATE jobs SET enabled=? WHERE id=?", (new, jid))
    conn.commit()
    conn.close()
    if new:
        schedule_job({**job, "enabled": 1})
    else:
        unschedule_job(jid)
    record_audit_event(
        "job.toggled",
        "job",
        actor=user,
        target_id=job["id"],
        target_name=job["name"],
        details={"enabled": bool(new)},
    )
    return jsonify({"enabled": new})


@jobs_bp.route("/<int:jid>/run", methods=["POST"])
@auth_required()
def run_now(jid):
    user = get_request_user()
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    conn.close()
    if not job:
        return jsonify({"error": "Not found"}), 404
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "edit_jobs"):
        return jsonify({"error": "Permission denied"}), 403
    try:
        ensure_can_modify(user, job)
    except JobPermissionError as exc:
        return jsonify({"error": str(exc)}), 403

    wait_for_result = request.args.get("wait") == "1"
    if wait_for_result:
        record_audit_event(
            "job.run_requested",
            "job",
            actor=user,
            target_id=job["id"],
            target_name=job["name"],
            details={"mode": "sync"},
        )
        try:
            direct = request_job_run(job, user, wait=True)
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 409
        return jsonify(direct["result"])

    requested = request_job_run(job, user, wait=False)
    queue_id = requested["queue_id"]
    record_audit_event(
        "job.run_requested",
        "job",
        actor=user,
        target_id=job["id"],
        target_name=job["name"],
        details={"mode": "async", "queue_id": queue_id},
    )
    return jsonify({"status": "queued", "job_id": jid, "queue_id": queue_id})


@jobs_bp.route("/<int:jid>/cancel", methods=["POST"])
@auth_required()
def cancel_job_route(jid):
    user = get_request_user()
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    conn.close()
    if not job:
        return jsonify({"error": "Not found"}), 404
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "edit_jobs"):
        return jsonify({"error": "Permission denied"}), 403
    try:
        ensure_can_modify(user, job)
    except JobPermissionError as exc:
        return jsonify({"error": str(exc)}), 403

    if is_job_running(jid):
        queue_updates = request_job_cancel(jid)
        killed, msg = cancel_job(jid)
        if not killed and not queue_updates:
            return jsonify(
                {"error": msg or "Could not cancel job (may have already finished)"}
            ), 409
        record_audit_event(
            "job.cancel_requested",
            "job",
            actor=user,
            target_id=job["id"],
            target_name=job["name"],
            details={"queue_ids": [entry["id"] for entry in queue_updates]}
            if queue_updates
            else None,
        )
        return jsonify(
            {
                "status": "cancel_requested",
                "job_id": jid,
                "queue_updates": queue_updates,
                "signal_sent": bool(killed),
            }
        )

    queue_updates = request_job_cancel(jid)
    if queue_updates:
        record_audit_event(
            "job.cancel_requested",
            "job",
            actor=user,
            target_id=job["id"],
            target_name=job["name"],
            details={"queue_ids": [entry["id"] for entry in queue_updates]},
        )
        return jsonify({"status": "cancelled", "job_id": jid, "queue_updates": queue_updates})

    return jsonify({"error": "Job is not currently running"}), 409


@jobs_bp.route("/bulk", methods=["POST"])
@auth_required()
def bulk_action():
    user = get_request_user()
    d = request.json or {}
    action = d.get("action")
    ids = d.get("ids", [])

    if not ids or action not in ("enable", "disable", "delete"):
        return jsonify({"error": "Invalid action or empty ids"}), 400

    # Per-user rate limit: reject if too many bulk requests in short window
    if not _check_bulk_rate_limit(user["id"]):
        record_audit_event(
            "bulk_action.rate_limited",
            "job_bulk",
            actor=user,
            details={"action": action, "id_count": len(ids)},
        )
        return jsonify({"error": "Too many bulk requests. Please try again later."}), 429

    _record_bulk_attempt(user["id"])

    if not ids or action not in ("enable", "disable", "delete"):
        return jsonify({"error": "Invalid action or empty ids"}), 400

    # Validate that all ids are integers to prevent type confusion
    try:
        ids = [int(i) for i in ids]
    except (ValueError, TypeError):
        return jsonify({"error": "All ids must be integers"}), 400

    MAX_BULK_IDS = 1000
    if len(ids) > MAX_BULK_IDS:
        record_audit_event(
            "bulk_action.rejected",
            "job",
            actor=user,
            details={"requested_count": len(ids), "max_allowed": MAX_BULK_IDS},
        )
        return jsonify({"error": f"Bulk action limited to {MAX_BULK_IDS} IDs per request"}), 400

    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    ph = ",".join("?" * len(ids))
    jobs = [
        dict(row) for row in conn.execute(f"SELECT * FROM jobs WHERE id IN ({ph})", ids).fetchall()
    ]

    if len(jobs) != len(set(ids)):
        conn.close()
        return jsonify({"error": "One or more jobs were not found"}), 404

    for job in jobs:
        try:
            ensure_can_modify(user, job)
        except JobPermissionError:
            conn.close()
            return jsonify({"error": "Permission denied on one or more jobs"}), 403

    if action == "delete":
        for jid in ids:
            unschedule_job(jid)
        conn.execute(f"DELETE FROM executions WHERE job_id IN ({ph})", ids)
        conn.execute(f"DELETE FROM jobs WHERE id IN ({ph})", ids)
    elif action == "enable":
        conn.execute(f"UPDATE jobs SET enabled=1 WHERE id IN ({ph})", ids)
        for job in jobs:
            schedule_job({**job, "enabled": 1})
    elif action == "disable":
        conn.execute(f"UPDATE jobs SET enabled=0 WHERE id IN ({ph})", ids)
        for jid in ids:
            unschedule_job(jid)

    conn.commit()
    conn.close()
    record_audit_event(
        f"job.bulk_{action}",
        "job_bulk",
        actor=user,
        target_name=f"{len(jobs)} jobs",
        details={"count": len(jobs), "ids": [job["id"] for job in jobs]},
    )
    return jsonify({"success": True, "affected": len(jobs), "action": action})


@jobs_bp.route("/tags", methods=["GET"])
@auth_required()
def get_all_tags():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()

    # BUG FIX: users only see tags from their own jobs
    if user["role"] in ("admin", "manager"):
        rows = conn.execute("SELECT tags FROM jobs").fetchall()
    else:
        rows = conn.execute("SELECT tags FROM jobs WHERE user_id=?", (user["id"],)).fetchall()

    conn.close()
    all_tags = set()
    for row in rows:
        try:
            all_tags.update(json.loads(row["tags"] or "[]"))
        except Exception:
            pass
    return jsonify(sorted(list(all_tags)))


@jobs_bp.route("/check-command", methods=["POST"])
@auth_required()
def check_command():
    from services.sanitizer import get_warnings, sanitize_command

    command = (request.json or {}).get("command", "")
    is_safe, reason = sanitize_command(command)
    warnings = get_warnings(command) if is_safe else []
    return jsonify({"safe": is_safe, "reason": reason, "warnings": warnings})
