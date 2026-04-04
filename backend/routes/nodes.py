import json
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection
from services.auth_helpers import get_user_by_username
from services.executor import encrypt_field

nodes_bp = Blueprint("nodes", __name__)


def _row(row):
    return dict(row) if row else None


def _can_read(user, node):
    if user["role"] in ("admin", "manager"):
        return True
    return node["user_id"] == user["id"]


@nodes_bp.route("/", methods=["GET"])
@jwt_required()
def get_nodes():
    username = get_jwt_identity()
    user = get_user_by_username(username)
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
@jwt_required()
def create_node():
    username = get_jwt_identity()
    user = get_user_by_username(username)
    if not user:
        return jsonify({"error": "User not found"}), 404

    d = request.json or {}
    name = d.get("name", "").strip()
    host = d.get("host", "").strip()
    port = int(d.get("port") or 22)
    node_username = d.get("username", "").strip()
    password = encrypt_field(d.get("password", ""))
    ssh_key_path = d.get("ssh_key_path", "").strip()

    if not name or not host or not node_username:
        return jsonify({"error": "name, host, and username are required"}), 400

    conn = get_connection()
    cur = conn.execute(
        """
        INSERT INTO nodes (user_id, name, host, port, username, password, ssh_key_path)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user["id"], name, host, port, node_username, password, ssh_key_path)
    )
    conn.commit()
    node = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()
    
    if node and "password" in node:
        node["password"] = True if node["password"] else False
        
    return jsonify(node), 201


@nodes_bp.route("/<int:nid>", methods=["PUT"])
@jwt_required()
def update_node(nid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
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

    d = request.json or {}
    p = {
        "id": nid,
        "name": d.get("name", "").strip() or node["name"],
        "host": d.get("host", "").strip() or node["host"],
        "port": int(d.get("port") or node["port"]),
        "username": d.get("username", "").strip() or node["username"],
        "ssh_key_path": d.get("ssh_key_path", "").strip(),
    }
    
    # If frontend sends a non-boolean string for password, it's a new password
    new_pass = d.get("password")
    if new_pass is not None and str(new_pass).lower() not in ("true", "false", ""):
        p["password"] = encrypt_field(new_pass)
    else:
        p["password"] = node["password"]

    conn.execute(
        """
        UPDATE nodes 
        SET name=:name, host=:host, port=:port, username=:username, password=:password, ssh_key_path=:ssh_key_path
        WHERE id=:id
        """, p
    )
    conn.commit()
    updated = _row(conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone())
    conn.close()
    
    if updated and "password" in updated:
        updated["password"] = True if updated["password"] else False

    return jsonify(updated)


@nodes_bp.route("/<int:nid>", methods=["DELETE"])
@jwt_required()
def delete_node(nid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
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
    return jsonify({"message": "Node deleted"})


@nodes_bp.route("/<int:nid>/test", methods=["POST"])
@jwt_required()
def test_node(nid):
    username = get_jwt_identity()
    user = get_user_by_username(username)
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
        "timeout": 10
    }
    if node.get("ssh_key_path"):
        connect_args["key_filename"] = node["ssh_key_path"]
    elif node.get("password"):
        connect_args["password"] = decrypt_field(node["password"])

    try:
        client.connect(**connect_args)
        client.close()
        return jsonify({"status": "success", "message": "Successfully connected to node."})
    except Exception as e:
        return jsonify({"status": "error", "message": f"Connection failed: {str(e)}"})
