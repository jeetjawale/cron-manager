import json


class PipelineValidationError(Exception):
    pass


class PipelinePermissionError(Exception):
    pass


def _as_boolish(value, field_name):
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    raise PipelineValidationError(f"{field_name} must be a boolean")


def ensure_can_modify_pipeline(user, pipeline):
    if not user:
        raise PipelinePermissionError("User not found")
    if user["role"] in ("admin", "manager"):
        return
    if pipeline["user_id"] != user["id"]:
        raise PipelinePermissionError("Permission denied")


def load_pipeline_steps(data, conn):
    steps = data.get("steps", [])
    if not isinstance(steps, list):
        raise PipelineValidationError("steps must be a list")

    normalized = []
    seen_job_ids = set()
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise PipelineValidationError(f"steps[{index}] must be an object")

        job_id = step.get("job_id")
        if not isinstance(job_id, int):
            raise PipelineValidationError(f"steps[{index}].job_id must be an integer")
        if job_id in seen_job_ids:
            raise PipelineValidationError(f"steps[{index}].job_id duplicates an earlier step")

        row = conn.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise PipelineValidationError(f"steps[{index}].job_id does not exist")

        normalized.append(
            {
                "job_id": job_id,
                "stop_on_fail": _as_boolish(
                    step.get("stop_on_fail", True),
                    f"steps[{index}].stop_on_fail",
                ),
            }
        )
        seen_job_ids.add(job_id)

    return normalized


def load_pipeline_payload(data, existing=None, conn=None):
    if data is None:
        data = {}
    if conn is None:
        raise PipelineValidationError("pipeline validation requires a database connection")

    name = (data.get("name") or "").strip()
    if not name:
        raise PipelineValidationError("name is required")

    steps = load_pipeline_steps(data, conn)

    return {
        "name": name,
        "steps": json.dumps(steps),
        "enabled": int(_as_boolish(data.get("enabled", 1), "enabled")),
    }


def serialize_pipeline(pipeline):
    return dict(pipeline) if pipeline else None


def pipeline_audit_details(pipeline):
    item = serialize_pipeline(pipeline)
    steps_value = item.get("steps") if item else []
    if isinstance(steps_value, str):
        steps = json.loads(steps_value or "[]")
    elif isinstance(steps_value, list):
        steps = steps_value
    else:
        steps = []
    return {
        "enabled": bool(item.get("enabled")) if item else False,
        "steps": len(steps),
    }
