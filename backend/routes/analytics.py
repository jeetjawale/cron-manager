from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from models.database import get_connection
from datetime import datetime, timedelta

analytics_bp = Blueprint('analytics', __name__)

@analytics_bp.route('/summary', methods=['GET'])
@jwt_required()
def summary():
    conn = get_connection()

    # Overall stats
    total_jobs    = conn.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]
    active_jobs   = conn.execute('SELECT COUNT(*) FROM jobs WHERE enabled=1').fetchone()[0]
    failed_jobs   = conn.execute("SELECT COUNT(*) FROM jobs WHERE last_status='failed'").fetchone()[0]
    total_runs    = conn.execute('SELECT COUNT(*) FROM executions').fetchone()[0]

    # Today's runs
    today = datetime.now().strftime('%Y-%m-%d')
    runs_today = conn.execute(
        "SELECT COUNT(*) FROM executions WHERE started_at LIKE ?", (f"{today}%",)
    ).fetchone()[0]

    # Success rate overall
    success = conn.execute(
        "SELECT COUNT(*) FROM executions WHERE exit_code=0"
    ).fetchone()[0]
    success_rate = round((success / total_runs * 100), 1) if total_runs > 0 else 0

    # Avg duration
    avg_dur = conn.execute("""
        SELECT AVG(
            (julianday(ended_at) - julianday(started_at)) * 86400
        ) FROM executions WHERE ended_at IS NOT NULL
    """).fetchone()[0]

    conn.close()
    return jsonify({
        'total_jobs':   total_jobs,
        'active_jobs':  active_jobs,
        'failed_jobs':  failed_jobs,
        'total_runs':   total_runs,
        'runs_today':   runs_today,
        'success_rate': success_rate,
        'avg_duration': round(avg_dur, 2) if avg_dur else 0,
    })


@analytics_bp.route('/runs_per_hour', methods=['GET'])
@jwt_required()
def runs_per_hour():
    conn = get_connection()
    # Last 24 hours bucketed by hour
    rows = conn.execute("""
        SELECT
            strftime('%H', started_at) as hour,
            COUNT(*) as total,
            SUM(CASE WHEN exit_code=0 THEN 1 ELSE 0 END) as success,
            SUM(CASE WHEN exit_code!=0 THEN 1 ELSE 0 END) as failed
        FROM executions
        WHERE started_at >= datetime('now', '-24 hours')
        GROUP BY hour
        ORDER BY hour
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route('/runs_per_day', methods=['GET'])
@jwt_required()
def runs_per_day():
    conn = get_connection()
    rows = conn.execute("""
        SELECT
            strftime('%Y-%m-%d', started_at) as date,
            COUNT(*) as total,
            SUM(CASE WHEN exit_code=0 THEN 1 ELSE 0 END) as success,
            SUM(CASE WHEN exit_code!=0 THEN 1 ELSE 0 END) as failed
        FROM executions
        WHERE started_at >= datetime('now', '-30 days')
        GROUP BY date
        ORDER BY date
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route('/job_stats', methods=['GET'])
@jwt_required()
def job_stats():
    conn = get_connection()
    rows = conn.execute("""
        SELECT
            j.id, j.name, j.job_type, j.last_status, j.cron_expr,
            COUNT(e.id) as total_runs,
            SUM(CASE WHEN e.exit_code=0 THEN 1 ELSE 0 END) as successes,
            SUM(CASE WHEN e.exit_code!=0 THEN 1 ELSE 0 END) as failures,
            AVG((julianday(e.ended_at) - julianday(e.started_at)) * 86400) as avg_duration,
            MAX(e.started_at) as last_run
        FROM jobs j
        LEFT JOIN executions e ON e.job_id = j.id
        GROUP BY j.id
        ORDER BY total_runs DESC
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route('/recent_failures', methods=['GET'])
@jwt_required()
def recent_failures():
    conn = get_connection()
    rows = conn.execute("""
        SELECT e.*, j.name as job_name
        FROM executions e
        JOIN jobs j ON e.job_id = j.id
        WHERE e.exit_code != 0
        ORDER BY e.started_at DESC
        LIMIT 10
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@analytics_bp.route('/sparkline/<int:job_id>', methods=['GET'])
@jwt_required()
def sparkline(job_id):
    conn = get_connection()
    rows = conn.execute("""
        SELECT exit_code, started_at,
               (julianday(ended_at) - julianday(started_at)) * 86400 as duration
        FROM executions
        WHERE job_id=?
        ORDER BY started_at DESC
        LIMIT 30
    """, (job_id,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in reversed(rows)])