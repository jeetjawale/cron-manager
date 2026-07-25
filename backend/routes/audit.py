import json

from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.auth_helpers import auth_required, get_request_user, request_has_permission

audit_bp = Blueprint("audit", __name__)


@audit_bp.route("/", methods=["GET"])
@auth_required()
def list_audit_logs():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "view_audit_log"):
        return jsonify({"error": "Permission denied"}), 403

    try:
        limit = int(request.args.get("limit", 100))
    except (TypeError, ValueError):
        return jsonify({"error": "limit must be an integer"}), 400
    limit = max(1, min(limit, 200))

    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM audit_logs ORDER BY occurred_at DESC, id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()

    logs = []
    for row in rows:
        item = dict(row)
        try:
            item["details"] = json.loads(item.get("details") or "{}")
        except Exception:
            item["details"] = {}
        logs.append(item)

    return jsonify(logs)
