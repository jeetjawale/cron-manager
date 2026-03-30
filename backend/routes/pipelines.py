import json
import threading
from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from models.database import get_connection
from services.executor import run_job

pipelines_bp = Blueprint("pipelines", __name__)


def _get_user(username):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


def _can_modify(user, pipeline):
    if user["role"] in ("admin", "manager"):
        return True
    return pipeline["user_id"] == user["id"]


@pipelines_bp.route("/", methods=["GET"])
@jwt_required()
def get_pipelines():
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    # Admin/manager see all pipelines; users see only their own
    if user["role"] in ("admin", "manager"):
        rows = conn.execute(
            "SELECT * FROM pipelines ORDER BY created_at DESC"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM pipelines WHERE user_id=? ORDER BY created_at DESC",
            (user["id"],),
        ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@pipelines_bp.route("/", methods=["POST"])
@jwt_required()
def create_pipeline():
    d = request.json or {}
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    cur = conn.execute(
        """
        INSERT INTO pipelines (user_id, name, steps, enabled)
        VALUES (?, ?, ?, ?)
    """,
        (user["id"], d["name"], json.dumps(d.get("steps", [])), d.get("enabled", 1)),
    )
    conn.commit()
    pipeline = dict(
        conn.execute("SELECT * FROM pipelines WHERE id=?", (cur.lastrowid,)).fetchone()
    )
    conn.close()
    return jsonify(pipeline), 201


@pipelines_bp.route("/<int:pid>", methods=["PUT"])
@jwt_required()
def update_pipeline(pid):
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    pl = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pl:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    # BUG FIX: any user could edit any pipeline
    if not _can_modify(user, dict(pl)):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    d = request.json or {}
    conn.execute(
        """
        UPDATE pipelines SET name=?, steps=?, enabled=? WHERE id=?
    """,
        (d["name"], json.dumps(d.get("steps", [])), d.get("enabled", 1), pid),
    )
    conn.commit()
    pipeline = dict(
        conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    )
    conn.close()
    return jsonify(pipeline)


@pipelines_bp.route("/<int:pid>", methods=["DELETE"])
@jwt_required()
def delete_pipeline(pid):
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    pl = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pl:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    # BUG FIX: any user could delete any pipeline
    if not _can_modify(user, dict(pl)):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    conn.execute("DELETE FROM pipeline_runs WHERE pipeline_id=?", (pid,))
    conn.execute("DELETE FROM pipelines WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    return jsonify({"message": "deleted"})


@pipelines_bp.route("/<int:pid>/run", methods=["POST"])
@jwt_required()
def run_pipeline(pid):
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    pipeline = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pipeline:
        conn.close()
        return jsonify({"error": "Pipeline not found"}), 404
    # BUG FIX: any user could trigger any pipeline
    if not _can_modify(user, dict(pipeline)):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    steps = json.loads(pipeline["steps"] or "[]")
    run_id = conn.execute(
        """
        INSERT INTO pipeline_runs (pipeline_id, started_at, status, step_results)
        VALUES (?, ?, 'running', '[]')
    """,
        (pid, datetime.now().isoformat()),
    ).lastrowid
    conn.commit()
    conn.close()

    def execute_pipeline():
        step_results = []
        status = "success"

        for step in steps:
            job_id = step.get("job_id")
            conn2 = get_connection()
            job = conn2.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            conn2.close()

            if not job:
                step_results.append(
                    {
                        "job_id": job_id,
                        "exit_code": -1,
                        "error": "Job not found",
                        "skipped": False,
                    }
                )
                status = "failed"
                break

            result = run_job(dict(job), triggered_by="pipeline")
            step_results.append(
                {
                    "job_id": job_id,
                    "job_name": job["name"],
                    "exit_code": result["exit_code"],
                    "stdout": result["stdout"][:500],
                    "stderr": result["stderr"][:200],
                }
            )

            if result["exit_code"] != 0:
                status = "failed"
                if step.get("stop_on_fail", True):
                    break

        conn3 = get_connection()
        conn3.execute(
            """
            UPDATE pipeline_runs SET ended_at=?, status=?, step_results=? WHERE id=?
        """,
            (datetime.now().isoformat(), status, json.dumps(step_results), run_id),
        )
        conn3.commit()
        conn3.close()

    threading.Thread(target=execute_pipeline, daemon=True).start()
    return jsonify({"run_id": run_id, "status": "started"})


@pipelines_bp.route("/<int:pid>/runs", methods=["GET"])
@jwt_required()
def get_runs(pid):
    user = _get_user(get_jwt_identity())
    if not user:
        return jsonify({"error": "User not found"}), 404
    conn = get_connection()
    pl = conn.execute("SELECT * FROM pipelines WHERE id=?", (pid,)).fetchone()
    if not pl:
        conn.close()
        return jsonify({"error": "Pipeline not found"}), 404
    if not _can_modify(user, dict(pl)):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    rows = conn.execute(
        """
        SELECT * FROM pipeline_runs WHERE pipeline_id=?
        ORDER BY started_at DESC LIMIT 20
    """,
        (pid,),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])
