import secrets
import threading

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection
from services.auth_helpers import get_user_by_username
from services.executor import run_job

webhooks_bp = Blueprint("webhooks", __name__)


@webhooks_bp.route("/generate/<int:jid>", methods=["POST"])
@jwt_required()
def generate_webhook(jid):
    user = get_user_by_username(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if not job:
        conn.close()
        return jsonify({"error": "Job not found"}), 404
    if user["role"] == "user" and job["user_id"] != user["id"]:
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    secret = secrets.token_urlsafe(24)
    conn.execute("UPDATE jobs SET webhook_secret=? WHERE id=?", (secret, jid))
    conn.commit()
    conn.close()
    return jsonify({"webhook_secret": secret, "job_id": jid})


@webhooks_bp.route("/trigger/<secret>", methods=["POST", "GET"])
def trigger_webhook(secret):
    # Intentionally no auth — the secret itself is the auth mechanism
    conn = get_connection()
    job = conn.execute(
        "SELECT * FROM jobs WHERE webhook_secret=?", (secret,)
    ).fetchone()
    conn.close()

    if not job:
        return jsonify({"error": "Invalid webhook secret"}), 404
    if not job["enabled"]:
        return jsonify({"error": "Job is disabled"}), 403

    def _execute():
        run_job(dict(job), triggered_by="webhook")

    threading.Thread(target=_execute, daemon=True).start()
    return jsonify(
        {
            "job_id": job["id"],
            "job_name": job["name"],
            "status": "started",
            "triggered_by": "webhook",
        }
    )


@webhooks_bp.route("/revoke/<int:jid>", methods=["DELETE"])
@jwt_required()
def revoke_webhook(jid):
    user = get_user_by_username(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404

    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if not job:
        conn.close()
        return jsonify({"error": "Job not found"}), 404
    if user["role"] == "user" and job["user_id"] != user["id"]:
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    conn.execute("UPDATE jobs SET webhook_secret=NULL WHERE id=?", (jid,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Webhook revoked"})
