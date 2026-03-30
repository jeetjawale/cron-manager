from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection

executions_bp = Blueprint("executions", __name__)


def _get_user(username):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


@executions_bp.route("/", methods=["GET"])
@jwt_required()
def get_all():
    username = get_jwt_identity()
    user = _get_user(username)
    if not user:
        return jsonify({"error": "User not found"}), 404
    search = request.args.get("q", "").strip()
    job_id = request.args.get("job_id", "").strip()
    status = request.args.get("status", "").strip()
    limit = min(int(request.args.get("limit", 100)), 500)  # BUG FIX: cap limit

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


@executions_bp.route("/job/<int:job_id>", methods=["GET"])
@jwt_required()
def get_by_job(job_id):
    username = get_jwt_identity()
    user = _get_user(username)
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
