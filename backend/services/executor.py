import logging
import time
from datetime import datetime, timezone

from services.execution_crypto import (
    MissingFieldEncryptionKeyError,
    decrypt_field,
    encrypt_field,
    normalize_legacy_env_vars,
    require_field_encryption,
)
from services.execution_runner_client import run_shell_via_runner
from services.execution_runners import (
    ensure_docker_sandbox_ready,
)
from services.execution_runners import (
    run_http as _run_http,
)
from services.execution_runners import (
    run_port as _run_port,
)
from services.execution_runners import (
    run_ssh as _run_ssh,
)
from services.execution_runtime import (
    cancel_job,
    clear_log_context,
    emit_log,
    is_job_running,
    set_log_context,
    set_socketio,
)
from services.execution_runtime import (
    mark_done as _mark_done,
)
from services.execution_runtime import (
    mark_running as _mark_running,
)

log = logging.getLogger(__name__)

__all__ = [
    "MissingFieldEncryptionKeyError",
    "cancel_job",
    "decrypt_field",
    "encrypt_field",
    "ensure_docker_sandbox_ready",
    "is_job_running",
    "normalize_legacy_env_vars",
    "require_field_encryption",
    "run_job",
    "set_socketio",
]


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def run_job(job, triggered_by="scheduler", queue_id=None):
    job_data = job if isinstance(job, dict) else dict(job)
    job_id = job_data["id"]

    if not _mark_running(job_id):
        log.info("Skipping duplicate concurrent run for job %s", job_id)
        return {
            "job_id": job_id,
            "started_at": _utc_now_iso(),
            "ended_at": _utc_now_iso(),
            "exit_code": -3,
            "stdout": "",
            "stderr": "Skipped duplicate concurrent run",
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }

    try:
        set_log_context(job_id, queue_id)
        job_type = job_data.get("job_type", "shell")
        # BUG-012 fix: Validate retry configuration with bounds checking
        retry_count = int(job_data.get("retry_count") or 0)
        retry_delay = int(job_data.get("retry_delay") or 60)

        # Enforce reasonable limits
        if retry_count < 0 or retry_count > 10:
            log.warning("Invalid retry_count %s for job %s, using 0", retry_count, job_id)
            retry_count = 0
        if retry_delay < 1 or retry_delay > 3600:
            log.warning("Invalid retry_delay %s for job %s, using 60", retry_delay, job_id)
            retry_delay = 60

        runners = {
            "http": _run_http,
            "ssh": _run_ssh,
            "port": _run_port,
        }
        runner = runners.get(job_type, run_shell_via_runner)

        emit_log(job_id, {"type": "start", "triggered_by": triggered_by})
        result = runner(job_data, triggered_by, queue_id=queue_id)

        if result["exit_code"] != 0 and result["exit_code"] != -4:
            current_attempt = 0
            if str(triggered_by).startswith("retry-"):
                try:
                    current_attempt = int(str(triggered_by).split("-")[1])
                except (IndexError, ValueError):
                    current_attempt = 0

            if current_attempt < retry_count:
                next_attempt = current_attempt + 1
                retry_label = f"retry-{next_attempt}"
                emit_log(
                    job_id,
                    {
                        "type": "stdout",
                        "data": f"\n⟳ Retry {next_attempt}/{retry_count} scheduled in {retry_delay}s...\n",
                    },
                )
                from services.job_queue import enqueue_job

                enqueue_job(job_id, triggered_by=retry_label, delay_seconds=retry_delay)

        return result
    finally:
        clear_log_context(job_id)
        _mark_done(job_id)
