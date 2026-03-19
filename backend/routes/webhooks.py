from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.database import get_connection
from services.executor import run_job
import secrets

webhooks_bp = Blueprint('webhooks', __name__)

def _get_user(username):
    conn = get_connection()
    user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    conn.close()
    return dict(user) if user else None

@webhooks_bp.route('/generate/<int:jid>', methods=['POST'])
@jwt_required()
def generate_webhook(jid):
    username = get_jwt_identity()
    user     = _get_user(username)
    conn     = get_connection()
    job      = conn.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone()
    if not job:
        conn.close()
        return jsonify({'error': 'Job not found'}), 404
    # BUG FIX: any user could generate webhooks for any job
    if user['role'] == 'user' and job['user_id'] != user['id']:
        conn.close()
        return jsonify({'error': 'Permission denied'}), 403

    secret = secrets.token_urlsafe(24)
    conn.execute('UPDATE jobs SET webhook_secret=? WHERE id=?', (secret, jid))
    conn.commit()
    conn.close()
    return jsonify({'webhook_secret': secret, 'job_id': jid})

@webhooks_bp.route('/trigger/<secret>', methods=['POST', 'GET'])
def trigger_webhook(secret):
    # Intentionally no auth — webhook URLs are the auth mechanism
    conn = get_connection()
    job  = conn.execute('SELECT * FROM jobs WHERE webhook_secret=?', (secret,)).fetchone()
    conn.close()

    if not job:
        return jsonify({'error': 'Invalid webhook secret'}), 404
    if not job['enabled']:
        return jsonify({'error': 'Job is disabled'}), 403

    result = run_job(dict(job), triggered_by='webhook')
    return jsonify({
        'job_id':       job['id'],
        'job_name':     job['name'],
        'exit_code':    result['exit_code'],
        'stdout':       result['stdout'][:500],
        'triggered_by': 'webhook'
    })

@webhooks_bp.route('/revoke/<int:jid>', methods=['DELETE'])
@jwt_required()
def revoke_webhook(jid):
    username = get_jwt_identity()
    user     = _get_user(username)
    conn     = get_connection()
    job      = conn.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone()
    if not job:
        conn.close()
        return jsonify({'error': 'Job not found'}), 404
    # BUG FIX: any user could revoke webhooks for any job
    if user['role'] == 'user' and job['user_id'] != user['id']:
        conn.close()
        return jsonify({'error': 'Permission denied'}), 403

    conn.execute('UPDATE jobs SET webhook_secret=NULL WHERE id=?', (jid,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Webhook revoked'})
