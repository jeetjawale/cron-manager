"""Shared authentication helpers used across route blueprints."""

from functools import lru_cache, wraps

from flask import g, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from models.database import get_connection

from services.security import verify_api_key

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
        "view_audit_log",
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
        "view_audit_log",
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


def _extract_api_key():
    key = (request.headers.get("X-API-Key") or "").strip()
    if key:
        return key
    auth = (request.headers.get("Authorization") or "").strip()
    if auth.startswith("Bearer "):
        token = auth[7:].strip()
        if token.startswith("cmk_"):
            return token
    return ""


@lru_cache(maxsize=128)
def get_user_by_username(username):
    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        return dict(user) if user else None
    finally:
        conn.close()


@lru_cache(maxsize=128)
def get_user_by_id(user_id):
    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(user) if user else None
    finally:
        conn.close()


def clear_user_cache():
    """Invalidate all cached user lookups."""
    get_user_by_username.cache_clear()
    get_user_by_id.cache_clear()


def auth_required(optional=False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            g.current_user = None
            g.auth_type = None
            g.api_key = None
            g.api_key_permissions = None

            raw_api_key = _extract_api_key()
            if raw_api_key:
                user, api_key = verify_api_key(raw_api_key)
                if not user:
                    return jsonify({"error": "Invalid API key"}), 401
                g.current_user = user
                g.auth_type = "api_key"
                g.api_key = api_key
                g.api_key_permissions = api_key.get("permissions") or None
                return fn(*args, **kwargs)

            try:
                verify_jwt_in_request(optional=optional)
            except Exception:
                if optional:
                    return fn(*args, **kwargs)
                return jsonify({"error": "Missing or invalid authentication"}), 401

            username = get_jwt_identity()
            if username:
                g.current_user = get_user_by_username(username)
                g.auth_type = "jwt"
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_current_user():
    return getattr(g, "current_user", None)


def get_current_user_from_jwt():
    from flask_jwt_extended import get_jwt_identity

    username = get_jwt_identity()
    return get_user_by_username(username)


def get_request_user():
    return getattr(g, "current_user", None)


def request_has_permission(user, permission):
    if not user or not has_permission(user["role"], permission):
        return False
    scopes = getattr(g, "api_key_permissions", None)
    if not scopes:
        return True
    return permission in scopes
