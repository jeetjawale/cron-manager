from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.ssh_credentials import (
    SSHCredentialPermissionError,
    SSHCredentialValidationError,
    ensure_can_use_credential,
    load_credential_payload,
    serialize_credential,
)

ssh_credentials_bp = Blueprint("ssh_credentials", __name__)


@ssh_credentials_bp.route("/", methods=["GET"])
@auth_required()
def list_ssh_credentials():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    try:
        if user["role"] in ("admin", "manager"):
            rows = conn.execute(
                "SELECT * FROM ssh_credentials ORDER BY created_at DESC, id DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM ssh_credentials WHERE user_id=? ORDER BY created_at DESC, id DESC",
                (user["id"],),
            ).fetchall()
        return jsonify([serialize_credential(row) for row in rows])
    finally:
        conn.close()


@ssh_credentials_bp.route("/", methods=["POST"])
@auth_required()
def create_ssh_credential():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "create_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    try:
        payload = load_credential_payload(request.json or {})
    except SSHCredentialValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO ssh_credentials (user_id, name, private_key, fingerprint)
            VALUES (?, ?, ?, ?)
            """,
            (user["id"], payload["name"], payload["private_key"], payload["fingerprint"]),
        )
        conn.commit()
        created = conn.execute(
            "SELECT * FROM ssh_credentials WHERE id=?", (cur.lastrowid,)
        ).fetchone()
    finally:
        conn.close()

    credential = serialize_credential(created)
    record_audit_event(
        "ssh_credential.created",
        "ssh_credential",
        actor=user,
        target_id=credential["id"],
        target_name=credential["name"],
        details={"fingerprint": credential["fingerprint"]},
    )
    return jsonify(credential), 201


@ssh_credentials_bp.route("/<int:credential_id>", methods=["DELETE"])
@auth_required()
def delete_ssh_credential(credential_id):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "delete_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM ssh_credentials WHERE id=?", (credential_id,)).fetchone()
        credential = dict(row) if row else None
        if not credential:
            return jsonify({"error": "SSH credential not found"}), 404
        try:
            ensure_can_use_credential(user, credential)
        except SSHCredentialPermissionError as exc:
            return jsonify({"error": str(exc)}), 403
        conn.execute("DELETE FROM ssh_credentials WHERE id=?", (credential_id,))
        conn.commit()
    finally:
        conn.close()

    record_audit_event(
        "ssh_credential.deleted",
        "ssh_credential",
        actor=user,
        target_id=credential["id"],
        target_name=credential["name"],
        details={"fingerprint": credential["fingerprint"]},
    )
    return jsonify({"message": "SSH credential deleted"})
