from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models.database import get_connection
from config import Config
from services.sample_jobs import seed_sample_jobs
import hashlib, os, time
from collections import defaultdict
import threading

auth_bp = Blueprint('auth', __name__)

# ── Rate limiter (in-memory) ──────────────────────────
_login_attempts = defaultdict(list)  # ip -> [timestamps]
_lock = threading.Lock()

MAX_ATTEMPTS = 5       # max failed attempts
WINDOW_SECS  = 300     # per 5 minutes
LOCKOUT_SECS = 900     # locked out for 15 minutes

def _get_ip():
    return request.headers.get('X-Forwarded-For', request.remote_addr or 'unknown').split(',')[0].strip()

def _check_rate_limit(ip):
    """Returns (allowed, retry_after_seconds)"""
    now = time.time()
    with _lock:
        attempts = _login_attempts[ip]
        # Remove old attempts outside window
        attempts = [t for t in attempts if now - t < LOCKOUT_SECS]
        _login_attempts[ip] = attempts

        recent = [t for t in attempts if now - t < WINDOW_SECS]
        if len(recent) >= MAX_ATTEMPTS:
            oldest_recent = min(recent)
            retry_after   = int(LOCKOUT_SECS - (now - oldest_recent))
            return False, retry_after

        return True, 0

def _record_attempt(ip):
    now = time.time()
    with _lock:
        _login_attempts[ip].append(now)

def _clear_attempts(ip):
    with _lock:
        _login_attempts[ip] = []

# ── Permissions per role ──────────────────────────────
ROLE_PERMISSIONS = {
    'admin': [
        'view_own_jobs', 'create_jobs', 'edit_jobs', 'delete_jobs',
        'view_all_jobs', 'manage_users', 'view_analytics',
        'manage_pipelines', 'backup_restore', 'manage_webhooks',
    ],
    'manager': [
        'view_own_jobs', 'create_jobs', 'edit_jobs', 'delete_jobs',
        'view_all_jobs', 'view_analytics',
        'manage_pipelines', 'manage_webhooks',
    ],
    'user': [
        'view_own_jobs', 'create_jobs', 'edit_jobs', 'delete_jobs',
        'manage_pipelines', 'manage_webhooks',
    ],
}

def has_permission(role, permission):
    return permission in ROLE_PERMISSIONS.get(role, [])

def hash_password(password):
    salt   = os.urandom(16).hex()
    hashed = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return f"{salt}:{hashed}"

def verify_password(stored, provided):
    try:
        salt, hashed = stored.split(':')
        return hashlib.sha256(f"{salt}{provided}".encode()).hexdigest() == hashed
    except:
        return False

def get_current_user():
    try:
        username = get_jwt_identity()
        conn = get_connection()
        user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        conn.close()
        return dict(user) if user else None
    except:
        return None

@auth_bp.route('/register', methods=['POST'])
def register():
    ip  = _get_ip()
    now = time.time()
    with _lock:
        reg_attempts = [t for t in _login_attempts.get(f'reg_{ip}', []) if now - t < 600]
        if len(reg_attempts) >= 3:
            return jsonify({'error': 'Too many registrations. Try again in 10 minutes.'}), 429
        _login_attempts[f'reg_{ip}'] = reg_attempts + [now]

    d          = request.json
    username   = d.get('username', '').strip()
    password   = d.get('password', '').strip()
    admin_code = d.get('admin_code', '').strip()

    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    if len(username) < 3:
        return jsonify({'error': 'Username must be at least 3 characters'}), 400

    conn = get_connection()
    existing = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'error': 'Username already taken'}), 409

    user_count = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if admin_code and Config.ADMIN_CODE and admin_code == Config.ADMIN_CODE:
        role = 'admin'
    elif user_count == 0:
        role = 'admin'
    else:
        role = 'user'

    conn.execute(
        'INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
        (username, hash_password(password), role)
    )
    conn.commit()

    # Seed sample jobs for first admin
    new_user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    conn.close()

    if role == 'admin':
        seed_sample_jobs(new_user['id'])

    token = create_access_token(identity=username)
    return jsonify({
        'token':       token,
        'username':    username,
        'role':        role,
        'permissions': ROLE_PERMISSIONS.get(role, []),
        'onboarded':   False
    }), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    ip = _get_ip()

    # Check rate limit
    allowed, retry_after = _check_rate_limit(ip)
    if not allowed:
        mins = retry_after // 60
        secs = retry_after % 60
        return jsonify({
            'error': f'Too many failed attempts. Try again in {mins}m {secs}s.',
            'retry_after': retry_after
        }), 429

    d        = request.json
    username = d.get('username', '').strip()
    password = d.get('password', '').strip()

    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400

    conn = get_connection()
    user = conn.execute(
        'SELECT * FROM users WHERE username=?', (username,)
    ).fetchone()
    conn.close()

    if not user or not verify_password(user['password'], password):
        _record_attempt(ip)   # ← record failed attempt
        # Don't reveal whether username exists
        return jsonify({'error': 'Invalid credentials'}), 401

    _clear_attempts(ip)        # ← reset on success
    token = create_access_token(identity=username)
    return jsonify({
        'token':       token,
        'username':    username,
        'role':        user['role'],
        'permissions': ROLE_PERMISSIONS.get(user['role'], []),
        'onboarded':   bool(user['onboarded'])
    })

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify({
        'username':    user['username'],
        'role':        user['role'],
        'permissions': ROLE_PERMISSIONS.get(user['role'], []),
        'onboarded':   bool(user['onboarded'])
    })

@auth_bp.route('/users', methods=['GET'])
@jwt_required()
def list_users():
    user = get_current_user()
    if not user or not has_permission(user['role'], 'manage_users'):
        return jsonify({'error': 'Permission denied'}), 403
    conn   = get_connection()
    users  = conn.execute(
        'SELECT id, username, role, created_at FROM users ORDER BY created_at'
    ).fetchall()
    conn.close()
    return jsonify([dict(u) for u in users])

@auth_bp.route('/users/<int:uid>/role', methods=['PUT'])
@jwt_required()
def update_role(uid):
    user = get_current_user()
    if not user or not has_permission(user['role'], 'manage_users'):
        return jsonify({'error': 'Permission denied'}), 403

    new_role = request.json.get('role', '').strip()
    if new_role not in ('admin', 'manager', 'user'):
        return jsonify({'error': 'Invalid role — must be admin, manager or user'}), 400

    conn = get_connection()
    target = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    if not target:
        conn.close()
        return jsonify({'error': 'User not found'}), 404

    # Prevent self-demotion
    if target['username'] == user['username'] and new_role != 'admin':
        conn.close()
        return jsonify({'error': "You can't change your own role"}), 400

    conn.execute('UPDATE users SET role=? WHERE id=?', (new_role, uid))
    conn.commit()
    conn.close()
    return jsonify({'id': uid, 'role': new_role})

@auth_bp.route('/users/<int:uid>', methods=['DELETE'])
@jwt_required()
def delete_user(uid):
    user = get_current_user()
    if not user or not has_permission(user['role'], 'manage_users'):
        return jsonify({'error': 'Permission denied'}), 403

    conn   = get_connection()
    target = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    if not target:
        conn.close()
        return jsonify({'error': 'User not found'}), 404
    if target['username'] == user['username']:
        conn.close()
        return jsonify({'error': "Can't delete yourself"}), 400

    conn.execute('DELETE FROM users WHERE id=?', (uid,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'deleted'})

@auth_bp.route('/permissions', methods=['GET'])
def get_permissions():
    """Public endpoint — returns role permission map"""
    return jsonify(ROLE_PERMISSIONS)
    
@auth_bp.route('/onboarding/complete', methods=['POST'])
@jwt_required()
def complete_onboarding():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    conn = get_connection()
    conn.execute('UPDATE users SET onboarded=1 WHERE id=?', (user['id'],))
    conn.commit()
    conn.close()
    return jsonify({'onboarded': True})

@auth_bp.route('/onboarding/reset/<int:uid>', methods=['POST'])
@jwt_required()
def reset_onboarding(uid):
    """Admin only — reset onboarding for a user"""
    user = get_current_user()
    if not user or not has_permission(user['role'], 'manage_users'):
        return jsonify({'error': 'Permission denied'}), 403
    conn = get_connection()
    conn.execute('UPDATE users SET onboarded=0 WHERE id=?', (uid,))
    conn.commit()
    conn.close()
    return jsonify({'onboarded': False})