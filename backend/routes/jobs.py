import json
import threading

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection
from services.auth_helpers import get_user_by_username
from services.sanitizer import sanitize_command
from services.scheduler import schedule_job, unschedule_job

jobs_bp = Blueprint("jobs", __name__)


def _row(row):
    return dict(row) if row else None


def _can_modify(user, job):
    if user["role"] in ("admin", "manager"):
        return True
    return job["user_id"] == user["id"]


def _payload(d):
    return {
        "name": d.get("name", ""),
        "command": d.get("command", ""),
        "job_type": d.get("job_type", "shell"),
        "http_url": d.get("http_url", ""),
        "http_method": d.get("http_method", "GET"),
        "http_headers": d.get("http_headers", "{}"),
        "http_body": d.get("http_body", ""),
        "ssh_host": d.get("ssh_host", ""),
        "ssh_port": d.get("ssh_port", 22),
        "ssh_user": d.get("ssh_user", ""),
        "ssh_password": d.get("ssh_password", ""),
        "ssh_key_path": d.get("ssh_key_path", ""),
        "docker_container": d.get("docker_container", ""),
        "cron_expr": d.get("cron_expr", ""),
        "enabled": d.get("enabled", 1),
        "depends_on": d.get("depends_on") or None,
        "retry_count": d.get("retry_count", 0),
        "retry_delay": d.get("retry_delay", 60),
        "timeout_seconds": d.get("timeout_seconds", 0),
        "env_vars": d.get("env_vars", "{}"),
        "tags": d.get("tags", "[]"),
        "notify_on_fail": d.get("notify_on_fail", 0),
        "notify_on_recover": d.get("notify_on_recover", 0),
    }


def _enrich_owner(jobs, conn):
    uid_set = list({j["user_id"] for j in jobs if j.get("user_id")})
    if not uid_set:
        return jobs
    ph = ",".join("?" * len(uid_set))
    users = conn.execute(
        f"SELECT id, username FROM users WHERE id IN ({ph})", uid_set
    ).fetchall()
    uid_map = {u["id"]: u["username"] for u in users}
    for j in jobs:
        j["owner_username"] = uid_map.get(j["user_id"], "unknown")
    return jobs


@jobs_bp.route("/", methods=["GET"])
@jwt_required()
def get_jobs():
    username = get_jwt_identity()
    user = get_user_by_username(username)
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
            j["owner_username"] = username

    conn.close()

    if tag:
        jobs = [j for j in jobs if tag in json.loads(j.get("tags") or "[]")]

    return jsonify(jobs)


@jobs_bp.route("/", methods=["POST"])
@jwt_required()
def create_job():
    username = get_jwt_identity()
    user = get_user_by_username(username)
    p = _payload(request.json or {})

    if p["job_type"] == "shell":
        is_safe, reason = sanitize_command(p.get("command", ""))
        if not is_safe:
            return jsonify({"error": f"Command blocked: {reason}"}), 400

    if not user:
        return jsonify({"error": "User not found"}), 404

    if not p["name"].strip():
        return jsonify({"error": "name is required"}), 400
    if not p["cron_expr"].strip():
        return jsonify({"error": "cron_expr is required"}), 400

    p["user_id"] = user["id"]
    conn = get_connection()
    cur = conn.execute(
        """
        INSERT INTO jobs
        (user_id,name,command,job_type,http_url,http_method,http_headers,http_body,
         ssh_host,ssh_port,ssh_user,ssh_password,ssh_key_path,docker_container,
         cron_expr,enabled,depends_on,retry_count,retry_delay,
         timeout_seconds,env_vars,tags,notify_on_fail,notify_on_recover)
        VALUES
        (:user_id,:name,:command,:job_type,:http_url,:http_method,:http_headers,:http_body,
         :ssh_host,:ssh_port,:ssh_user,:ssh_password,:ssh_key_path,:docker_container,
         :cron_expr,:enabled,:depends_on,:retry_count,:retry_delay,
         :timeout_seconds,:env_vars,:tags,:notify_on_fail,:notify_on_recover)
    """,
        p,
    )
    conn.commit()
    job = _row(
        conn.execute("SELECT * FROM jobs WHERE id=?", (cur.lastrowid,)).fetchone()
    )
    conn.close()
    if job and job["enabled"]:
        schedule_job(job)
    return jsonify(job), 201


@jobs_bp.route("/<int:jid>", methods=["PUT"])
@jwt_required()
def update_job(jid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    # BUG FIX: ownership check added
    if not _can_modify(user, job):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    p = {**_payload(request.json or {}), "id": jid}
    if p["job_type"] == "shell":
        is_safe, reason = sanitize_command(p.get("command", ""))
        if not is_safe:
            conn.close()
            return jsonify({"error": f"Command blocked: {reason}"}), 400

    conn.execute(
        """
        UPDATE jobs SET name=:name,command=:command,job_type=:job_type,
        http_url=:http_url,http_method=:http_method,http_headers=:http_headers,
        http_body=:http_body,ssh_host=:ssh_host,ssh_port=:ssh_port,
        ssh_user=:ssh_user,ssh_password=:ssh_password,ssh_key_path=:ssh_key_path,
        docker_container=:docker_container,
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
    return jsonify(job)


@jobs_bp.route("/<int:jid>", methods=["DELETE"])
@jwt_required()
def delete_job(jid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    # BUG FIX: ownership check added
    if not _can_modify(user, job):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    unschedule_job(jid)
    conn.execute("DELETE FROM executions WHERE job_id=?", (jid,))
    conn.execute("DELETE FROM jobs WHERE id=?", (jid,))
    conn.commit()
    conn.close()
    return jsonify({"message": "deleted"})


@jobs_bp.route("/<int:jid>/toggle", methods=["POST"])
@jwt_required()
def toggle_job(jid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    # BUG FIX: ownership check added
    if not _can_modify(user, job):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    new = 0 if job["enabled"] else 1
    conn.execute("UPDATE jobs SET enabled=? WHERE id=?", (new, jid))
    conn.commit()
    conn.close()
    if new:
        schedule_job({**job, "enabled": 1})
    else:
        unschedule_job(jid)
    return jsonify({"enabled": new})


@jobs_bp.route("/<int:jid>/run", methods=["POST"])
@jwt_required()
def run_now(jid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
    conn = get_connection()
    job = _row(conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())
    conn.close()
    if not job:
        return jsonify({"error": "Not found"}), 404
    if not user:
        return jsonify({"error": "User not found"}), 404
    # BUG FIX: ownership check added
    if not _can_modify(user, job):
        return jsonify({"error": "Permission denied"}), 403

    from services.executor import run_job

    def _execute():
        run_job(job, triggered_by="manual")

    threading.Thread(target=_execute, daemon=True).start()
    return jsonify({"status": "started", "job_id": jid})


@jobs_bp.route("/bulk", methods=["POST"])
@jwt_required()
def bulk_action():
    username = get_jwt_identity()
    user = get_user_by_username(username)
    d = request.json or {}
    action = d.get("action")
    ids = d.get("ids", [])

    if not ids or action not in ("enable", "disable", "delete"):
        return jsonify({"error": "Invalid action or empty ids"}), 400

    # Validate that all ids are integers to prevent type confusion
    try:
        ids = [int(i) for i in ids]
    except (ValueError, TypeError):
        return jsonify({"error": "All ids must be integers"}), 400

    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    ph = ",".join("?" * len(ids))

    # BUG FIX: regular users can only bulk-act on their own jobs
    if user["role"] == "user":
        jobs = conn.execute(f"SELECT * FROM jobs WHERE id IN ({ph})", ids).fetchall()
        for job in jobs:
            if not _can_modify(user, dict(job)):
                conn.close()
                return jsonify({"error": "Permission denied on one or more jobs"}), 403

    if action == "delete":
        for jid in ids:
            unschedule_job(jid)
        conn.execute(f"DELETE FROM executions WHERE job_id IN ({ph})", ids)
        conn.execute(f"DELETE FROM jobs WHERE id IN ({ph})", ids)
    elif action == "enable":
        conn.execute(f"UPDATE jobs SET enabled=1 WHERE id IN ({ph})", ids)
        jobs = conn.execute(f"SELECT * FROM jobs WHERE id IN ({ph})", ids).fetchall()
        for job in jobs:
            schedule_job(dict(job))
    elif action == "disable":
        conn.execute(f"UPDATE jobs SET enabled=0 WHERE id IN ({ph})", ids)
        for jid in ids:
            unschedule_job(jid)

    conn.commit()
    conn.close()
    return jsonify({"success": True, "affected": len(ids), "action": action})


@jobs_bp.route("/tags", methods=["GET"])
@jwt_required()
def get_all_tags():
    username = get_jwt_identity()
    user = get_user_by_username(username)
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()

    # BUG FIX: users only see tags from their own jobs
    if user["role"] in ("admin", "manager"):
        rows = conn.execute("SELECT tags FROM jobs").fetchall()
    else:
        rows = conn.execute(
            "SELECT tags FROM jobs WHERE user_id=?", (user["id"],)
        ).fetchall()

    conn.close()
    all_tags = set()
    for row in rows:
        try:
            all_tags.update(json.loads(row["tags"] or "[]"))
        except Exception:
            pass
    return jsonify(sorted(list(all_tags)))


@jobs_bp.route("/check-command", methods=["POST"])
@jwt_required()
def check_command():
    from services.sanitizer import get_warnings, sanitize_command

    command = (request.json or {}).get("command", "")
    is_safe, reason = sanitize_command(command)
    warnings = get_warnings(command) if is_safe else []
    return jsonify({"safe": is_safe, "reason": reason, "warnings": warnings})