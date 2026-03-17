from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models.database import get_connection
import hashlib, os

auth_bp = Blueprint('auth', __name__)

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
    username = get_jwt_identity()
    conn = get_connection()
    user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    conn.close()
    return dict(user) if user else None

@auth_bp.route('/register', methods=['POST'])
def register():
    d        = request.json
    username = d.get('username', '').strip()
    password = d.get('password', '').strip()

    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    conn = get_connection()
    # First user gets admin role
    count    = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    role     = 'admin' if count == 0 else 'user'
    existing = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'error': 'Username already exists'}), 409

    conn.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
                 (username, hash_password(password), role))
    conn.commit()
    user = dict(conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone())
    conn.close()

    token = create_access_token(identity=username)
    return jsonify({'token': token, 'username': username, 'role': role}), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    d        = request.json
    username = d.get('username', '').strip()
    password = d.get('password', '').strip()

    conn = get_connection()
    user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    conn.close()

    if not user or not verify_password(user['password'], password):
        return jsonify({'error': 'Invalid credentials'}), 401

    token = create_access_token(identity=username)
    return jsonify({'token': token, 'username': username, 'role': user['role']})

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify({'username': user['username'], 'role': user['role']})

@auth_bp.route('/users', methods=['GET'])
@jwt_required()
def list_users():
    user = get_current_user()
    if not user or user['role'] != 'admin':
        return jsonify({'error': 'Admin only'}), 403
    conn = get_connection()
    users = conn.execute('SELECT id, username, role, created_at FROM users').fetchall()
    conn.close()
    return jsonify([dict(u) for u in users])

@auth_bp.route('/users/<int:uid>', methods=['DELETE'])
@jwt_required()
def delete_user(uid):
    user = get_current_user()
    if not user or user['role'] != 'admin':
        return jsonify({'error': 'Admin only'}), 403
    conn = get_connection()
    conn.execute('DELETE FROM users WHERE id=?', (uid,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'deleted'})