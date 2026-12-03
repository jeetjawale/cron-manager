import json
import logging
import time
from datetime import datetime, timezone

import bcrypt
from config import Config
from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    verify_jwt_in_request,
)
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import (
    ROLE_PERMISSIONS,
    auth_required,
    clear_user_cache,
    get_current_user_from_jwt,
    get_request_user,
    get_user_by_username,
    request_has_permission,
)
from services.auth_tokens import (
    issue_refresh_token,
    revoke_refresh_token,
    rotate_refresh_token,
)
from services.notifier import notify_user
from services.sample_jobs import seed_sample_jobs
from services.security import (
    _hash_secret,
    consume_invite,
    consume_password_reset_token,
    create_api_key,
    create_invite,
    issue_password_reset_token,
    list_api_keys,
    list_invites,
    log_password_reset_attempt,
    revoke_api_key,
    revoke_invite,
    validate_password,
)

log = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)

MAX_ATTEMPTS = 5
WINDOW_SECS = 300
LOCKOUT_SECS = 900


def _get_ip():
    # ProxyFix middleware (configured in app.py) sets request.remote_addr
    # to the real client IP from the trusted proxy's X-Forwarded-For entry.
    # Do NOT read X-Forwarded-For directly — it is trivially spoofable.
    return request.remote_addr or "unknown"


def _get_user_agent():
    return request.headers.get("User-Agent", "unknown")


def _check_rate_limit(ip):
    now = time.time()
    conn = get_connection()
    row = conn.execute("SELECT timestamps FROM login_attempts WHERE ip=?", (ip,)).fetchone()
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
    row = conn.execute("SELECT timestamps FROM login_attempts WHERE ip=?", (ip,)).fetchone()
    attempts = json.loads(row["timestamps"]) if row else []
    attempts = [t for t in attempts if now - t < LOCKOUT_SECS] + [now]
    conn.execute(
        """
        INSERT INTO login_attempts (ip, timestamps) VALUES (?, ?)
        ON CONFLICT (ip) DO UPDATE SET timestamps = EXCLUDED.timestamps
        """,
        (ip, json.dumps(attempts)),
    )
    conn.commit()
    conn.close()
    clear_user_cache()


def _clear_attempts(ip):
    conn = get_connection()
    conn.execute("DELETE FROM login_attempts WHERE ip=?", (ip,))
    conn.commit()
    conn.close()
    clear_user_cache()


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(stored, provided):
    try:
        return bcrypt.checkpw(provided.encode(), stored.encode())
    except Exception:
        return False


def get_current_user():
    user = get_request_user()
    if user:
        return user
    try:
        return get_current_user_from_jwt()
    except Exception:
        return None


def _make_auth_payload(user):
    return {
        "token": create_access_token(identity=user["username"]),
        "username": user["username"],
        "role": user["role"],
        "permissions": ROLE_PERMISSIONS.get(user["role"], []),
        "onboarded": bool(user["onboarded"]),
    }


def _set_refresh_cookie(response, refresh_token, expires_at):
    response.set_cookie(
        Config.REFRESH_TOKEN_COOKIE_NAME,
        refresh_token,
        max_age=max(0, expires_at - int(time.time())),
        httponly=True,
        secure=Config.COOKIE_SECURE,
        samesite="Lax",
        path="/api/auth",
    )


def _clear_refresh_cookie(response):
    response.set_cookie(
        Config.REFRESH_TOKEN_COOKIE_NAME,
        "",
        max_age=0,
        expires=0,
        httponly=True,
        secure=Config.COOKIE_SECURE,
        samesite="Lax",
        path="/api/auth",
    )


def _resolve_registration_role(user_count, invite_token, bootstrap_token):
    if user_count == 0:
        expected_bootstrap = Config.INITIAL_ADMIN_BOOTSTRAP_TOKEN
        if not expected_bootstrap:
            return (
                None,
                None,
                (
                    jsonify(
                        {
                            "error": (
                                "Initial admin bootstrap is disabled. Configure "
                                "INITIAL_ADMIN_BOOTSTRAP_TOKEN and register with bootstrap_token."
                            )
                        }
                    ),
                    403,
                ),
            )
        if bootstrap_token != expected_bootstrap:
            return (
                None,
                None,
                (
                    jsonify(
                        {"error": "Valid bootstrap_token is required for the initial admin account"}
                    ),
                    403,
                ),
            )
        return "admin", None, None

    invite = consume_invite(invite_token) if invite_token else None
    if invite_token and not invite:
        return None, None, (jsonify({"error": "Invite token is invalid or expired"}), 400)
    return (invite["role"] if invite else "user"), invite, None


@auth_bp.route("/register", methods=["POST"])
def register():
    ip = _get_ip()
    now = time.time()

    # BUG FIX: request.json can be None if Content-Type not set
    d = request.json or {}
    username = d.get("username", "").strip()
    password = d.get("password", "").strip()
    invite_token = d.get("invite_token", "").strip()
    bootstrap_token = d.get("bootstrap_token", "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400
    password_error = validate_password(password)
    if password_error:
        return jsonify({"error": password_error}), 400
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400

    conn = get_connection()
    # Serialize first-user registration so concurrent bootstrap attempts
    # cannot create multiple admin accounts.
    conn.execute("LOCK TABLE users IN EXCLUSIVE MODE")
    existing = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": "Username already taken"}), 409

    # Rate-limit completed registrations per IP. Validation failures and
    # duplicate usernames should not consume the quota.
    row_rl = conn.execute(
        "SELECT timestamps FROM login_attempts WHERE ip=?", (f"reg_{ip}",)
    ).fetchone()
    reg_attempts = [
        t for t in (json.loads(row_rl["timestamps"]) if row_rl else []) if now - t < 600
    ]
    if len(reg_attempts) >= 3:
        conn.close()
        return jsonify({"error": "Too many registrations. Try again in 10 minutes."}), 429

    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    role, invite, registration_error = _resolve_registration_role(
        user_count, invite_token, bootstrap_token
    )
    if registration_error:
        conn.close()
        return registration_error

    # Check invite validity BEFORE inserting user (BUG-005 fix)
    if invite:
        # Verify invite can be redeemed before creating user
        invite_valid = conn.execute(
            "SELECT id FROM invites WHERE id=? AND redeemed_at IS NULL AND revoked_at IS NULL",
            (invite["id"],),
        ).fetchone()
        if not invite_valid:
            conn.close()
            return jsonify({"error": "Invite token is invalid or already used"}), 409

    cur = conn.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        (username, hash_password(password), role),
    )
    user_id = cur.lastrowid

    conn.execute(
        """
        INSERT INTO login_attempts (ip, timestamps) VALUES (?, ?)
        ON CONFLICT (ip) DO UPDATE SET timestamps = EXCLUDED.timestamps
        """,
        (f"reg_{ip}", json.dumps(reg_attempts + [now])),
    )

    if invite:
        # Now redeem the invite within same transaction
        conn.execute(
            "UPDATE invites SET redeemed_at=CURRENT_TIMESTAMP, redeemed_by_user_id=? WHERE id=?",
            (user_id, invite["id"]),
        )

    conn.commit()

    new_user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()

    seed_sample_jobs(new_user["id"])

    refresh_token, refresh_expires_at = issue_refresh_token(new_user["id"])
    response = jsonify(_make_auth_payload(dict(new_user)))
    _set_refresh_cookie(response, refresh_token, refresh_expires_at)
    record_audit_event(
        "user.registered",
        "user",
        actor=dict(new_user),
        target_id=new_user["id"],
        target_name=username,
        details={
            "role": role,
            "invite_id": invite["id"] if invite else None,
            "bootstrap_admin": role == "admin" and invite is None,
        },
    )
    response.status_code = 201
    return response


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
    refresh_token, refresh_expires_at = issue_refresh_token(user["id"])
    response = jsonify(_make_auth_payload(dict(user)))
    _set_refresh_cookie(response, refresh_token, refresh_expires_at)
    record_audit_event(
        "auth.logged_in",
        "session",
        actor=dict(user),
        target_name=username,
    )
    return response


@auth_bp.route("/refresh", methods=["POST"])
def refresh():
    raw_token = request.cookies.get(Config.REFRESH_TOKEN_COOKIE_NAME, "")

    # Capture the current access token's JTI before rotation so we can blocklist it.
    # Blocklisting prevents replay with a stolen refresh token: even if an attacker
    # uses the refresh token after the legitimate user already refreshed, the old
    # access token is immediately invalidated.
    try:
        verify_jwt_in_request(optional=True)
        old_jwt = get_jwt()
        old_jti = old_jwt.get("jti") if old_jwt else None
    except Exception:
        old_jti = None

    user, refresh_token, refresh_expires_at = rotate_refresh_token(raw_token)
    if not user:
        response = jsonify({"error": "Refresh token invalid or expired"})
        _clear_refresh_cookie(response)
        response.status_code = 401
        return response

    # Blocklist the old access token JTI to prevent replay attacks
    if old_jti:
        try:
            conn = get_connection()
            conn.execute(
                """
                INSERT INTO token_blocklist (jti, expires_at) VALUES (?, ?)
                ON CONFLICT (jti) DO NOTHING
                """,
                (old_jti, old_jwt.get("exp")),
            )
            conn.commit()
            conn.close()
            record_audit_event(
                "token.replay_blocklisted",
                "token",
                actor=user,
                details={"old_jti": old_jti, "old_exp": old_jwt.get("exp")},
            )
        except Exception:
            pass  # Non-critical: blocklist failure shouldn't break the refresh

    response = jsonify(_make_auth_payload(user))
    _set_refresh_cookie(response, refresh_token, refresh_expires_at)
    return response


@auth_bp.route("/me", methods=["GET"])
@auth_required()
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
@auth_required()
def get_notification_settings():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(
        {
            "email": user["email"] or "",
            "telegram_chat_id": user["telegram_chat_id"] or "",
        }
    )


@auth_bp.route("/me/notifications", methods=["PUT"])
@auth_required()
def update_notification_settings():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    d = request.json or {}
    email = d.get("email", "").strip()
    telegram_chat_id = d.get("telegram_chat_id", "").strip()

    # BUG-010 fix: Improved email validation
    if email:
        import re

        email_pattern = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
        if not email_pattern.match(email):
            return jsonify({"error": "Invalid email address format"}), 400
        # Additional check: must have @ and domain with at least one dot
        if "@" not in email or "." not in email.split("@")[-1]:
            return jsonify({"error": "Invalid email address format"}), 400

    conn = get_connection()
    conn.execute(
        "UPDATE users SET email=?, telegram_chat_id=? WHERE id=?",
        (email, telegram_chat_id, user["id"]),
    )
    conn.commit()
    conn.close()
    clear_user_cache()
    record_audit_event(
        "user.notification_settings_updated",
        "user",
        actor=user,
        target_id=user["id"],
        target_name=user["username"],
        details={
            "email_configured": bool(email),
            "telegram_configured": bool(telegram_chat_id),
        },
    )
    return jsonify({"email": email, "telegram_chat_id": telegram_chat_id})


@auth_bp.route("/users", methods=["GET"])
@auth_required()
def list_users():
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    users = conn.execute(
        "SELECT id, username, role, created_at FROM users ORDER BY created_at"
    ).fetchall()
    conn.close()
    return jsonify([dict(u) for u in users])


@auth_bp.route("/users/<int:uid>/role", methods=["PUT"])
@auth_required()
def update_role(uid):
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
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
    clear_user_cache()
    record_audit_event(
        "user.role_updated",
        "user",
        actor=user,
        target_id=uid,
        target_name=target["username"],
        details={"from": target["role"], "to": new_role},
    )
    return jsonify({"id": uid, "role": new_role})


@auth_bp.route("/users/<int:uid>", methods=["DELETE"])
@auth_required()
def delete_user(uid):
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    target = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not target:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if target["username"] == user["username"]:
        conn.close()
        return jsonify({"error": "Can't delete yourself"}), 400

    transferred_jobs = conn.execute(
        "SELECT COUNT(*) FROM jobs WHERE user_id=?",
        (uid,),
    ).fetchone()[0]
    transferred_pipelines = conn.execute(
        "SELECT COUNT(*) FROM pipelines WHERE user_id=?",
        (uid,),
    ).fetchone()[0]
    transferred_nodes = conn.execute(
        "SELECT COUNT(*) FROM nodes WHERE user_id=?",
        (uid,),
    ).fetchone()[0]

    # Preserve owned resources under the deleting admin instead of leaving orphaned records.
    conn.execute("UPDATE jobs SET user_id=? WHERE user_id=?", (user["id"], uid))
    conn.execute("UPDATE pipelines SET user_id=? WHERE user_id=?", (user["id"], uid))
    conn.execute("UPDATE nodes SET user_id=? WHERE user_id=?", (user["id"], uid))
    conn.execute("DELETE FROM refresh_tokens WHERE user_id=?", (uid,))
    conn.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    clear_user_cache()
    record_audit_event(
        "user.deleted",
        "user",
        actor=user,
        target_id=uid,
        target_name=target["username"],
        details={
            "role": target["role"],
            "transferred_jobs": transferred_jobs,
            "transferred_pipelines": transferred_pipelines,
            "transferred_nodes": transferred_nodes,
            "transferred_to_user_id": user["id"],
            "transferred_to_username": user["username"],
        },
    )
    return jsonify({"message": "deleted"})


@auth_bp.route("/permissions", methods=["GET"])
def get_permissions():
    return jsonify(ROLE_PERMISSIONS)


@auth_bp.route("/onboarding/complete", methods=["POST"])
@auth_required()
def complete_onboarding():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    conn.execute("UPDATE users SET onboarded=1 WHERE id=?", (user["id"],))
    conn.commit()
    conn.close()
    clear_user_cache()
    record_audit_event(
        "user.onboarding_completed",
        "user",
        actor=user,
        target_id=user["id"],
        target_name=user["username"],
    )
    return jsonify({"onboarded": True})


@auth_bp.route("/logout", methods=["POST"])
def logout():
    actor = None
    try:
        verify_jwt_in_request(optional=True)
        actor = get_current_user()
        jwt_payload = get_jwt()
        if jwt_payload and jwt_payload.get("jti") and jwt_payload.get("exp"):
            conn = get_connection()
            conn.execute(
                """
                INSERT INTO token_blocklist (jti, expires_at) VALUES (?, ?)
                ON CONFLICT (jti) DO NOTHING
                """,
                (jwt_payload["jti"], jwt_payload["exp"]),
            )
            conn.commit()
            conn.close()
    except Exception:
        actor = None

    revoke_refresh_token(request.cookies.get(Config.REFRESH_TOKEN_COOKIE_NAME, ""))
    response = jsonify({"message": "Logged out"})
    _clear_refresh_cookie(response)
    if actor:
        record_audit_event(
            "auth.logged_out",
            "session",
            actor=actor,
            target_name=actor["username"],
        )
    return response


@auth_bp.route("/onboarding/reset/<int:uid>", methods=["POST"])
@auth_required()
def reset_onboarding(uid):
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    conn.execute("UPDATE users SET onboarded=0 WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    clear_user_cache()
    record_audit_event(
        "user.onboarding_reset",
        "user",
        actor=user,
        target_id=uid,
    )
    return jsonify({"onboarded": False})


@auth_bp.route("/invites", methods=["GET"])
@auth_required()
def get_invites():
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403
    return jsonify(list_invites())


@auth_bp.route("/invites", methods=["POST"])
@auth_required()
def create_invite_route():
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403

    data = request.json or {}
    role = (data.get("role") or "user").strip()
    if role not in ("admin", "manager", "user"):
        return jsonify({"error": "Invalid role"}), 400
    try:
        expires_hours = int(data.get("expires_hours", 72))
    except (TypeError, ValueError):
        return jsonify({"error": "expires_hours must be an integer"}), 400
    if expires_hours < 1:
        return jsonify({"error": "expires_hours must be at least 1"}), 400
    token, invite = create_invite(
        role=role,
        created_by_user_id=user["id"],
        email=(data.get("email") or "").strip(),
        note=(data.get("note") or "").strip(),
        expires_hours=expires_hours,
    )
    record_audit_event(
        "invite.created",
        "invite",
        actor=user,
        target_id=invite["id"],
        target_name=role,
        details={"role": role, "expires_at": invite["expires_at"]},
    )
    return jsonify({**invite, "token": token}), 201


@auth_bp.route("/invites/<int:invite_id>", methods=["DELETE"])
@auth_required()
def revoke_invite_route(invite_id):
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403
    invite = revoke_invite(invite_id)
    if not invite:
        return jsonify({"error": "Invite not found"}), 404
    record_audit_event(
        "invite.revoked",
        "invite",
        actor=user,
        target_id=invite_id,
        target_name=invite.get("role"),
    )
    return jsonify({"message": "revoked"})


@auth_bp.route("/api-keys", methods=["GET"])
@auth_required()
def get_api_keys():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(list_api_keys(user["id"]))


@auth_bp.route("/api-keys", methods=["POST"])
@auth_required()
def create_api_key_route():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.json or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    requested_permissions = data.get("permissions") or []
    allowed_permissions = set(ROLE_PERMISSIONS.get(user["role"], []))
    safe_permissions = [perm for perm in requested_permissions if perm in allowed_permissions]
    raw_key, row = create_api_key(
        user_id=user["id"],
        name=name,
        permissions=safe_permissions,
        expires_days=data.get("expires_days"),
    )
    try:
        row["permissions"] = json.loads(row.get("permissions") or "[]")
    except Exception:
        row["permissions"] = []
    record_audit_event(
        "api_key.created",
        "api_key",
        actor=user,
        target_id=row["id"],
        target_name=name,
        details={"permissions": safe_permissions},
    )
    return jsonify({"api_key": raw_key, "meta": row}), 201


@auth_bp.route("/api-keys/<int:key_id>", methods=["DELETE"])
@auth_required()
def revoke_api_key_route(key_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    row = revoke_api_key(key_id, user_id=user["id"])
    if not row:
        return jsonify({"error": "API key not found"}), 404
    record_audit_event(
        "api_key.revoked",
        "api_key",
        actor=user,
        target_id=key_id,
        target_name=row.get("name"),
    )
    return jsonify({"message": "revoked"})


@auth_bp.route("/sessions", methods=["GET"])
@auth_required()
def list_sessions():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT id, created_at, last_used_at, expires_at, revoked_at
        FROM refresh_tokens
        WHERE user_id=?
        ORDER BY created_at DESC, id DESC
        """,
        (user["id"],),
    ).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@auth_bp.route("/sessions/<int:session_id>", methods=["DELETE"])
@auth_required()
def revoke_session(session_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM refresh_tokens WHERE id=? AND user_id=?",
        (session_id, user["id"]),
    ).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Session not found"}), 404
    conn.execute(
        "UPDATE refresh_tokens SET revoked_at=CURRENT_TIMESTAMP WHERE id=? AND revoked_at IS NULL",
        (session_id,),
    )
    conn.commit()
    conn.close()
    clear_user_cache()
    record_audit_event(
        "session.revoked",
        "session",
        actor=user,
        target_id=session_id,
        target_name=user["username"],
    )
    return jsonify({"message": "revoked"})


@auth_bp.route("/password/change", methods=["POST"])
@auth_required()
def change_password():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.json or {}
    current_password = (data.get("current_password") or "").strip()
    new_password = (data.get("new_password") or "").strip()
    if not verify_password(user["password"], current_password):
        return jsonify({"error": "Current password is incorrect"}), 400
    password_error = validate_password(new_password)
    if password_error:
        return jsonify({"error": password_error}), 400

    conn = get_connection()
    jwt_payload = get_jwt()
    conn.execute(
        "UPDATE users SET password=? WHERE id=?",
        (hash_password(new_password), user["id"]),
    )
    conn.execute("DELETE FROM refresh_tokens WHERE user_id=?", (user["id"],))
    if jwt_payload and jwt_payload.get("jti") and jwt_payload.get("exp"):
        conn.execute(
            """
            INSERT INTO token_blocklist (jti, expires_at) VALUES (?, ?)
            ON CONFLICT (jti) DO NOTHING
            """,
            (jwt_payload["jti"], jwt_payload["exp"]),
        )
    conn.commit()
    conn.close()
    clear_user_cache()
    record_audit_event(
        "user.password_changed",
        "user",
        actor=user,
        target_id=user["id"],
        target_name=user["username"],
    )
    response = jsonify({"message": "Password updated", "reauth_required": True})
    _clear_refresh_cookie(response)
    return response


@auth_bp.route("/password-reset/request", methods=["POST"])
def request_password_reset():
    """Request a password reset token.

    BUG-003: Implements rate limiting and security measures.
    """
    data = request.json or {}
    username = (data.get("username") or "").strip()
    ip = _get_ip()
    user_agent = _get_user_agent()

    if not username:
        return jsonify({"error": "Username is required"}), 400

    user = get_user_by_username(username)
    if not user:
        # Return same message to prevent username enumeration
        return jsonify({"message": "If the account exists, a reset token has been issued"})

    # BUG-003: Issue token with IP tracking for rate limiting
    raw_token, _token_id = issue_password_reset_token(user["id"], ip_address=ip)

    if raw_token is None:
        # Rate limited
        log.warning("Password reset rate limited for user %s from IP %s", username, ip)
        return jsonify(
            {
                "message": "If the account exists, a reset token has been issued",
                "warning": "Too many reset attempts. Please wait 1 hour before trying again.",
            }
        ), 429

    delivered = False
    if not Config.PASSWORD_RESET_DEBUG_TOKENS:
        try:
            reset_url = (
                f"{Config.FRONTEND_URL.rstrip('/')}/?reset_token={raw_token}"
                if Config.FRONTEND_URL
                else None
            )
            # BUG-003: Clearer message about token expiration (15 minutes)
            delivered = notify_user(
                (
                    "CronManager Password Reset\n\n"
                    f"Username: {user['username']}\n"
                    f"A password reset has been requested for your account.\n\n"
                    + (
                        f"Open this reset link: {reset_url}\n\n"
                        if reset_url
                        else "Use the configured secure recovery channel to complete the reset.\n\n"
                    )
                    + "This token will expire in 15 minutes.\n"
                    f"If you did not request this reset, please ignore this message "
                    f"and ensure your account is secure.\n\n"
                    f"Request IP: {ip}\n"
                    f"Time: {datetime.now(timezone.utc).isoformat()}"
                ),
                user,
                allow_global_fallback=False,
            )
        except Exception as e:
            log.error("Failed to send password reset notification: %s", e)
            delivered = False

    record_audit_event(
        "user.password_reset_requested",
        "user",
        actor=user,
        target_id=user["id"],
        target_name=user["username"],
        details={"ip": ip, "user_agent": user_agent},
    )

    payload = {
        "message": (
            "Password reset token generated"
            if Config.PASSWORD_RESET_DEBUG_TOKENS
            else "If the account exists, a reset token has been issued"
        ),
        "delivery": "debug"
        if Config.PASSWORD_RESET_DEBUG_TOKENS
        else ("notified" if delivered else "unavailable"),
    }
    if Config.PASSWORD_RESET_DEBUG_TOKENS:
        payload["reset_token"] = raw_token
    return jsonify(payload)


@auth_bp.route("/users/<int:uid>/password-reset", methods=["POST"])
@auth_required()
def admin_issue_password_reset(uid):
    """Admin-initiated password reset.

    BUG-003: Admin resets bypass rate limiting but still notify user.
    """
    user = get_current_user()
    if not user or not request_has_permission(user, "manage_users"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "User not found"}), 404

    target = dict(row)
    ip = _get_ip()

    # Admin resets still use rate limiting to prevent abuse
    raw_token, _token_id = issue_password_reset_token(target["id"], ip_address=ip)

    if raw_token is None:
        return jsonify(
            {"error": "Rate limit exceeded. Please wait before issuing another reset."}
        ), 429

    delivered = False
    try:
        reset_url = (
            f"{Config.FRONTEND_URL.rstrip('/')}/?reset_token={raw_token}"
            if Config.FRONTEND_URL
            else None
        )
        delivered = notify_user(
            (
                "CronManager Password Reset (Admin Initiated)\n\n"
                f"Username: {target['username']}\n\n"
                f"An administrator has initiated a password reset for your account.\n"
                + (
                    f"Open this reset link: {reset_url}\n\n"
                    if reset_url
                    else "Use the secure recovery channel configured for your account.\n\n"
                )
                + "This token will expire in 15 minutes.\n\n"
                "If you did not request this reset, please contact your administrator immediately."
            ),
            target,
            allow_global_fallback=False,
        )
    except Exception as e:
        log.error("Failed to send admin password reset notification: %s", e)
        delivered = False

    record_audit_event(
        "user.password_reset_issued_by_admin",
        "user",
        actor=user,
        target_id=target["id"],
        target_name=target["username"],
        details={"delivered": delivered, "admin_id": user["id"], "ip": ip},
    )
    response = {
        "message": "Password reset issued",
        "delivery": "debug"
        if Config.PASSWORD_RESET_DEBUG_TOKENS
        else ("notified" if delivered else "manual"),
        "expires_in": "15 minutes",
    }
    if Config.PASSWORD_RESET_DEBUG_TOKENS:
        response["reset_token"] = raw_token
    return jsonify(response)


@auth_bp.route("/password-reset/confirm", methods=["POST"])
def confirm_password_reset():
    """Confirm password reset with token.

    BUG-003: Adds security logging and email notification on success.
    """
    data = request.json or {}
    raw_token = (data.get("token") or "").strip()
    new_password = (data.get("new_password") or "").strip()
    ip = _get_ip()
    user_agent = _get_user_agent()

    password_error = validate_password(new_password)
    if password_error:
        log_password_reset_attempt(None, success=False, ip_address=ip, user_agent=user_agent)
        return jsonify({"error": password_error}), 400

    token_row = consume_password_reset_token(raw_token)
    if not token_row:
        log_password_reset_attempt(None, success=False, ip_address=ip, user_agent=user_agent)
        return jsonify({"error": "Reset token is invalid or expired"}), 400

    conn = get_connection()
    user_row = conn.execute("SELECT * FROM users WHERE id=?", (token_row["user_id"],)).fetchone()
    user = dict(user_row) if user_row else None

    if not user:
        conn.close()
        log_password_reset_attempt(None, success=False, ip_address=ip, user_agent=user_agent)
        return jsonify({"error": "User not found"}), 404

    # Update password
    conn.execute(
        "UPDATE users SET password=? WHERE id=?",
        (hash_password(new_password), token_row["user_id"]),
    )
    # Invalidate all existing sessions
    conn.execute(
        "DELETE FROM refresh_tokens WHERE user_id=?",
        (token_row["user_id"],),
    )
    conn.commit()
    conn.close()
    clear_user_cache()

    # BUG-003: Clear login attempts for this IP
    _clear_attempts(ip)

    # BUG-003: Log successful reset
    log_password_reset_attempt(
        _hash_secret(raw_token), success=True, ip_address=ip, user_agent=user_agent
    )

    # BUG-003: Send confirmation email
    try:
        notify_user(
            (
                "CronManager Password Changed\n\n"
                f"Username: {user['username']}\n\n"
                f"Your password was successfully reset on {datetime.now(timezone.utc).isoformat()}.\n\n"
                f"If you did not make this change, please contact your administrator immediately.\n\n"
                f"IP Address: {ip}\n"
                f"User-Agent: {user_agent[:100]}"
            ),
            user,
            allow_global_fallback=False,
        )
    except Exception as e:
        log.error("Failed to send password reset confirmation email: %s", e)

    record_audit_event(
        "user.password_reset_confirmed",
        "user",
        actor=user,
        target_id=token_row["user_id"],
        target_name=user["username"],
        details={"ip": ip, "user_agent": user_agent},
    )
    return jsonify(
        {"message": "Password has been reset successfully. Please log in with your new password."}
    )
