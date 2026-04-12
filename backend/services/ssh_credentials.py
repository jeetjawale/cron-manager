import hashlib
import os
import stat
import tempfile
from contextlib import contextmanager, suppress

from models.database import get_connection

from services.execution_crypto import (
    decrypt_field,
    encrypt_field,
    require_field_encryption,
)


class SSHCredentialValidationError(ValueError):
    pass


class SSHCredentialPermissionError(ValueError):
    pass


def normalize_private_key(private_key):
    normalized = (private_key or "").replace("\r\n", "\n").strip()
    if not normalized:
        raise SSHCredentialValidationError("private_key is required")
    if "BEGIN " not in normalized or "PRIVATE KEY" not in normalized or "END " not in normalized:
        raise SSHCredentialValidationError("private_key must be a valid PEM/OpenSSH private key")
    if not normalized.endswith("\n"):
        normalized += "\n"
    return normalized


def fingerprint_private_key(private_key):
    return hashlib.sha256(private_key.encode()).hexdigest()[:16]


def serialize_credential(row):
    if not row:
        return None
    item = dict(row)
    item.pop("private_key", None)
    return item


def ensure_can_use_credential(user, credential):
    if not credential:
        raise SSHCredentialPermissionError("SSH credential not found")
    if not user:
        raise SSHCredentialPermissionError("User not found")
    if user["role"] in ("admin", "manager"):
        return
    if credential["user_id"] != user["id"]:
        raise SSHCredentialPermissionError("SSH credential is not accessible")


def load_credential_payload(data):
    if data is None:
        data = {}
    name = (data.get("name") or "").strip()
    private_key = normalize_private_key(data.get("private_key") or "")
    if not name:
        raise SSHCredentialValidationError("name is required")
    require_field_encryption("SSH private key", private_key)
    return {
        "name": name,
        "private_key": encrypt_field(private_key),
        "fingerprint": fingerprint_private_key(private_key),
    }


def load_accessible_credential(credential_id, user=None, conn=None, include_secret=False):
    if not credential_id:
        return None
    owns_connection = conn is None
    conn = conn or get_connection()
    try:
        row = conn.execute("SELECT * FROM ssh_credentials WHERE id=?", (credential_id,)).fetchone()
        credential = dict(row) if row else None
        if user is not None:
            ensure_can_use_credential(user, credential)
        if not include_secret:
            return serialize_credential(credential)
        return credential
    finally:
        if owns_connection:
            conn.close()


@contextmanager
def materialize_private_key(credential):
    if not credential:
        yield ""
        return
    private_key = decrypt_field((credential or {}).get("private_key") or "")
    if not private_key:
        raise SSHCredentialValidationError("SSH credential private key is unavailable")

    fd, path = tempfile.mkstemp(prefix="cm-ssh-", suffix=".key")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(private_key)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        yield path
    finally:
        with suppress(FileNotFoundError):
            os.remove(path)
