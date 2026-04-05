import secrets

from flask import Blueprint, jsonify
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.job_queue import enqueue_job

webhooks_bp = Blueprint("webhooks", __name__)


@webhooks_bp.route("/generate/<int:jid>", methods=["POST"])
@auth_required()
def generate_webhook(jid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_webhooks"):
        return jsonify({"error": "Permission denied"}), 403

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
    record_audit_event(
        "webhook.generated",
        "job",
        actor=user,
        target_id=job["id"],
        target_name=job["name"],
    )
    return jsonify({"webhook_secret": secret, "job_id": jid})


@webhooks_bp.route("/trigger/<secret>", methods=["POST", "GET"])
def trigger_webhook(secret):
    # Intentionally no auth — the secret itself is the auth mechanism
    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE webhook_secret=?", (secret,)).fetchone()
    conn.close()

    if not job:
        return jsonify({"error": "Invalid webhook secret"}), 404
    if not job["enabled"]:
        return jsonify({"error": "Job is disabled"}), 403

    queue_id = enqueue_job(job["id"], "webhook")
    return jsonify(
        {
            "job_id": job["id"],
            "job_name": job["name"],
            "status": "queued",
            "triggered_by": "webhook",
            "queue_id": queue_id,
        }
    )


@webhooks_bp.route("/revoke/<int:jid>", methods=["DELETE"])
@auth_required()
def revoke_webhook(jid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_webhooks"):
        return jsonify({"error": "Permission denied"}), 403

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
    record_audit_event(
        "webhook.revoked",
        "job",
        actor=user,
        target_id=job["id"],
        target_name=job["name"],
    )
    return jsonify({"message": "Webhook revoked"})
