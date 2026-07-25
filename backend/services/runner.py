import logging

from config import Config

from services.execution_runner_queue import (
    load_runner_job,
    mark_runner_task_failed,
    mark_runner_task_finished,
    run_runner_loop,
)
from services.execution_runners import run_shell

log = logging.getLogger(__name__)


def _process_runner_task(task):
    task_id = task["id"]
    payload = load_runner_job(task_id)
    if not payload:
        mark_runner_task_failed(task_id, "Job no longer exists")
        return

    try:
        result = run_shell(
            payload,
            triggered_by=payload["triggered_by"],
            queue_id=payload.get("queue_id"),
            persist_result=False,
        )
        mark_runner_task_finished(task_id, result)
    except Exception as exc:
        log.exception("Runner task %s failed", task_id)
        mark_runner_task_failed(task_id, str(exc))


def start_runner(run_once=False):
    log.info("Runner started")
    run_runner_loop(
        run_once=run_once,
        poll_seconds=Config.RUNNER_POLL_SECONDS,
        handler=_process_runner_task,
    )
