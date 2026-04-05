from config import Config

from services.executor import run_job
from services.job_queue import enqueue_job


def can_run_job_directly_from_api():
    return Config.DEBUG and Config.WORKER_MODE == "inline"


def request_job_run(job, actor, wait=False):
    if wait:
        if not can_run_job_directly_from_api():
            raise RuntimeError(
                "Synchronous API execution is only available when DEBUG=true and WORKER_MODE=inline"
            )
        return {
            "mode": "sync",
            "result": run_job(job, triggered_by="manual"),
        }

    queue_id = enqueue_job(job["id"], "manual", requested_by_user_id=actor["id"])
    return {
        "mode": "async",
        "queue_id": queue_id,
    }
