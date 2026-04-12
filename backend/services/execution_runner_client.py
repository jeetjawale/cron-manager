from datetime import datetime, timezone

from config import Config

from services.execution_persistence import save_and_notify
from services.execution_runner_queue import enqueue_runner_task, wait_for_runner_task
from services.execution_runners import run_shell
from services.execution_runtime import emit_log


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def _failed_runner_result(job, triggered_by, message, started_at):
    result = {
        "job_id": job["id"],
        "started_at": started_at,
        "ended_at": _utc_now_iso(),
        "exit_code": -1,
        "stdout": "",
        "stderr": message,
        "cpu_used": 0,
        "mem_used": 0,
        "triggered_by": triggered_by,
    }
    emit_log(job["id"], {"type": "stderr", "data": message})
    emit_log(job["id"], {"type": "done", "exit_code": -1})
    save_and_notify(job, result)
    return result


def run_shell_via_runner(job, triggered_by, queue_id=None):
    if Config.WORKER_MODE == "inline":
        return run_shell(job, triggered_by, queue_id=queue_id)

    started_at = _utc_now_iso()
    task_id = enqueue_runner_task(job["id"], triggered_by, queue_id=queue_id)
    timeout_seconds = int(job.get("timeout_seconds") or 0) or 30
    deadline = timeout_seconds + Config.RUNNER_TASK_TIMEOUT_GRACE_SECONDS
    task = wait_for_runner_task(task_id, timeout_seconds=deadline)
    if not task:
        return _failed_runner_result(
            job,
            triggered_by,
            f"Shell runner task {task_id} timed out waiting for runner service",
            started_at,
        )

    if task.get("result_payload"):
        try:
            import json

            result = json.loads(task["result_payload"])
            save_and_notify(job, result)
            return result
        except Exception:
            pass

    error = task.get("error") or f"Shell runner task {task_id} failed"
    return _failed_runner_result(job, triggered_by, error, started_at)
