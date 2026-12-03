import logging
import threading
from contextlib import suppress

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from config import Config
from models.database import get_connection

from services.audit import record_audit_event
from services.auth_tokens import prune_blocklisted_tokens
from services.job_queue import check_queue_backlog, enqueue_job
from services.log_service import prune_execution_logs, prune_old_executions
from services.notifier import notify

log = logging.getLogger(__name__)

# Unique ID for the scheduler leader advisory lock
_LEADER_LOCK_ID = 40675

scheduler = BackgroundScheduler()
_leader_thread = None
_stop_leader_thread = threading.Event()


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
        return [
            dict(row) for row in conn.execute("SELECT * FROM jobs WHERE enabled = 1").fetchall()
        ]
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


def _check_and_alert_backlog():
    """Check if there is a significant backlog in the execution queue and alert if so."""
    try:
        backlog = check_queue_backlog()
        pending = backlog.get("pending", 0)
        oldest_seconds = backlog.get("oldest_pending_seconds", 0)

        # Alert if more than 50 jobs are pending or if any job has been pending for > 10 minutes
        if pending > 50 or oldest_seconds > 600:
            msg = (
                f"⚠️ CronManager Backlog Alert\n"
                f"- Pending jobs: {pending}\n"
                f"- Oldest job pending for: {oldest_seconds // 60}m {oldest_seconds % 60}s\n"
                f"Check worker/runner health."
            )
            log.warning(msg)
            notify(msg)
    except Exception as e:
        log.error("Failed to check queue backlog: %s", e)


def _acquire_leader_lock(conn):
    """Attempt to acquire a session-level advisory lock."""
    try:
        cur = conn.cursor()
        # pg_try_advisory_lock returns true if lock was acquired
        cur.execute("SELECT pg_try_advisory_lock(%s)", (_LEADER_LOCK_ID,))
        result = cur.fetchone()
        return result[0] if result else False
    except Exception as e:
        log.error("Error acquiring advisory lock: %s", e)
        return False


def _leader_election_loop():
    """Background loop to acquire and hold the leader lock."""
    log.info("Starting leader election loop")
    conn = None

    while not _stop_leader_thread.is_set():
        if not is_scheduler_running():
            try:
                if conn is None:
                    conn = get_connection()
                    # Ensure autocommit for session-level locks if it's a raw psycopg2 connection
                    if hasattr(conn, "conn") and hasattr(conn.conn, "set_isolation_level"):
                        conn.conn.set_isolation_level(0)
                    elif hasattr(conn, "set_isolation_level"):
                        conn.set_isolation_level(0)

                if _acquire_leader_lock(conn):
                    log.info("Acquired leader lock. Starting scheduler.")
                    _start_scheduler_internal()
                else:
                    log.debug("Leader lock held by another instance. Standing by.")
            except Exception as e:
                log.error("Leader election error: %s", e)
                if conn:
                    with suppress(Exception):
                        conn.close()
                    conn = None
        else:
            # We are the leader. Check if connection is still alive.
            try:
                cur = conn.cursor()
                cur.execute("SELECT 1")
            except Exception:
                log.warning("Leader connection lost. Stopping scheduler.")
                stop_scheduler_internal()
                if conn:
                    with suppress(Exception):
                        conn.close()
                    conn = None

        _stop_leader_thread.wait(Config.SCHEDULER_SYNC_SECONDS)

    if conn:
        with suppress(Exception):
            conn.close()


def _start_scheduler_internal():
    """The actual scheduler startup logic, called only when leader."""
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

    # Periodic log pruning (Daily at 3 AM)
    scheduler.add_job(
        func=prune_execution_logs,
        trigger=CronTrigger(hour=3, minute=0),
        id="__cm_log_prune__",
        name="Prune old execution logs",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Periodic execution metadata pruning (Daily at 4 AM)
    scheduler.add_job(
        func=prune_old_executions,
        trigger=CronTrigger(hour=4, minute=0),
        id="__cm_exec_prune__",
        name="Prune old execution metadata",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Periodic backlog alerting (Every 15 minutes)
    scheduler.add_job(
        func=_check_and_alert_backlog,
        trigger=CronTrigger(hour="*", minute="*/15"),
        id="__cm_backlog_alerting__",
        name="Check queue backlog and alert",
        replace_existing=True,
        misfire_grace_time=300,
    )

    # Periodic job sync from DB
    scheduler.add_job(
        func=sync_jobs,
        trigger="interval",
        seconds=Config.SCHEDULER_SYNC_SECONDS,
        id="__cm_job_sync__",
        name="Sync jobs from DB",
        replace_existing=True,
    )

    sync_jobs()
    log.info("Scheduler internal engine started as leader")


def start_scheduler():
    """Start the leader election thread which will start the scheduler when ready."""
    global _leader_thread
    if _leader_thread and _leader_thread.is_alive():
        return

    _stop_leader_thread.clear()
    _leader_thread = threading.Thread(target=_leader_election_loop, daemon=True)
    _leader_thread.start()


def stop_scheduler():
    """Stop the leader election loop and the scheduler."""
    _stop_leader_thread.set()
    stop_scheduler_internal()


def stop_scheduler_internal():
    if is_scheduler_running():
        scheduler.shutdown()
        log.info("Scheduler engine stopped")
