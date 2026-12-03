import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from models.database import get_connection

COMMON_PASSWORDS = {
    "password",
    "password123",
    "admin123",
    "qwerty123",
    "letmein",
    "welcome123",
    "changeme",
}


def _utc_now():
    return datetime.now(timezone.utc)


def _as_datetime(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _hash_secret(value):
    return hashlib.sha256((value or "").encode()).hexdigest()


def validate_password(password):
    value = password or ""
    if len(value) < 8:
        return "Password must be at least 8 characters"
    if value.lower() in COMMON_PASSWORDS:
        return "Password is too common"
    if not any(ch.islower() for ch in value):
        return "Password must include a lowercase letter"
    if not any(ch.isupper() for ch in value):
        return "Password must include an uppercase letter"
    if not any(ch.isdigit() for ch in value):
        return "Password must include a number"
    if not any(not ch.isalnum() for ch in value):
        return "Password must include a special character"
    return None


def create_invite(role, created_by_user_id, email="", note="", expires_hours=72):
    raw_token = f"cmi_{secrets.token_urlsafe(24)}"
    expires_at = _utc_now() + timedelta(hours=max(1, int(expires_hours or 72)))
    conn = get_connection()
    try:
        invite_id = conn.execute(
            """
            INSERT INTO invites (token_hash, role, email, note, expires_at, created_by_user_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                _hash_secret(raw_token),
                role,
                email.strip(),
                note.strip(),
                expires_at.isoformat(),
                created_by_user_id,
            ),
        ).lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM invites WHERE id=?", (invite_id,)).fetchone()
        return raw_token, dict(row)
    finally:
        conn.close()


def list_invites(include_inactive=False):
    conn = get_connection()
    try:
        if include_inactive:
            rows = conn.execute(
                "SELECT * FROM invites ORDER BY created_at DESC, id DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM invites
                WHERE redeemed_at IS NULL AND revoked_at IS NULL AND expires_at > CURRENT_TIMESTAMP
                ORDER BY created_at DESC, id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def revoke_invite(invite_id):
    conn = get_connection()
    try:
        invite = conn.execute("SELECT * FROM invites WHERE id=?", (invite_id,)).fetchone()
        if not invite:
            return None
        conn.execute(
            "UPDATE invites SET revoked_at=CURRENT_TIMESTAMP WHERE id=? AND revoked_at IS NULL",
            (invite_id,),
        )
        conn.commit()
        return dict(invite)
    finally:
        conn.close()


def consume_invite(raw_token):
    if not raw_token:
        return None
    conn = get_connection()
    try:
        invite = conn.execute(
            """
            SELECT * FROM invites
            WHERE token_hash=? AND redeemed_at IS NULL AND revoked_at IS NULL
            """,
            (_hash_secret(raw_token),),
        ).fetchone()
        if not invite:
            return None
        invite = dict(invite)
        expires_at = invite.get("expires_at")
        if expires_at and _as_datetime(expires_at) <= _utc_now():
            return None
        return invite
    finally:
        conn.close()


def mark_invite_redeemed(invite_id, redeemed_by_user_id, conn=None):
    owns_connection = conn is None
    conn = conn or get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE invites
            SET redeemed_at=CURRENT_TIMESTAMP, redeemed_by_user_id=?
            WHERE id=? AND redeemed_at IS NULL
            """,
            (redeemed_by_user_id, invite_id),
        )
        if owns_connection:
            conn.commit()
        return cur.rowcount > 0
    finally:
        if owns_connection:
            conn.close()


def create_api_key(user_id, name, permissions=None, expires_days=None):
    raw_key = f"cmk_{secrets.token_urlsafe(32)}"
    prefix = raw_key[:12]
    expires_at = None
    if expires_days:
        expires_at = (_utc_now() + timedelta(days=max(1, int(expires_days)))).isoformat()

    conn = get_connection()
    try:
        key_id = conn.execute(
            """
            INSERT INTO api_keys (user_id, name, key_prefix, key_hash, permissions, expires_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                name.strip(),
                prefix,
                _hash_secret(raw_key),
                json.dumps(permissions or []),
                expires_at,
            ),
        ).lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM api_keys WHERE id=?", (key_id,)).fetchone()
        return raw_key, dict(row)
    finally:
        conn.close()


def list_api_keys(user_id):
    import logging

    log = logging.getLogger(__name__)

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, user_id, name, key_prefix, permissions, last_used_at, expires_at, revoked_at, created_at
            FROM api_keys
            WHERE user_id=?
            ORDER BY created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            try:
                item["permissions"] = json.loads(item.get("permissions") or "[]")
            except json.JSONDecodeError as e:
                # BUG-006 fix: Log corrupted permissions data for investigation
                log.error(
                    "Failed to parse permissions for API key %s (user %s): %s",
                    item.get("id"),
                    user_id,
                    e,
                )
                item["permissions"] = []
            items.append(item)
        return items
    finally:
        conn.close()


def revoke_api_key(key_id, user_id=None):
    conn = get_connection()
    try:
        if user_id is None:
            row = conn.execute("SELECT * FROM api_keys WHERE id=?", (key_id,)).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM api_keys WHERE id=? AND user_id=?",
                (key_id, user_id),
            ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE api_keys SET revoked_at=CURRENT_TIMESTAMP WHERE id=? AND revoked_at IS NULL",
            (key_id,),
        )
        conn.commit()
        return dict(row)
    finally:
        conn.close()


def verify_api_key(raw_key):
    if not raw_key:
        return None, None
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                ak.id AS api_key_id,
                ak.name AS api_key_name,
                ak.permissions AS api_key_permissions,
                ak.expires_at,
                ak.revoked_at,
                u.*
            FROM api_keys ak
            JOIN users u ON u.id = ak.user_id
            WHERE ak.key_hash=?
            """,
            (_hash_secret(raw_key),),
        ).fetchone()
        if not row:
            return None, None
        data = dict(row)
        expires_at = data.get("expires_at")
        if data.get("revoked_at"):
            return None, None
        if expires_at:
            expires_dt = _as_datetime(expires_at)
            if expires_dt <= _utc_now():
                return None, None
        conn.execute(
            "UPDATE api_keys SET last_used_at=CURRENT_TIMESTAMP WHERE id=?",
            (data["api_key_id"],),
        )
        conn.commit()
        user = {k: v for k, v in data.items() if not k.startswith("api_key_")}
        api_key = {
            "id": data["api_key_id"],
            "name": data["api_key_name"],
            "permissions": json.loads(data.get("api_key_permissions") or "[]"),
        }
        return user, api_key
    finally:
        conn.close()


def issue_password_reset_token(user_id, ip_address=None):
    """Issue a password reset token with security measures.

    Args:
        user_id: The user ID to issue token for
        ip_address: Optional IP address of requester for audit logging

    Returns:
        tuple: (raw_token, token_id) or (None, None) if rate limited
    """
    import logging

    log = logging.getLogger(__name__)

    conn = get_connection()
    try:
        # BUG-003: Rate limiting - check for recent token requests
        recent_tokens = conn.execute(
            """
            SELECT COUNT(*) FROM password_reset_tokens
            WHERE user_id = ?
            AND created_at > CURRENT_TIMESTAMP - INTERVAL '1 hour'
            AND used_at IS NULL
            """,
            (user_id,),
        ).fetchone()[0]

        if recent_tokens >= 3:
            log.warning(
                "Password reset rate limit hit for user_id %s from IP %s", user_id, ip_address
            )
            return None, None

        # BUG-003: Shorter token lifetime (15 minutes instead of 2 hours)
        raw_token = f"cmr_{secrets.token_urlsafe(24)}"
        expires_at = _utc_now() + timedelta(minutes=15)

        conn.execute(
            "UPDATE password_reset_tokens SET used_at=CURRENT_TIMESTAMP WHERE user_id=? AND used_at IS NULL",
            (user_id,),
        )
        token_id = conn.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, created_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (user_id, _hash_secret(raw_token), expires_at.isoformat()),
        ).lastrowid
        conn.commit()

        log.info("Password reset token issued for user_id %s, expires at %s", user_id, expires_at)
        return raw_token, token_id
    finally:
        conn.close()


def log_password_reset_attempt(token_hash, success=False, ip_address=None, user_agent=None):
    """Log password reset attempts for security monitoring.

    BUG-003: Add comprehensive audit logging for password reset attempts.
    """
    import logging

    log = logging.getLogger(__name__)

    status = "SUCCESS" if success else "FAILED"
    log.warning(
        "Password reset attempt %s from IP %s, User-Agent %s", status, ip_address, user_agent
    )


def consume_password_reset_token(raw_token):
    if not raw_token:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT * FROM password_reset_tokens
            WHERE token_hash=? AND used_at IS NULL
            """,
            (_hash_secret(raw_token),),
        ).fetchone()
        if not row:
            return None
        row = dict(row)
        expires_dt = _as_datetime(row["expires_at"])
        if expires_dt <= _utc_now():
            return None
        conn.execute(
            "UPDATE password_reset_tokens SET used_at=CURRENT_TIMESTAMP WHERE id=?",
            (row["id"],),
        )
        conn.commit()
        return row
    finally:
        conn.close()
