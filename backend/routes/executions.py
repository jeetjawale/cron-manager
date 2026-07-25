from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.auth_helpers import auth_required, get_request_user

executions_bp = Blueprint("executions", __name__)


@executions_bp.route("/", methods=["GET"])
@auth_required()
def get_all():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    search = request.args.get("q", "").strip()
    job_id = request.args.get("job_id", "").strip()
    status = request.args.get("status", "").strip()
    try:
        limit = min(int(request.args.get("limit", 100)), 500)
    except (TypeError, ValueError):
        return jsonify({"error": "limit must be an integer"}), 400

    conn = get_connection()
    # BUG FIX: regular users could see all executions — now scoped to their jobs
    if user["role"] in ("admin", "manager"):
        query = "SELECT e.*, j.name as job_name FROM executions e JOIN jobs j ON e.job_id = j.id WHERE 1=1"
    else:
        query = "SELECT e.*, j.name as job_name FROM executions e JOIN jobs j ON e.job_id = j.id WHERE j.user_id=?"

    params = [] if user["role"] in ("admin", "manager") else [user["id"]]

    if search:
        query += " AND (j.name LIKE ? OR e.stdout LIKE ? OR e.stderr LIKE ?)"
        s = f"%{search}%"
        params += [s, s, s]

    if job_id:
        query += " AND e.job_id = ?"
        params.append(job_id)

    if status == "pass":
        query += " AND e.exit_code = 0"
    elif status == "fail":
        query += " AND e.exit_code != 0"

    query += " ORDER BY e.started_at DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@executions_bp.route("/job/<int:job_id>/live", methods=["GET"])
@auth_required()
def get_live_events(job_id):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    try:
        since_id = int(request.args.get("since_id", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "since_id must be an integer"}), 400

    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        conn.close()
        return jsonify([])
    if user["role"] == "user" and job["user_id"] != user["id"]:
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    queue_id = request.args.get("queue_id")
    params = [job_id, since_id]
    query = """
        SELECT id, queue_id, event_type, payload, created_at
        FROM execution_log_events
        WHERE job_id=? AND id > ?
    """
    if queue_id:
        query += " AND queue_id = ?"
        params.append(queue_id)
    query += " ORDER BY id ASC LIMIT 500"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@executions_bp.route("/job/<int:job_id>", methods=["GET"])
@auth_required()
def get_by_job(job_id):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()

    # BUG FIX: check the user owns this job before returning its executions
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        conn.close()
        return jsonify([])
    if user["role"] == "user" and job["user_id"] != user["id"]:
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    rows = conn.execute(
        """
        SELECT * FROM executions WHERE job_id=?
        ORDER BY started_at DESC LIMIT 50
    """,
        (job_id,),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])
