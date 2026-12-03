from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.node_service import (
    NodePermissionError,
    NodeValidationError,
    ensure_can_modify_node,
    load_node_payload,
    node_audit_details,
    serialize_node,
)
from services.ssh_credentials import load_accessible_credential, materialize_private_key

nodes_bp = Blueprint("nodes", __name__)


def _row(row):
    return dict(row) if row else None


def _test_node_with_system_ssh(node):
    import subprocess

    credential = None
    if node.get("ssh_credential_id"):
        credential = load_accessible_credential(node["ssh_credential_id"], include_secret=True)
    with materialize_private_key(credential) as credential_path:
        key_path = credential_path or node.get("ssh_key_path", "")
        ssh_command = [
            "ssh",
            "-i",
            key_path,
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "IdentityAgent=none",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "-o",
            "ConnectTimeout=10",
            "-p",
            str(node["port"]),
            f"{node['username']}@{node['host']}",
            "true",
        ]

        result = subprocess.run(
            ssh_command,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if result.returncode != 0:
            message = (
                result.stderr or result.stdout or ""
            ).strip() or f"ssh exited with status {result.returncode}"
            raise RuntimeError(message)


@nodes_bp.route("/", methods=["GET"])
@auth_required()
def get_nodes():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    if user["role"] in ("admin", "manager"):
        rows = conn.execute(
            """
            SELECT n.*, sc.name AS ssh_credential_name
            FROM nodes n
            LEFT JOIN ssh_credentials sc ON sc.id = n.ssh_credential_id
            ORDER BY n.created_at DESC
            """
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT n.*, sc.name AS ssh_credential_name
            FROM nodes n
            LEFT JOIN ssh_credentials sc ON sc.id = n.ssh_credential_id
            WHERE n.user_id=?
            ORDER BY n.created_at DESC
            """,
            (user["id"],),
        ).fetchall()

    nodes = [serialize_node(r) for r in rows]

    conn.close()
    return jsonify(nodes)


@nodes_bp.route("/", methods=["POST"])
@auth_required()
def create_node():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "create_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    try:
        payload = load_node_payload(request.json or {}, user=user)
    except NodeValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    conn = get_connection()
    cur = conn.execute(
        """
        INSERT INTO nodes (user_id, name, host, port, username, password, ssh_key_path, ssh_credential_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user["id"],
            payload["name"],
            payload["host"],
            payload["port"],
            payload["username"],
            payload["password"],
            payload["ssh_key_path"],
            payload["ssh_credential_id"],
        ),
    )
    conn.commit()
    node = serialize_node(
        conn.execute(
            """
            SELECT n.*, sc.name AS ssh_credential_name
            FROM nodes n
            LEFT JOIN ssh_credentials sc ON sc.id = n.ssh_credential_id
            WHERE n.id=?
            """,
            (cur.lastrowid,),
        ).fetchone()
    )
    conn.close()

    if node:
        record_audit_event(
            "node.created",
            "node",
            actor=user,
            target_id=node["id"],
            target_name=node["name"],
            details=node_audit_details(node),
        )
    return jsonify(node), 201


@nodes_bp.route("/<int:nid>", methods=["PUT"])
@auth_required()
def update_node(nid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "edit_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    node = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone())
    if not node:
        conn.close()
        return jsonify({"error": "Node not found"}), 404

    try:
        ensure_can_modify_node(user, node)
    except NodePermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    try:
        before = node_audit_details(node)
        payload = load_node_payload(request.json or {}, existing=node, user=user)
    except NodeValidationError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 400

    conn.execute(
        """
        UPDATE nodes 
        SET name=:name, host=:host, port=:port, username=:username, password=:password,
            ssh_key_path=:ssh_key_path, ssh_credential_id=:ssh_credential_id
        WHERE id=:id
        """,
        {**payload, "id": nid},
    )
    conn.commit()
    updated = serialize_node(
        conn.execute(
            """
            SELECT n.*, sc.name AS ssh_credential_name
            FROM nodes n
            LEFT JOIN ssh_credentials sc ON sc.id = n.ssh_credential_id
            WHERE n.id=?
            """,
            (nid,),
        ).fetchone()
    )
    conn.close()

    if updated:
        record_audit_event(
            "node.updated",
            "node",
            actor=user,
            target_id=updated["id"],
            target_name=updated["name"],
            details={"before": before, "after": node_audit_details(updated)},
        )

    return jsonify(updated)


@nodes_bp.route("/<int:nid>", methods=["DELETE"])
@auth_required()
def delete_node(nid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "delete_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    node = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone())
    if not node:
        conn.close()
        return jsonify({"error": "Node not found"}), 404

    try:
        ensure_can_modify_node(user, node)
    except NodePermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    # Nullify node_id on any associated jobs.
    conn.execute("UPDATE jobs SET node_id=NULL WHERE node_id=?", (nid,))
    conn.execute("DELETE FROM nodes WHERE id=?", (nid,))
    conn.commit()
    conn.close()
    record_audit_event(
        "node.deleted",
        "node",
        actor=user,
        target_id=node["id"],
        target_name=node["name"],
        details=node_audit_details(node),
    )
    return jsonify({"message": "Node deleted"})


@nodes_bp.route("/<int:nid>/test", methods=["POST"])
@auth_required()
def test_node(nid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "edit_jobs"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    node = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone())
    conn.close()
    if not node:
        return jsonify({"error": "Node not found"}), 404
    try:
        ensure_can_modify_node(user, node)
    except NodePermissionError as exc:
        return jsonify({"error": str(exc)}), 403

    try:
        if node.get("ssh_key_path") or node.get("ssh_credential_id"):
            _test_node_with_system_ssh(node)
        else:
            raise RuntimeError(
                "SSH credential or SSH key path is required for remote node testing; password-based SSH is no longer supported"
            )
        record_audit_event(
            "node.connection_tested",
            "node",
            actor=user,
            target_id=node["id"],
            target_name=node["name"],
            details={"status": "success"},
        )
        return jsonify({"status": "success", "message": "Successfully connected to node."})
    except Exception as e:
        error_message = str(e).strip() or e.__class__.__name__
        record_audit_event(
            "node.connection_tested",
            "node",
            actor=user,
            target_id=node["id"],
            target_name=node["name"],
            details={"status": "error", "error": error_message},
        )
        return (
            jsonify(
                {
                    "status": "error",
                    "error": error_message,
                    "message": f"Connection failed: {error_message}",
                }
            ),
            400,
        )
