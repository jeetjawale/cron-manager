import json
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from models.database import get_connection
from services.audit import record_audit_event
from services.auth_helpers import auth_required, get_request_user, request_has_permission
from services.job_queue import enqueue_pipeline_run, kick_worker_once, request_pipeline_cancel
from services.pipeline_service import (
    PipelinePermissionError,
    PipelineValidationError,
    ensure_can_modify_pipeline,
    ensure_pipeline_steps_accessible,
    load_pipeline_payload,
    pipeline_audit_details,
    serialize_pipeline,
)

pipelines_bp = Blueprint("pipelines", __name__)


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


@pipelines_bp.route("/", methods=["GET"])
@auth_required()
def get_pipelines():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    # Admin/manager see all pipelines; users see only their own
    if user["role"] in ("admin", "manager"):
        rows = conn.execute("SELECT * FROM pipelines ORDER BY created_at DESC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM pipelines WHERE user_id=? ORDER BY created_at DESC",
            (user["id"],),
        ).fetchall()
    conn.close()
    return jsonify([serialize_pipeline(r) for r in rows])


@pipelines_bp.route("/", methods=["POST"])
@auth_required()
def create_pipeline():
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403
    try:
        conn = get_connection()
        payload = load_pipeline_payload(request.json or {}, conn=conn, user=user)
    except (PipelineValidationError, PipelinePermissionError) as exc:
        if "conn" in locals():
            conn.close()
        return jsonify({"error": str(exc)}), 403 if isinstance(
            exc, PipelinePermissionError
        ) else 400

    cur = conn.execute(
        """
        INSERT INTO pipelines (user_id, name, steps, enabled)
        VALUES (?, ?, ?, ?)
    """,
        (user["id"], payload["name"], payload["steps"], payload["enabled"]),
    )
    conn.commit()
    pipeline = serialize_pipeline(
        conn.execute("SELECT * FROM pipelines WHERE id=?", (cur.lastrowid,)).fetchone()
    )
    conn.close()
    record_audit_event(
        "pipeline.created",
        "pipeline",
        actor=user,
        target_id=pipeline["id"],
        target_name=pipeline["name"],
        details=pipeline_audit_details(pipeline),
    )
    return jsonify(pipeline), 201


@pipelines_bp.route("/<int:pid>", methods=["PUT"])
@auth_required()
def update_pipeline(pid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    pl = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pl:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    pipeline = serialize_pipeline(pl)
    try:
        ensure_can_modify_pipeline(user, pipeline)
    except PipelinePermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    try:
        payload = load_pipeline_payload(request.json or {}, existing=pipeline, conn=conn, user=user)
    except (PipelineValidationError, PipelinePermissionError) as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403 if isinstance(
            exc, PipelinePermissionError
        ) else 400

    before = pipeline_audit_details(pipeline)
    conn.execute(
        """
        UPDATE pipelines SET name=?, steps=?, enabled=? WHERE id=?
    """,
        (payload["name"], payload["steps"], payload["enabled"], pid),
    )
    conn.commit()
    pipeline = serialize_pipeline(
        conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    )
    conn.close()
    record_audit_event(
        "pipeline.updated",
        "pipeline",
        actor=user,
        target_id=pipeline["id"],
        target_name=pipeline["name"],
        details={"before": before, "after": pipeline_audit_details(pipeline)},
    )
    return jsonify(pipeline)


@pipelines_bp.route("/<int:pid>", methods=["DELETE"])
@auth_required()
def delete_pipeline(pid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    pl = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pl:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    pipeline = serialize_pipeline(pl)
    try:
        ensure_can_modify_pipeline(user, pipeline)
        ensure_pipeline_steps_accessible(user, pipeline["steps"], conn)
    except PipelinePermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403
    except PipelineValidationError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 400

    conn.execute("DELETE FROM pipeline_runs WHERE pipeline_id=?", (pid,))
    conn.execute("DELETE FROM pipelines WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    record_audit_event(
        "pipeline.deleted",
        "pipeline",
        actor=user,
        target_id=pl["id"],
        target_name=pl["name"],
        details=pipeline_audit_details(pipeline),
    )
    return jsonify({"message": "deleted"})


@pipelines_bp.route("/<int:pid>/run", methods=["POST"])
@auth_required()
def run_pipeline(pid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    pipeline = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pipeline:
        conn.close()
        return jsonify({"error": "Pipeline not found"}), 404
    pipeline = serialize_pipeline(pipeline)
    try:
        ensure_can_modify_pipeline(user, pipeline)
    except PipelinePermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403

    steps = json.loads(pipeline["steps"] or "[]")
    run_id = conn.execute(
        """
        INSERT INTO pipeline_runs (pipeline_id, started_at, status, step_results)
        VALUES (?, ?, 'pending', '[]')
    """,
        (pid, _utc_now_iso()),
    ).lastrowid
    queue_id = enqueue_pipeline_run(run_id, "manual", requested_by_user_id=user["id"], conn=conn)
    conn.commit()
    conn.close()
    kick_worker_once()
    record_audit_event(
        "pipeline.run_requested",
        "pipeline",
        actor=user,
        target_id=pipeline["id"],
        target_name=pipeline["name"],
        details={"steps": len(steps), "run_id": run_id, "queue_id": queue_id},
    )
    return jsonify({"run_id": run_id, "queue_id": queue_id, "status": "queued"})


@pipelines_bp.route("/<int:pid>/runs", methods=["GET"])
@auth_required()
def get_runs(pid):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403
    conn = get_connection()
    pl = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pl:
        conn.close()
        return jsonify({"error": "Pipeline not found"}), 404
    try:
        ensure_can_modify_pipeline(user, serialize_pipeline(pl))
    except PipelinePermissionError as exc:
        conn.close()
        return jsonify({"error": str(exc)}), 403
    rows = conn.execute(
        """
        SELECT * FROM pipeline_runs WHERE pipeline_id=?
        ORDER BY started_at DESC LIMIT 20
    """,
        (pid,),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@pipelines_bp.route("/runs/<int:run_id>/cancel", methods=["POST"])
@auth_required()
def cancel_pipeline_run(run_id):
    user = get_request_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not request_has_permission(user, "manage_pipelines"):
        return jsonify({"error": "Permission denied"}), 403

    conn = get_connection()
    try:
        run = conn.execute(
            """
            SELECT pr.*, p.name AS pipeline_name, p.user_id
            FROM pipeline_runs pr
            JOIN pipelines p ON p.id = pr.pipeline_id
            WHERE pr.id=?
            """,
            (run_id,),
        ).fetchone()
    finally:
        conn.close()
    if not run:
        return jsonify({"error": "Pipeline run not found"}), 404
    run = dict(run)
    try:
        ensure_can_modify_pipeline(user, run)
    except PipelinePermissionError as exc:
        return jsonify({"error": str(exc)}), 403

    updates = request_pipeline_cancel(run_id)
    if not updates:
        return jsonify({"error": "Pipeline run is not active"}), 409
    if any(entry["status"] == "cancelled" for entry in updates):
        conn = get_connection()
        conn.execute(
            "UPDATE pipeline_runs SET status='cancelled', ended_at=CURRENT_TIMESTAMP WHERE id=?",
            (run_id,),
        )
        conn.commit()
        conn.close()
    record_audit_event(
        "pipeline.cancel_requested",
        "pipeline_run",
        actor=user,
        target_id=run_id,
        target_name=run["pipeline_name"],
        details={"queue_ids": [entry["id"] for entry in updates]},
    )
    return jsonify({"status": "cancel_requested", "run_id": run_id, "queue_updates": updates})
