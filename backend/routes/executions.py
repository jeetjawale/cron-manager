from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from models.database import get_connection

executions_bp = Blueprint('executions', __name__)

@executions_bp.route('/', methods=['GET'])
@jwt_required()
def get_all():
    search  = request.args.get('q', '').strip()
    job_id  = request.args.get('job_id', '').strip()
    status  = request.args.get('status', '').strip()  # pass/fail
    limit   = int(request.args.get('limit', 100))

    conn    = get_connection()
    query   = """
        SELECT e.*, j.name as job_name
        FROM executions e JOIN jobs j ON e.job_id = j.id
        WHERE 1=1
    """
    params  = []

    if search:
        query += " AND (j.name LIKE ? OR e.stdout LIKE ? OR e.stderr LIKE ?)"
        s = f"%{search}%"
        params += [s, s, s]

    if job_id:
        query += " AND e.job_id = ?"
        params.append(job_id)

    if status == 'pass':
        query += " AND e.exit_code = 0"
    elif status == 'fail':
        query += " AND e.exit_code != 0"

    query += " ORDER BY e.started_at DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@executions_bp.route('/job/<int:job_id>', methods=['GET'])
@jwt_required()
def get_by_job(job_id):
    conn = get_connection()
    rows = conn.execute("""
        SELECT * FROM executions WHERE job_id=?
        ORDER BY started_at DESC LIMIT 50
    """, (job_id,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])