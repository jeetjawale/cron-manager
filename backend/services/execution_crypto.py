import base64
import hashlib as _hl
import json
import os

from config import Config
from cryptography.fernet import Fernet
from models.database import get_connection


class MissingFieldEncryptionKeyError(RuntimeError):
    pass


def _field_encrypt_key():
    return os.getenv("FIELD_ENCRYPT_KEY", Config.FIELD_ENCRYPT_KEY)


def _get_fernet():
    key = _field_encrypt_key()
    if not key:
        return None
    derived = base64.urlsafe_b64encode(_hl.sha256(key.encode()).digest())
    return Fernet(derived)


def _has_secret_env_vars(value):
    raw_value = value or "{}"
    try:
        parsed = json.loads(raw_value)
    except Exception:
        return bool(str(raw_value).strip())
    return isinstance(parsed, dict) and any(str(key).strip() for key in parsed.keys())


def require_field_encryption(label, value, *, allow_empty_json=False):
    raw_value = value or ""
    if allow_empty_json:
        needs_encryption = _has_secret_env_vars(raw_value)
    else:
        needs_encryption = bool(str(raw_value).strip())
    if needs_encryption and not _field_encrypt_key():
        raise MissingFieldEncryptionKeyError(
            f"{label} requires FIELD_ENCRYPT_KEY to be configured"
        )


def decrypt_field(value):
    f = _get_fernet()
    if not f or not value:
        return value
    try:
        return f.decrypt(value.encode()).decode()
    except Exception:
        return value


def encrypt_field(value):
    """Encrypt a sensitive string before storing it in the database."""
    f = _get_fernet()
    if not f or not value:
        return value
    try:
        return f.encrypt(value.encode()).decode()
    except Exception:
        return value


def normalize_legacy_env_vars():
    """Encrypt legacy plaintext env_vars rows once a field key is configured."""
    if not Config.FIELD_ENCRYPT_KEY:
        return 0

    conn = get_connection()
    updated = 0
    try:
        rows = conn.execute("SELECT id, env_vars FROM jobs").fetchall()
        for row in rows:
            raw_value = row.get("env_vars") or "{}"
            if not raw_value:
                continue
            if decrypt_field(raw_value) != raw_value:
                continue
            try:
                parsed = json.loads(raw_value)
            except Exception:
                continue
            if not isinstance(parsed, dict):
                continue
            conn.execute(
                "UPDATE jobs SET env_vars=? WHERE id=?",
                (encrypt_field(raw_value), row["id"]),
            )
            updated += 1
        if updated:
            conn.commit()
    finally:
        conn.close()
    return updated
