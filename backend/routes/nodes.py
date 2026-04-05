from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user
from services.executor import (
    MissingFieldEncryptionKeyError,
    encrypt_field,
    require_field_encryption,
)

nodes_bp = Blueprint("nodes", __name__)


def _row(row):
    return dict(row) if row else None


def _can_read(user, node):
    if user["role"] in ("admin", "manager"):
        return True
    return node["user_id"] == user["id"]


def _node_audit_details(node):
    return {
        "host": node.get("host"),
        "port": node.get("port"),
        "username": node.get("username"),
        "has_password": bool(node.get("password")),
        "has_ssh_key_path": bool(node.get("ssh_key_path")),
    }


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

    nodes = [dict(r) for r in rows]

    # Strip passwords before sending back to frontend
    for n in nodes:
        if "password" in n:
            n["password"] = True if n["password"] else False

    conn.close()
    return jsonify(nodes)


@nodes_bp.route("/", methods=["POST"])
@auth_required()
def create_node():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    d = request.json or {}
    name = d.get("name", "").strip()
    host = d.get("host", "").strip()
    try:
        port = int(d.get("port") or 22)
    except (TypeError, ValueError):
        return jsonify({"error": "port must be an integer"}), 400
    node_username = d.get("username", "").strip()
    raw_password = d.get("password", "")
    try:
        require_field_encryption("node password", raw_password)
    except MissingFieldEncryptionKeyError as exc:
        return jsonify({"error": str(exc)}), 400
    password = encrypt_field(raw_password)
    ssh_key_path = d.get("ssh_key_path", "").strip()

    if not name or not host or not node_username:
        return jsonify({"error": "name, host, and username are required"}), 400

    conn = get_connection()
    cur = conn.execute(
        """
        INSERT INTO nodes (user_id, name, host, port, username, password, ssh_key_path)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user["id"], name, host, port, node_username, password, ssh_key_path),
    )
    conn.commit()
    node = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()

    if node and "password" in node:
        node["password"] = True if node["password"] else False
    if node:
        record_audit_event(
            "node.created",
            "node",
            actor=user,
            target_id=node["id"],
            target_name=node["name"],
            details=_node_audit_details(node),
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

    if not _can_read(user, node):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    before = _node_audit_details(node)
    d = request.json or {}
    try:
        port = int(d.get("port") or node["port"])
    except (TypeError, ValueError):
        conn.close()
        return jsonify({"error": "port must be an integer"}), 400
    p = {
        "id": nid,
        "name": d.get("name", "").strip() or node["name"],
        "host": d.get("host", "").strip() or node["host"],
        "port": port,
        "username": d.get("username", "").strip() or node["username"],
        "ssh_key_path": d.get("ssh_key_path", "").strip(),
    }

    # If frontend sends a non-boolean string for password, it's a new password
    new_pass = d.get("password")
    if new_pass is not None and str(new_pass).lower() not in ("true", "false", ""):
        try:
            require_field_encryption("node password", new_pass)
        except MissingFieldEncryptionKeyError as exc:
            conn.close()
            return jsonify({"error": str(exc)}), 400
        p["password"] = encrypt_field(new_pass)
    else:
        p["password"] = node["password"]

    conn.execute(
        """
        UPDATE nodes 
        SET name=:name, host=:host, port=:port, username=:username, password=:password, ssh_key_path=:ssh_key_path
        WHERE id=:id
        """,
        p,
    )
    conn.commit()
    updated = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone())
    conn.close()

    if updated and "password" in updated:
        updated["password"] = True if updated["password"] else False
    if updated:
        record_audit_event(
            "node.updated",
            "node",
            actor=user,
            target_id=updated["id"],
            target_name=updated["name"],
            details={"before": before, "after": _node_audit_details(updated)},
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

    if not _can_read(user, node):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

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
        details=_node_audit_details(node),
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
    if not _can_read(user, node):
        return jsonify({"error": "Permission denied"}), 403

    import paramiko
    from services.executor import decrypt_field

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    connect_args = {
        "hostname": node["host"],
        "port": node["port"],
        "username": node["username"],
        "timeout": 10,
    }
    if node.get("ssh_key_path"):
        connect_args["key_filename"] = node["ssh_key_path"]
    elif node.get("password"):
        connect_args["password"] = decrypt_field(node["password"])

    try:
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
        record_audit_event(
            "node.connection_tested",
            "node",
            actor=user,
            target_id=node["id"],
            target_name=node["name"],
            details={"status": "error"},
        )
        return jsonify({"status": "error", "message": f"Connection failed: {str(e)}"})
