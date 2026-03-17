from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from models.database import get_connection
from services.scheduler import schedule_job, unschedule_job

jobs_bp = Blueprint('jobs', __name__)

def _row(row):
    return dict(row) if row else None

FIELDS = """name,command,job_type,http_url,http_method,http_headers,http_body,
            ssh_host,ssh_port,ssh_user,ssh_password,ssh_key_path,
            cron_expr,enabled,depends_on,retry_count,retry_delay,
            timeout_seconds,notify_on_fail,notify_on_recover"""

def _payload(d):
    return {
        'name':              d['name'],
        'command':           d.get('command', ''),
        'job_type':          d.get('job_type', 'shell'),
        'http_url':          d.get('http_url', ''),
        'http_method':       d.get('http_method', 'GET'),
        'http_headers':      d.get('http_headers', '{}'),
        'http_body':         d.get('http_body', ''),
        'ssh_host':          d.get('ssh_host', ''),
        'ssh_port':          d.get('ssh_port', 22),
        'ssh_user':          d.get('ssh_user', ''),
        'ssh_password':      d.get('ssh_password', ''),
        'ssh_key_path':      d.get('ssh_key_path', ''),
        'cron_expr':         d['cron_expr'],
        'enabled':           d.get('enabled', 1),
        'depends_on':        d.get('depends_on') or None,
        'retry_count':       d.get('retry_count', 0),
        'retry_delay':       d.get('retry_delay', 60),
        'timeout_seconds':   d.get('timeout_seconds', 0),
        'notify_on_fail':    d.get('notify_on_fail', 0),
        'notify_on_recover': d.get('notify_on_recover', 0),
    }

@jobs_bp.route('/', methods=['GET'])
@jwt_required()
def get_jobs():
    conn = get_connection()
    rows = conn.execute('SELECT * FROM jobs ORDER BY created_at DESC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@jobs_bp.route('/', methods=['POST'])
@jwt_required()
def create_job():
    p = _payload(request.json)
    conn = get_connection()
    cur  = conn.execute(f"""
        INSERT INTO jobs ({FIELDS})
        VALUES (:name,:command,:job_type,:http_url,:http_method,:http_headers,:http_body,
                :ssh_host,:ssh_port,:ssh_user,:ssh_password,:ssh_key_path,
                :cron_expr,:enabled,:depends_on,:retry_count,:retry_delay,
                :timeout_seconds,:notify_on_fail,:notify_on_recover)
    """, p)
    conn.commit()
    job = _row(conn.execute('SELECT * FROM jobs WHERE id=?', (cur.lastrowid,)).fetchone())
    conn.close()
    if job and job['enabled']:
        schedule_job(job)
    return jsonify(job), 201

@jobs_bp.route('/<int:jid>', methods=['PUT'])
@jwt_required()
def update_job(jid):
    p = {**_payload(request.json), 'id': jid}
    conn = get_connection()
    conn.execute("""
        UPDATE jobs SET name=:name,command=:command,job_type=:job_type,
        http_url=:http_url,http_method=:http_method,http_headers=:http_headers,
        http_body=:http_body,ssh_host=:ssh_host,ssh_port=:ssh_port,
        ssh_user=:ssh_user,ssh_password=:ssh_password,ssh_key_path=:ssh_key_path,
        cron_expr=:cron_expr,enabled=:enabled,depends_on=:depends_on,
        retry_count=:retry_count,retry_delay=:retry_delay,
        timeout_seconds=:timeout_seconds,
        notify_on_fail=:notify_on_fail,notify_on_recover=:notify_on_recover
        WHERE id=:id
    """, p)
    conn.commit()
    job = _row(conn.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone())
    conn.close()
    if not job:
        return jsonify({'error': 'Not found'}), 404
    unschedule_job(jid)
    if job['enabled']:
        schedule_job(job)
    return jsonify(job)

@jobs_bp.route('/<int:jid>', methods=['DELETE'])
@jwt_required()
def delete_job(jid):
    unschedule_job(jid)
    conn = get_connection()
    conn.execute('DELETE FROM jobs WHERE id=?', (jid,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'deleted'})

@jobs_bp.route('/<int:jid>/toggle', methods=['POST'])
@jwt_required()
def toggle_job(jid):
    conn = get_connection()
    job  = _row(conn.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone())
    if not job:
        conn.close()
        return jsonify({'error': 'Not found'}), 404
    new = 0 if job['enabled'] else 1
    conn.execute('UPDATE jobs SET enabled=? WHERE id=?', (new, jid))
    conn.commit()
    conn.close()
    if new: schedule_job({**job, 'enabled': 1})
    else:   unschedule_job(jid)
    return jsonify({'enabled': new})

@jobs_bp.route('/<int:jid>/run', methods=['POST'])
@jwt_required()
def run_now(jid):
    conn = get_connection()
    job  = _row(conn.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone())
    conn.close()
    if not job:
        return jsonify({'error': 'Not found'}), 404
    from services.executor import run_job
    result = run_job(job, triggered_by='manual')
    return jsonify(result)