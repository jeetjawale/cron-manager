import json
import time

import bcrypt
from config import Config
from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from models.database import get_connection
from services.sample_jobs import seed_sample_jobs

auth_bp = Blueprint("auth", __name__)

MAX_ATTEMPTS = 5
WINDOW_SECS = 300
LOCKOUT_SECS = 900


def _get_ip():
    return (
        request.headers.get("X-Forwarded-For", request.remote_addr or "unknown")
        .split(",")[0]
        .strip()
    )


def _check_rate_limit(ip):
    now = time.time()
    conn = get_connection()
    row = conn.execute(
        "SELECT timestamps FROM login_attempts WHERE ip=?", (ip,)
    ).fetchone()
    conn.close()
    attempts = json.loads(row["timestamps"]) if row else []
    attempts = [t for t in attempts if now - t < LOCKOUT_SECS]
    recent = [t for t in attempts if now - t < WINDOW_SECS]
    if len(recent) >= MAX_ATTEMPTS:
        return False, int(LOCKOUT_SECS - (now - min(recent)))
    return True, 0


def _record_attempt(ip):
    now = time.time()
    conn = get_connection()
    row = conn.execute(
        "SELECT timestamps FROM login_attempts WHERE ip=?", (ip,)
    ).fetchone()
    attempts = json.loads(row["timestamps"]) if row else []
    attempts = [t for t in attempts if now - t < LOCKOUT_SECS] + [now]
    conn.execute(
        "INSERT OR REPLACE INTO login_attempts (ip, timestamps) VALUES (?, ?)",
        (ip, json.dumps(attempts)),
    )
    conn.commit()
    conn.close()


def _clear_attempts(ip):
    conn = get_connection()
    conn.execute("DELETE FROM login_attempts WHERE ip=?", (ip,))
    conn.commit()
    conn.close()


ROLE_PERMISSIONS = {
    "admin": [
        "view_own_jobs",
        "create_jobs",
        "edit_jobs",
        "delete_jobs",
        "view_all_jobs",
        "manage_users",
        "view_analytics",
        "manage_pipelines",
        "backup_restore",
        "manage_webhooks",
    ],
    "manager": [
        "view_own_jobs",
        "create_jobs",
        "edit_jobs",
        "delete_jobs",
        "view_all_jobs",
        "view_analytics",
        "manage_pipelines",
        "manage_webhooks",
    ],
    "user": [
        "view_own_jobs",
        "create_jobs",
        "edit_jobs",
        "delete_jobs",
        "manage_pipelines",
        "manage_webhooks",
    ],
}


def has_permission(role, permission):
    return permission in ROLE_PERMISSIONS.get(role, [])


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(stored, provided):
    try:
        return bcrypt.checkpw(provided.encode(), stored.encode())
    except Exception:
        return False


def get_current_user():
    try:
        username = get_jwt_identity()
        conn = get_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username=?", (username,)
        ).fetchone()
        conn.close()
        return dict(user) if user else None
    except Exception:
        return None


@auth_bp.route("/register", methods=["POST"])
def register():
    ip = _get_ip()
    now = time.time()

    # Rate-limit registrations
    conn_rl = get_connection()
    row_rl = conn_rl.execute(
        "SELECT timestamps FROM login_attempts WHERE ip=?", (f"reg_{ip}",)
    ).fetchone()
    reg_attempts = [
        t for t in (json.loads(row_rl["timestamps"]) if row_rl else []) if now - t < 600
    ]
    if len(reg_attempts) >= 3:
        conn_rl.close()
        return jsonify(
            {"error": "Too many registrations. Try again in 10 minutes."}
        ), 429
    conn_rl.execute(
        "INSERT OR REPLACE INTO login_attempts (ip, timestamps) VALUES (?, ?)",
        (f"reg_{ip}", json.dumps(reg_attempts + [now])),
    )
    conn_rl.commit()
    conn_rl.close()

    # BUG FIX: request.json can be None if Content-Type not set
    d = request.json or {}
    username = d.get("username", "").strip()
    password = d.get("password", "").strip()
    admin_code = d.get("admin_code", "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400

    conn = get_connection()
    existing = conn.execute(
        "SELECT id FROM users WHERE username=?", (username,)
    ).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": "Username already taken"}), 409

    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if admin_code and Config.ADMIN_CODE and admin_code == Config.ADMIN_CODE:
        role = "admin"
    elif user_count == 0:
        role = "admin"
    else:
        role = "user"

    conn.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        (username, hash_password(password), role),
    )
    conn.commit()

    new_user = conn.execute(
        "SELECT * FROM users WHERE username=?", (username,)
    ).fetchone()
    conn.close()

    if role == "admin":
        seed_sample_jobs(new_user["id"])

    token = create_access_token(identity=username)
    return jsonify(
        {
            "token": token,
            "username": username,
            "role": role,
            "permissions": ROLE_PERMISSIONS.get(role, []),
            "onboarded": False,
        }
    ), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    ip = _get_ip()
    allowed, retry_after = _check_rate_limit(ip)
    if not allowed:
        mins = retry_after // 60
        secs = retry_after % 60
        return jsonify(
            {
                "error": f"Too many failed attempts. Try again in {mins}m {secs}s.",
                "retry_after": retry_after,
            }
        ), 429

    # BUG FIX: request.json can be None
    d = request.json or {}
    username = d.get("username", "").strip()
    password = d.get("password", "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()

    if not user or not verify_password(user["password"], password):
        _record_attempt(ip)
        return jsonify({"error": "Invalid credentials"}), 401

    _clear_attempts(ip)
    token = create_access_token(identity=username)
    return jsonify(
        {
            "token": token,
            "username": username,
            "role": user["role"],
            "permissions": ROLE_PERMISSIONS.get(user["role"], []),
            "onboarded": bool(user["onboarded"]),
        }
    )


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(
        {
            "username": user["username"],
            "role": user["role"],
            "permissions": ROLE_PERMISSIONS.get(user["role"], []),
            "onboarded": bool(user["onboarded"]),
            "email": user["email"] or "",
            "telegram_chat_id": user["telegram_chat_id"] or "",
        }
    )


@auth_bp.route("/me/notifications", methods=["GET"])
@jwt_required()
def get_notification_settings():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({
        "email": user["email"] or "",
        "telegram_chat_id": user["telegram_chat_id"] or "",
    })


@auth_bp.route("/me/notifications", methods=["PUT"])
@jwt_required()
def update_notification_settings():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    d = request.json or {}
    email = d.get("email", "").strip()
    telegram_chat_id = d.get("telegram_chat_id", "").strip()

    # Basic email format check
    if email and "@" not in email:
        return jsonify({"error": "Invalid email address"}), 400

    conn = get_connection()
    conn.execute(
        "UPDATE users SET email=?, telegram_chat_id=? WHERE id=?",
        (email, telegram_chat_id, user["id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"email": email, "telegram_chat_id": telegram_chat_id})


@auth_bp.route("/users", methods=["GET"])
@jwt_required()
def list_users():
    user = get_current_user()
    if not user or not has_permission(user["role"], "manage_users"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    users = conn.execute(
        "SELECT id, username, role, created_at FROM users ORDER BY created_at"
    ).fetchall()
    conn.close()
    return jsonify([dict(u) for u in users])


@auth_bp.route("/users/<int:uid>/role", methods=["PUT"])
@jwt_required()
def update_role(uid):
    user = get_current_user()
    if not user or not has_permission(user["role"], "manage_users"):
        return jsonify({"error": "Permission denied"}), 403

    # BUG FIX: request.json can be None
    new_role = (request.json or {}).get("role", "").strip()
    if new_role not in ("admin", "manager", "user"):
        return jsonify({"error": "Invalid role — must be admin, manager or user"}), 400

    conn = get_connection()
    target = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not target:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if target["username"] == user["username"] and new_role != "admin":
        conn.close()
        return jsonify({"error": "You can't change your own role"}), 400

    conn.execute("UPDATE users SET role=? WHERE id=?", (new_role, uid))
    conn.commit()
    conn.close()
    return jsonify({"id": uid, "role": new_role})


@auth_bp.route("/users/<int:uid>", methods=["DELETE"])
@jwt_required()
def delete_user(uid):
    user = get_current_user()
    if not user or not has_permission(user["role"], "manage_users"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    target = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not target:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if target["username"] == user["username"]:
        conn.close()
        return jsonify({"error": "Can't delete yourself"}), 400

    # BUG FIX: orphaned jobs left behind — reassign to NULL (or you could cascade delete)
    conn.execute("UPDATE jobs SET user_id=NULL WHERE user_id=?", (uid,))
    conn.execute("UPDATE pipelines SET user_id=NULL WHERE user_id=?", (uid,))
    conn.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    return jsonify({"message": "deleted"})


@auth_bp.route("/permissions", methods=["GET"])
def get_permissions():
    return jsonify(ROLE_PERMISSIONS)


@auth_bp.route("/onboarding/complete", methods=["POST"])
@jwt_required()
def complete_onboarding():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    conn.execute("UPDATE users SET onboarded=1 WHERE id=?", (user["id"],))
    conn.commit()
    conn.close()
    return jsonify({"onboarded": True})


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]
    exp = get_jwt()["exp"]
    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO token_blocklist (jti, expires_at) VALUES (?, ?)",
        (jti, exp),
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Logged out"})


@auth_bp.route("/onboarding/reset/<int:uid>", methods=["POST"])
@jwt_required()
def reset_onboarding(uid):
    user = get_current_user()
    if not user or not has_permission(user["role"], "manage_users"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    conn.execute("UPDATE users SET onboarded=0 WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    return jsonify({"onboarded": False})
