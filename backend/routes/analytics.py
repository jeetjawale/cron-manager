from flask import Blueprint, jsonify
from models.database import get_connection
from services.auth_helpers import auth_required, get_request_user, request_has_permission

analytics_bp = Blueprint("analytics", __name__)


def _is_privileged(user):
    return user["role"] in ("admin", "manager")


def _require_analytics_access():
    user = get_request_user()
    if not user:
        return None, (jsonify({"error": "User not found"}), 404)
    if not request_has_permission(user, "view_analytics"):
        return None, (jsonify({"error": "Permission denied"}), 403)
    return user, None


def _duration_seconds_expr(start_col, end_col):
    return f"EXTRACT(EPOCH FROM ({end_col} - {start_col}))"


def _hour_bucket_expr(column):
    return f"TO_CHAR({column}, 'HH24')"


def _day_bucket_expr(column):
    return f"TO_CHAR({column}, 'YYYY-MM-DD')"


def _recent_since_expr(column, interval_pg):
    return f"{column} >= NOW() - INTERVAL '{interval_pg}'"


def _today_match_expr(column):
    return f"{column}::date = CURRENT_DATE"


@analytics_bp.route("/summary", methods=["GET"])
@auth_required()
def summary():
    user, error = _require_analytics_access()
    if error:
        return error

    conn = get_connection()
    try:
        if _is_privileged(user):
            total_jobs = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            active_jobs = conn.execute("SELECT COUNT(*) FROM jobs WHERE enabled=1").fetchone()[0]
            failed_jobs = conn.execute(
                "SELECT COUNT(*) FROM jobs WHERE last_status='failed'"
            ).fetchone()[0]
            total_runs = conn.execute("SELECT COUNT(*) FROM executions").fetchone()[0]
            runs_today = conn.execute(
                f"SELECT COUNT(*) FROM executions WHERE {_today_match_expr('started_at')}"
            ).fetchone()[0]
            success = conn.execute("SELECT COUNT(*) FROM executions WHERE exit_code=0").fetchone()[
                0
            ]
            avg_dur = conn.execute(
                f"""
                SELECT AVG({_duration_seconds_expr("started_at", "ended_at")})
                FROM executions WHERE ended_at IS NOT NULL
                """
            ).fetchone()[0]
        else:
            uid = user["id"]
            total_jobs = conn.execute(
                "SELECT COUNT(*) FROM jobs WHERE user_id=?", (uid,)
            ).fetchone()[0]
            active_jobs = conn.execute(
                "SELECT COUNT(*) FROM jobs WHERE user_id=? AND enabled=1", (uid,)
            ).fetchone()[0]
            failed_jobs = conn.execute(
                "SELECT COUNT(*) FROM jobs WHERE user_id=? AND last_status='failed'",
                (uid,),
            ).fetchone()[0]
            total_runs = conn.execute(
                "SELECT COUNT(*) FROM executions e JOIN jobs j ON e.job_id=j.id WHERE j.user_id=?",
                (uid,),
            ).fetchone()[0]
            runs_today = conn.execute(
                f"""
                SELECT COUNT(*) FROM executions e
                JOIN jobs j ON e.job_id=j.id
                WHERE j.user_id=? AND {_today_match_expr("e.started_at")}
                """,
                (uid,),
            ).fetchone()[0]
            success = conn.execute(
                "SELECT COUNT(*) FROM executions e JOIN jobs j ON e.job_id=j.id WHERE j.user_id=? AND e.exit_code=0",
                (uid,),
            ).fetchone()[0]
            avg_dur = conn.execute(
                f"""
                SELECT AVG({_duration_seconds_expr("e.started_at", "e.ended_at")})
                FROM executions e JOIN jobs j ON e.job_id=j.id
                WHERE j.user_id=? AND e.ended_at IS NOT NULL
                """,
                (uid,),
            ).fetchone()[0]
    finally:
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
@auth_required()
def runs_per_hour():
    user, error = _require_analytics_access()
    if error:
        return error

    conn = get_connection()
    try:
        if _is_privileged(user):
            rows = conn.execute(
                f"""
                SELECT {_hour_bucket_expr("started_at")} as hour,
                       COUNT(*) as total,
                       SUM(CASE WHEN exit_code=0 THEN 1 ELSE 0 END) as success,
                       SUM(CASE WHEN exit_code!=0 THEN 1 ELSE 0 END) as failed
                FROM executions
                WHERE {_recent_since_expr("started_at", "24 hours")}
                GROUP BY hour ORDER BY hour
                """
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT {_hour_bucket_expr("e.started_at")} as hour,
                       COUNT(*) as total,
                       SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as success,
                       SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failed
                FROM executions e JOIN jobs j ON e.job_id=j.id
                WHERE j.user_id=? AND {_recent_since_expr("e.started_at", "24 hours")}
                GROUP BY hour ORDER BY hour
                """,
                (user["id"],),
            ).fetchall()
    finally:
        conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/runs_per_day", methods=["GET"])
@auth_required()
def runs_per_day():
    user, error = _require_analytics_access()
    if error:
        return error

    conn = get_connection()
    try:
        if _is_privileged(user):
            rows = conn.execute(
                f"""
                SELECT {_day_bucket_expr("started_at")} as date,
                       COUNT(*) as total,
                       SUM(CASE WHEN exit_code=0 THEN 1 ELSE 0 END) as success,
                       SUM(CASE WHEN exit_code!=0 THEN 1 ELSE 0 END) as failed
                FROM executions
                WHERE {_recent_since_expr("started_at", "30 days")}
                GROUP BY date ORDER BY date
                """
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT {_day_bucket_expr("e.started_at")} as date,
                       COUNT(*) as total,
                       SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as success,
                       SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failed
                FROM executions e JOIN jobs j ON e.job_id=j.id
                WHERE j.user_id=? AND {_recent_since_expr("e.started_at", "30 days")}
                GROUP BY date ORDER BY date
                """,
                (user["id"],),
            ).fetchall()
    finally:
        conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/job_stats", methods=["GET"])
@auth_required()
def job_stats():
    user, error = _require_analytics_access()
    if error:
        return error

    conn = get_connection()
    try:
        if _is_privileged(user):
            rows = conn.execute(
                f"""
                SELECT j.id, j.name, j.job_type, j.last_status, j.cron_expr,
                       COUNT(e.id) as total_runs,
                       SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as successes,
                       SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failures,
                       AVG({_duration_seconds_expr("e.started_at", "e.ended_at")}) as avg_duration,
                       MAX(e.started_at) as last_run
                FROM jobs j LEFT JOIN executions e ON e.job_id=j.id
                GROUP BY j.id ORDER BY total_runs DESC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT j.id, j.name, j.job_type, j.last_status, j.cron_expr,
                       COUNT(e.id) as total_runs,
                       SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as successes,
                       SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failures,
                       AVG({_duration_seconds_expr("e.started_at", "e.ended_at")}) as avg_duration,
                       MAX(e.started_at) as last_run
                FROM jobs j LEFT JOIN executions e ON e.job_id=j.id
                WHERE j.user_id=?
                GROUP BY j.id ORDER BY total_runs DESC
                """,
                (user["id"],),
            ).fetchall()
    finally:
        conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/recent_failures", methods=["GET"])
@auth_required()
def recent_failures():
    user, error = _require_analytics_access()
    if error:
        return error

    conn = get_connection()
    try:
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
    finally:
        conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route("/sparkline/<int:job_id>", methods=["GET"])
@auth_required()
def sparkline(job_id):
    user, error = _require_analytics_access()
    if error:
        return error

    conn = get_connection()
    try:
        job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            return jsonify([])
        if not _is_privileged(user) and job["user_id"] != user["id"]:
            return jsonify({"error": "Permission denied"}), 403

        rows = conn.execute(
            f"""
            SELECT exit_code, started_at,
                   {_duration_seconds_expr("started_at", "ended_at")} as duration
            FROM executions WHERE job_id=?
            ORDER BY started_at DESC LIMIT 30
            """,
            (job_id,),
        ).fetchall()
    finally:
        conn.close()
    return jsonify([dict(r) for r in reversed(rows)])
