from datetime import datetime

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection

analytics_bp = Blueprint("analytics", __name__)


def _get_user(username):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


def _is_privileged(user):
    return user["role"] in ("admin", "manager")


@analytics_bp.route("/summary", methods=["GET"])
@jwt_required()
def summary():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    if _is_privileged(user):
        # Admin/manager: stats across ALL jobs
        total_jobs = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        active_jobs = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE enabled=1"
        ).fetchone()[0]
        failed_jobs = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE last_status='failed'"
        ).fetchone()[0]
        total_runs = conn.execute("SELECT COUNT(*) FROM executions").fetchone()[0]
        today = datetime.now().strftime("%Y-%m-%d")
        runs_today = conn.execute(
            "SELECT COUNT(*) FROM executions WHERE started_at LIKE ?", (f"{today}%",)
        ).fetchone()[0]
        success = conn.execute(
            "SELECT COUNT(*) FROM executions WHERE exit_code=0"
        ).fetchone()[0]
        avg_dur = conn.execute("""
            SELECT AVG((julianday(ended_at) - julianday(started_at)) * 86400)
            FROM executions WHERE ended_at IS NOT NULL
        """).fetchone()[0]
    else:
        # Regular user: stats scoped to their own jobs only
        uid = user["id"]
        total_jobs = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE user_id=?", (uid,)
        ).fetchone()[0]
        active_jobs = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE user_id=? AND enabled=1", (uid,)
        ).fetchone()[0]
        failed_jobs = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE user_id=? AND last_status='failed'", (uid,)
        ).fetchone()[0]
        total_runs = conn.execute(
            "SELECT COUNT(*) FROM executions e JOIN jobs j ON e.job_id=j.id WHERE j.user_id=?",
            (uid,),
        ).fetchone()[0]
        today = datetime.now().strftime("%Y-%m-%d")
        runs_today = conn.execute(
            "SELECT COUNT(*) FROM executions e JOIN jobs j ON e.job_id=j.id WHERE j.user_id=? AND e.started_at LIKE ?",
            (uid, f"{today}%"),
        ).fetchone()[0]
        success = conn.execute(
            "SELECT COUNT(*) FROM executions e JOIN jobs j ON e.job_id=j.id WHERE j.user_id=? AND e.exit_code=0",
            (uid,),
        ).fetchone()[0]
        avg_dur = conn.execute(
            """
            SELECT AVG((julianday(e.ended_at) - julianday(e.started_at)) * 86400)
            FROM executions e JOIN jobs j ON e.job_id=j.id
            WHERE j.user_id=? AND e.ended_at IS NOT NULL
        """,
            (uid,),
        ).fetchone()[0]

    conn.close()
    success_rate = round((success / total_runs * 100), 1) if total_runs > 0 else 0
    return jsonify(
        {
            "total_jobs": total_jobs,
            "active_jobs": active_jobs,
            "failed_jobs": failed_jobs,
            "total_runs": total_runs,
            "runs_today": runs_today,
            "success_rate": success_rate,
            "avg_duration": round(avg_dur, 2) if avg_dur else 0,
        }
    )


@analytics_bp.route("/runs_per_hour", methods=["GET"])
@jwt_required()
def runs_per_hour():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    if _is_privileged(user):
        rows = conn.execute("""
            SELECT strftime('%H', started_at) as hour,
                   COUNT(*) as total,
                   SUM(CASE WHEN exit_code=0 THEN 1 ELSE 0 END) as success,
                   SUM(CASE WHEN exit_code!=0 THEN 1 ELSE 0 END) as failed
            FROM executions
            WHERE started_at >= datetime('now', '-24 hours')
            GROUP BY hour ORDER BY hour
        """).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT strftime('%H', e.started_at) as hour,
                   COUNT(*) as total,
                   SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as success,
                   SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failed
            FROM executions e JOIN jobs j ON e.job_id=j.id
            WHERE j.user_id=? AND e.started_at >= datetime('now', '-24 hours')
            GROUP BY hour ORDER BY hour
        """,
            (user["id"],),
        ).fetchall()

    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/runs_per_day", methods=["GET"])
@jwt_required()
def runs_per_day():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    if _is_privileged(user):
        rows = conn.execute("""
            SELECT strftime('%Y-%m-%d', started_at) as date,
                   COUNT(*) as total,
                   SUM(CASE WHEN exit_code=0 THEN 1 ELSE 0 END) as success,
                   SUM(CASE WHEN exit_code!=0 THEN 1 ELSE 0 END) as failed
            FROM executions
            WHERE started_at >= datetime('now', '-30 days')
            GROUP BY date ORDER BY date
        """).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT strftime('%Y-%m-%d', e.started_at) as date,
                   COUNT(*) as total,
                   SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as success,
                   SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failed
            FROM executions e JOIN jobs j ON e.job_id=j.id
            WHERE j.user_id=? AND e.started_at >= datetime('now', '-30 days')
            GROUP BY date ORDER BY date
        """,
            (user["id"],),
        ).fetchall()

    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/job_stats", methods=["GET"])
@jwt_required()
def job_stats():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    if _is_privileged(user):
        rows = conn.execute("""
            SELECT j.id, j.name, j.job_type, j.last_status, j.cron_expr,
                   COUNT(e.id) as total_runs,
                   SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as successes,
                   SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failures,
                   AVG((julianday(e.ended_at) - julianday(e.started_at)) * 86400) as avg_duration,
                   MAX(e.started_at) as last_run
            FROM jobs j LEFT JOIN executions e ON e.job_id=j.id
            GROUP BY j.id ORDER BY total_runs DESC
        """).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT j.id, j.name, j.job_type, j.last_status, j.cron_expr,
                   COUNT(e.id) as total_runs,
                   SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as successes,
                   SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failures,
                   AVG((julianday(e.ended_at) - julianday(e.started_at)) * 86400) as avg_duration,
                   MAX(e.started_at) as last_run
            FROM jobs j LEFT JOIN executions e ON e.job_id=j.id
            WHERE j.user_id=?
            GROUP BY j.id ORDER BY total_runs DESC
        """,
            (user["id"],),
        ).fetchall()

    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/recent_failures", methods=["GET"])
@jwt_required()
def recent_failures():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    if _is_privileged(user):
        rows = conn.execute("""
            SELECT e.*, j.name as job_name
            FROM executions e JOIN jobs j ON e.job_id=j.id
            WHERE e.exit_code != 0
            ORDER BY e.started_at DESC LIMIT 10
        """).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT e.*, j.name as job_name
            FROM executions e JOIN jobs j ON e.job_id=j.id
            WHERE e.exit_code != 0 AND j.user_id=?
            ORDER BY e.started_at DESC LIMIT 10
        """,
            (user["id"],),
        ).fetchall()

    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/sparkline/<int:job_id>", methods=["GET"])
@jwt_required()
def sparkline(job_id):
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()

    # Verify user can access this job
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        conn.close()
        return jsonify([])
    if not _is_privileged(user) and job["user_id"] != user["id"]:
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    rows = conn.execute(
        """
        SELECT exit_code, started_at,
               (julianday(ended_at) - julianday(started_at)) * 86400 as duration
        FROM executions WHERE job_id=?
        ORDER BY started_at DESC LIMIT 30
    """,
        (job_id,),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in reversed(rows)])
