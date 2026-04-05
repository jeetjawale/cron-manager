import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from models.database import get_connection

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


def start_scheduler():
    if is_scheduler_running():
        return
    scheduler.start()
    sync_jobs()
    log.info("Scheduler started")
