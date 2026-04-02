"""Shared authentication helpers used across route blueprints."""

from flask_jwt_extended import get_jwt_identity
from models.database import get_connection


def get_user_by_username(username):
    """Fetch a user row from the database by username, returned as a dict."""
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


def get_current_user_from_jwt():
    """Get the current user from the JWT identity (requires @jwt_required context)."""
    username = get_jwt_identity()
    return get_user_by_username(username)
