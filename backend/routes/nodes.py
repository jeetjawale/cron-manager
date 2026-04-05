from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user
from services.node_service import (
    NodePermissionError,
    NodeValidationError,
    ensure_can_modify_node,
    load_node_payload,
    node_audit_details,
    serialize_node,
)

nodes_bp = Blueprint("nodes", __name__)


def _row(row):
    return dict(row) if row else None


def _test_node_with_system_ssh(node):
    import subprocess

    ssh_command = [
        "ssh",
        "-i",
        node["ssh_key_path"],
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
        f'{node["username"]}@{node["host"]}',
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
        message = (result.stderr or result.stdout or "").strip() or f"ssh exited with status {result.returncode}"
        raise RuntimeError(message)

@nodes_bp.route("/", methods=["GET"])
@auth_required()
def get_nodes():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    if user["role"] in ("admin", "manager"):
        rows = conn.execute("SELECT * FROM nodes ORDER BY created_at DESC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM nodes WHERE user_id=? ORDER BY created_at DESC", (user["id"],)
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

    try:
        payload = load_node_payload(request.json or {})
    except NodeValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    conn = get_connection()
    cur = conn.execute(
        """
        INSERT INTO nodes (user_id, name, host, port, username, password, ssh_key_path)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user["id"],
            payload["name"],
            payload["host"],
            payload["port"],
            payload["username"],
            payload["password"],
            payload["ssh_key_path"],
        ),
    )
    conn.commit()
    node = serialize_node(conn.execute("SELECT * FROM nodes WHERE id=?", (cur.lastrowid,)).fetchone())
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
        payload = load_node_payload(request.json or {}, existing=node)
    except NodeValidationError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 400

    conn.execute(
        """
        UPDATE nodes 
        SET name=:name, host=:host, port=:port, username=:username, password=:password, ssh_key_path=:ssh_key_path
        WHERE id=:id
        """,
        {**payload, "id": nid},
    )
    conn.commit()
    updated = serialize_node(conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone())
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
        if node.get("ssh_key_path"):
            _test_node_with_system_ssh(node)
        else:
            import paramiko
            from services.executor import decrypt_field

            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            connect_args = {
                "hostname": node["host"],
                "port": node["port"],
                "username": node["username"],
                "timeout": 10,
                "banner_timeout": 10,
                "auth_timeout": 10,
                "password": decrypt_field(node["password"]),
                "allow_agent": False,
                "look_for_keys": False,
            }

            client.connect(**connect_args)
            client.close()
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
        return jsonify({"status": "error", "message": f"Connection failed: {error_message}"})
