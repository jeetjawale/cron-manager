import ipaddress
import re
from pathlib import Path

from config import Config
from models.database import get_connection

from services.executor import (
    MissingFieldEncryptionKeyError,
    encrypt_field,
    require_field_encryption,
)
from services.ssh_credentials import (
    SSHCredentialPermissionError,
    load_accessible_credential,
)


class NodeValidationError(Exception):
    pass


class NodePermissionError(Exception):
    pass


def ensure_can_modify_node(user, node):
    if not user:
        raise NodePermissionError("User not found")
    if user["role"] in ("admin", "manager"):
        return
    if node["user_id"] != user["id"]:
        raise NodePermissionError("Permission denied")


def serialize_node(row):
    if not row:
        return None
    item = dict(row)
    if "password" in item:
        item["password"] = bool(item["password"])
    return item


def node_audit_details(node):
    item = dict(node) if node else {}
    return {
        "host": item.get("host"),
        "port": item.get("port"),
        "username": item.get("username"),
        "has_password": bool(item.get("password")),
        "has_ssh_key_path": bool(item.get("ssh_key_path")),
        "has_ssh_credential": bool(item.get("ssh_credential_id")),
    }


def _parse_port(raw_port, fallback=22):
    try:
        port = int(raw_port or fallback)
    except (TypeError, ValueError) as exc:
        raise NodeValidationError("port must be an integer") from exc
    if port < 1 or port > 65535:
        raise NodeValidationError("port must be between 1 and 65535")
    return port


def _normalize_password(value):
    try:
        require_field_encryption("node password", value)
    except MissingFieldEncryptionKeyError as exc:
        raise NodeValidationError(str(exc)) from exc
    return encrypt_field(value)


def _validate_host(host):
    if not host:
        raise NodeValidationError("host is required")
    if any(ch.isspace() for ch in host):
        raise NodeValidationError("host must not contain spaces")
    if "://" in host:
        raise NodeValidationError("host must be a hostname or IP, not a URL")
    if "/" in host:
        raise NodeValidationError("host must not contain path segments")
    if "@" in host:
        raise NodeValidationError("host must not include a username")

    candidate = host.strip("[]")
    try:
        ipaddress.ip_address(candidate)
        return
    except ValueError:
        pass

    if len(candidate) > 253:
        raise NodeValidationError("host is too long")

    hostname_pattern = re.compile(
        r"^(?=.{1,253}$)(?!-)(?:[A-Za-z0-9-]{1,63}(?<!-))(?:\.(?!-)(?:[A-Za-z0-9-]{1,63}(?<!-)))*$"
    )
    if not hostname_pattern.fullmatch(candidate):
        raise NodeValidationError("host must be a valid hostname or IP")


def _normalize_ssh_key_path(raw_path):
    ssh_key_path = (raw_path or "").strip()
    if not ssh_key_path:
        return ""
    if not Config.SSH_KEY_ROOT:
        raise NodeValidationError("SSH key paths are disabled until SSH_KEY_ROOT is configured")

    root = Path(Config.SSH_KEY_ROOT).expanduser().resolve()
    candidate = Path(ssh_key_path).expanduser()
    if not candidate.is_absolute():
        raise NodeValidationError("ssh_key_path must be an absolute path")
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise NodeValidationError(f"ssh_key_path must stay within {root}") from exc
    return str(resolved)


def load_node_payload(data, existing=None, user=None):
    if data is None:
        data = {}
    conn = get_connection()
    try:
        name = (data.get("name", "").strip() or (existing or {}).get("name", "")).strip()
        host = (data.get("host", "").strip() or (existing or {}).get("host", "")).strip()
        username = (
            data.get("username", "").strip() or (existing or {}).get("username", "")
        ).strip()
        raw_ssh_key_path = (
            data.get("ssh_key_path", "").strip()
            if "ssh_key_path" in data
            else (existing or {}).get("ssh_key_path", "")
        )
        ssh_key_path = _normalize_ssh_key_path(raw_ssh_key_path)
        raw_credential_id = (
            data.get("ssh_credential_id")
            if "ssh_credential_id" in data
            else (existing or {}).get("ssh_credential_id")
        )
        ssh_credential_id = (
            int(raw_credential_id) if raw_credential_id not in (None, "", False) else None
        )
        if ssh_credential_id:
            try:
                credential = load_accessible_credential(ssh_credential_id, user=user, conn=conn)
            except SSHCredentialPermissionError as exc:
                raise NodeValidationError(str(exc)) from exc
            if not credential:
                raise NodeValidationError("SSH credential not found")
        port = _parse_port(data.get("port"), fallback=(existing or {}).get("port", 22))

        if not name or not host or not username:
            raise NodeValidationError("name, host, and username are required")
        _validate_host(host)

        payload = {
            "name": name,
            "host": host,
            "port": port,
            "username": username,
            "ssh_key_path": ssh_key_path,
            "ssh_credential_id": ssh_credential_id,
        }

        if existing is None:
            raw_password = str(data.get("password", "") or "").strip()
            payload["password"] = _normalize_password(raw_password)
            if (
                payload["password"]
                and not ssh_key_path
                and not ssh_credential_id
                and not Config.DEBUG
            ):
                raise NodeValidationError(
                    "password-based remote nodes are only allowed when DEBUG=true; use an SSH key path"
                )
            if not payload["password"] and not ssh_key_path and not ssh_credential_id:
                raise NodeValidationError("either an SSH credential or SSH key path is required")
            return payload

        new_pass = data.get("password")
        if new_pass is not None and str(new_pass).lower() not in ("true", "false", ""):
            payload["password"] = _normalize_password(new_pass)
        else:
            payload["password"] = existing["password"]

        if payload["password"] and not ssh_key_path and not ssh_credential_id and not Config.DEBUG:
            raise NodeValidationError(
                "password-based remote nodes are only allowed when DEBUG=true; use an SSH key path"
            )
        if not payload["password"] and not ssh_key_path and not ssh_credential_id:
            raise NodeValidationError("either an SSH credential or SSH key path is required")

        return payload
    finally:
        conn.close()
