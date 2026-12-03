import logging

from config import Config
from models.database import get_connection

log = logging.getLogger(__name__)


def prune_execution_logs(days=None):
    """
    Delete execution log events older than the configured retention period.
    Default retention is 30 days.
    """
    retention_days = days if days is not None else Config.LOG_RETENTION_DAYS
    if retention_days < 0:
        log.info("Log pruning disabled (LOG_RETENTION_DAYS < 0)")
        return 0

    conn = get_connection()
    try:
        # PostgreSQL syntax for interval
        result = conn.execute(
            """
            DELETE FROM execution_log_events
            WHERE created_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')
            """,
            (retention_days,),
        )
        conn.commit()
        count = result.rowcount
        if count > 0:
            log.info("Pruned %s execution log events older than %s days", count, retention_days)
        return count
    except Exception as e:
        log.error("Failed to prune execution log events: %s", e)
        return 0
    finally:
        conn.close()


def prune_old_executions(days=90):
    """
    Optionally prune old execution records (not just logs) to keep the DB lean.
    By default we keep metadata for 90 days.
    """
    conn = get_connection()
    try:
        result = conn.execute(
            """
            DELETE FROM executions
            WHERE started_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')
            """,
            (days,),
        )
        conn.commit()
        count = result.rowcount
        if count > 0:
            log.info("Pruned %s old execution records older than %s days", count, days)
        return count
    except Exception as e:
        log.error("Failed to prune old executions: %s", e)
        return 0
    finally:
        conn.close()
