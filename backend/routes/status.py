from flask import Blueprint, Response, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection

status_bp = Blueprint("status", __name__)


def _get_user(username):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


def _is_privileged(user):
    return user["role"] in ("admin", "manager")


@status_bp.route("/jobs", methods=["GET"])
@jwt_required()
def all_status():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    if _is_privileged(user):
        jobs = conn.execute("""
            SELECT j.id, j.name, j.cron_expr, j.enabled, j.last_status,
                   e.started_at as last_run, e.exit_code as last_exit
            FROM jobs j
            LEFT JOIN executions e ON e.id = (
                SELECT id FROM executions WHERE job_id=j.id ORDER BY started_at DESC LIMIT 1
            )
            ORDER BY j.name
        """).fetchall()
    else:
        jobs = conn.execute(
            """
            SELECT j.id, j.name, j.cron_expr, j.enabled, j.last_status,
                   e.started_at as last_run, e.exit_code as last_exit
            FROM jobs j
            LEFT JOIN executions e ON e.id = (
                SELECT id FROM executions WHERE job_id=j.id ORDER BY started_at DESC LIMIT 1
            )
            WHERE j.user_id=?
            ORDER BY j.name
        """,
            (user["id"],),
        ).fetchall()

    conn.close()
    return jsonify([dict(j) for j in jobs])


@status_bp.route("/jobs/<int:jid>", methods=["GET"])
@jwt_required()
def job_status(jid):
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if not job:
        conn.close()
        return jsonify({"error": "not found"}), 404

    # Regular users may only view their own jobs
    if not _is_privileged(user) and job["user_id"] != user["id"]:
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    execs = conn.execute(
        """
        SELECT * FROM executions WHERE job_id=?
        ORDER BY started_at DESC LIMIT 30
        """,
        (jid,),
    ).fetchall()
    conn.close()
    return jsonify({"job": dict(job), "executions": [dict(e) for e in execs]})


@status_bp.route("/badge/<int:jid>", methods=["GET"])
def badge(jid):
    # Badge endpoint stays public — it's meant for README embedding
    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    conn.close()

    if not job:
        label, color = "unknown", "#888"
    elif not job["enabled"]:
        label, color = "paused", "#e8a045"
    elif job["last_status"] == "success":
        label, color = "passing", "#3dd68c"
    elif job["last_status"] == "failed":
        label, color = "failing", "#f06b6b"
    else:
        label, color = "pending", "#5b5fc7"

    name = (job["name"] if job else "job")[:20]
    lw = len(label) * 7 + 14
    nw = len(name) * 7 + 14
    tw = nw + lw

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="20">
  <rect width="{tw}" height="20" rx="3" fill="#1e1e26"/>
  <rect x="{nw}" width="{lw}" height="20" rx="3" fill="{color}"/>
  <rect x="{nw}" width="4" height="20" fill="{color}"/>
  <text x="7" y="14" font-family="monospace" font-size="11" fill="#cbd5e1">{name}</text>
  <text x="{nw + 7}" y="14" font-family="monospace" font-size="11" fill="#fff" font-weight="bold">{label}</text>
</svg>"""
    return Response(
        svg, mimetype="image/svg+xml", headers={"Cache-Control": "no-cache,no-store"}
    )
