import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from config import Config
from models.database import get_connection

from services.audit import record_audit_event
from services.auth_tokens import prune_blocklisted_tokens
from services.job_queue import enqueue_job

log = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def is_scheduler_running():
    return bool(getattr(scheduler, "running", False))


def _managed_job_ids():
    managed = set()
    for job in scheduler.get_jobs():
        job_id = str(job.id)
        if job_id.isdigit():
            managed.add(job_id)
    return managed


def _load_enabled_jobs():
    conn = get_connection()
    try:
        return [dict(row) for row in conn.execute("SELECT * FROM jobs WHERE enabled = 1").fetchall()]
    finally:
        conn.close()


def load_jobs():
    """Load all enabled jobs from DB into scheduler"""
    for job in _load_enabled_jobs():
        schedule_job(job)


def schedule_job(job):
    if not is_scheduler_running():
        return
    parts = job["cron_expr"].split()
    if len(parts) != 5:
        log.warning("Invalid cron for job %s: %s", job["id"], job["cron_expr"])
        return

    trigger = CronTrigger(
        minute=parts[0], hour=parts[1], day=parts[2], month=parts[3], day_of_week=parts[4]
    )

    scheduler.add_job(
        func=enqueue_job,
        trigger=trigger,
        args=[job["id"], "scheduler"],
        kwargs={"run_inline_sync": True},
        id=str(job["id"]),
        name=job["name"],
        replace_existing=True,
        misfire_grace_time=600,
    )
    log.info("Scheduled: %s [%s]", job["name"], job["cron_expr"])


def unschedule_job(job_id):
    if not is_scheduler_running():
        return
    try:
        scheduler.remove_job(str(job_id))
    except Exception:
        pass


def sync_jobs():
    if not is_scheduler_running():
        return

    jobs = _load_enabled_jobs()
    active_ids = {str(job["id"]) for job in jobs}
    scheduled_ids = _managed_job_ids()

    for stale_id in sorted(scheduled_ids - active_ids):
        unschedule_job(stale_id)

    for job in jobs:
        schedule_job(job)


def _clear_stale_running_jobs():
    """Clear jobs stuck in is_running=1 because their worker died."""
    threshold = Config.PROCESS_STALE_JOB_THRESHOLD_SECONDS
    conn = get_connection()
    try:
        result = conn.execute(
            """
            UPDATE jobs
            SET is_running = 0, running_since = NULL, running_instance_id = NULL
            WHERE is_running = 1
              AND running_since < CURRENT_TIMESTAMP - INTERVAL '1 second' * ?
            """,
            (threshold,),
        )
        conn.commit()
        cleared = result.rowcount
        if cleared > 0:
            log.info("Cleared %d stale running job(s)", cleared)
            record_audit_event(
                "scheduler.stale_jobs_cleared",
                "job",
                actor=None,
                details={"cleared_count": cleared, "threshold_seconds": threshold},
            )
    finally:
        conn.close()


def start_scheduler():
    if is_scheduler_running():
        return
    scheduler.start()

    # Periodic cleanup of jobs stuck in running state (worker crashed mid-execution)
    scheduler.add_job(
        func=_clear_stale_running_jobs,
        trigger=CronTrigger(hour="*", minute="*/5"),  # every 5 minutes
        id="__cm_stale_running_cleanup__",
        name="Clear stale running jobs",
        replace_existing=True,
        misfire_grace_time=60,
    )

    # Periodic cleanup of expired token blocklist entries
    scheduler.add_job(
        func=prune_blocklisted_tokens,
        trigger=CronTrigger(hour="*", minute="*/30"),  # every 30 minutes
        id="__cm_blocklist_prune__",
        name="Prune expired token blocklist",
        replace_existing=True,
        misfire_grace_time=300,
    )

    sync_jobs()
    log.info("Scheduler started")
