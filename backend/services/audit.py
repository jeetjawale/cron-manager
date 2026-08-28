import json

from flask import has_request_context, request
from models.database import get_connection


def _get_ip_address():
    if not has_request_context():
        return None

    # ProxyFix middleware (configured in app.py) sets request.remote_addr
    # to the real client IP from the trusted proxy's X-Forwarded-For entry.
    # Do NOT read X-Forwarded-For directly — it is trivially spoofable.
    return request.remote_addr or "unknown"


def record_audit_event(
    action,
    target_type,
    actor=None,
    target_id=None,
    target_name=None,
    details=None,
    conn=None,
):
    owns_connection = conn is None
    conn = conn or get_connection()
    actor_user_id = actor["id"] if actor else None
    actor_username = actor["username"] if actor else None
    user_agent = None
    if has_request_context():
        user_agent = (request.headers.get("User-Agent") or "")[:255]

    conn.execute(
        """
        INSERT INTO audit_logs (
            actor_user_id,
            actor_username,
            action,
            target_type,
            target_id,
            target_name,
            details,
            ip_address,
            user_agent
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_user_id,
            actor_username,
            action,
            target_type,
            str(target_id) if target_id is not None else None,
            target_name,
            json.dumps(details or {}, default=str),
            _get_ip_address(),
            user_agent,
        ),
    )

    if owns_connection:
        conn.commit()
        conn.close()
