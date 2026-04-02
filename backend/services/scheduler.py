import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from models.database import get_connection
from services.executor import run_job

log = logging.getLogger(__name__)

scheduler = BackgroundScheduler()

def load_jobs():
    """Load all enabled jobs from DB into scheduler"""
    conn = get_connection()
    jobs = conn.execute("SELECT * FROM jobs WHERE enabled = 1").fetchall()
    conn.close()

    for job in jobs:
        schedule_job(dict(job))

def schedule_job(job):
    parts = job["cron_expr"].split()
    if len(parts) != 5:
        log.warning("Invalid cron for job %s: %s", job['id'], job['cron_expr'])
        return

    trigger = CronTrigger(
        minute=parts[0], hour=parts[1],
        day=parts[2], month=parts[3], day_of_week=parts[4]
    )

    scheduler.add_job(
        func=run_job,
        trigger=trigger,
        args=[job],
        id=str(job["id"]),
        name=job["name"],
        replace_existing=True
    )
    log.info("Scheduled: %s [%s]", job['name'], job['cron_expr'])

def unschedule_job(job_id):
    try:
        scheduler.remove_job(str(job_id))
    except Exception:
        pass

def start_scheduler():
    scheduler.start()
    load_jobs()
    log.info("Scheduler started")