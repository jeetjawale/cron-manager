import hashlib
import secrets
import time

from config import Config
from models.database import get_connection

from services.audit import record_audit_event


def _hash_token(token):
    return hashlib.sha256((token or "").encode()).hexdigest()


def issue_refresh_token(user_id, conn=None):
    owns_connection = conn is None
    conn = conn or get_connection()

    raw_token = secrets.token_urlsafe(48)
    expires_at = int(time.time() + Config.REFRESH_TOKEN_EXPIRES.total_seconds())
    conn.execute(
        "INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
        (user_id, _hash_token(raw_token), expires_at),
    )

    if owns_connection:
        conn.commit()
        conn.close()

    return raw_token, expires_at


def revoke_refresh_token(raw_token, conn=None):
    if not raw_token:
        return None

    owns_connection = conn is None
    conn = conn or get_connection()
    token_hash = _hash_token(raw_token)
    row = conn.execute(
        "SELECT user_id FROM refresh_tokens WHERE token_hash=? AND revoked_at IS NULL",
        (token_hash,),
    ).fetchone()
    conn.execute(
        """
        UPDATE refresh_tokens
        SET revoked_at=CURRENT_TIMESTAMP, last_used_at=CURRENT_TIMESTAMP
        WHERE token_hash=? AND revoked_at IS NULL
        """,
        (token_hash,),
    )

    if owns_connection:
        conn.commit()
        conn.close()

    return row["user_id"] if row else None


def rotate_refresh_token(raw_token):
    if not raw_token:
        return None, None, None

    now = int(time.time())
    token_hash = _hash_token(raw_token)
    conn = get_connection()
    row = conn.execute(
        """
        SELECT
            rt.user_id,
            rt.expires_at,
            u.id,
            u.username,
            u.role,
            u.onboarded,
            u.email,
            u.telegram_chat_id
        FROM refresh_tokens rt
        JOIN users u ON u.id = rt.user_id
        WHERE rt.token_hash=? AND rt.revoked_at IS NULL
        """,
        (token_hash,),
    ).fetchone()

    if not row:
        conn.close()
        return None, None, None

    if row["expires_at"] <= now:
        conn.execute(
            """
            UPDATE refresh_tokens
            SET revoked_at=CURRENT_TIMESTAMP, last_used_at=CURRENT_TIMESTAMP
            WHERE token_hash=? AND revoked_at IS NULL
            """,
            (token_hash,),
        )
        conn.commit()
        conn.close()
        return None, None, None

    conn.execute(
        """
        UPDATE refresh_tokens
        SET revoked_at=CURRENT_TIMESTAMP, last_used_at=CURRENT_TIMESTAMP
        WHERE token_hash=? AND revoked_at IS NULL
        """,
        (token_hash,),
    )
    new_refresh_token, expires_at = issue_refresh_token(row["user_id"], conn=conn)
    conn.commit()
    conn.close()

    return dict(row), new_refresh_token, expires_at


def prune_refresh_tokens():
    conn = get_connection()
    now = int(time.time())
    result = conn.execute(
        "DELETE FROM refresh_tokens WHERE expires_at < ?", (now,)
    )
    deleted = result.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        record_audit_event(
            "token.refresh_tokens_pruned",
            "token",
            actor=None,
            details={"deleted_count": deleted},
        )


def prune_blocklisted_tokens():
    conn = get_connection()
    now = int(time.time())
    result = conn.execute(
        "DELETE FROM token_blocklist WHERE expires_at < ?", (now,)
    )
    deleted = result.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        record_audit_event(
            "token.blocklist_pruned",
            "token",
            actor=None,
            details={"deleted_count": deleted},
        )
