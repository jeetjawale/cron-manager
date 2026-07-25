import logging

from models.database import get_connection

log = logging.getLogger(__name__)


def save_and_notify(job, result):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO executions
        (job_id,started_at,ended_at,exit_code,stdout,stderr,cpu_used,mem_used,triggered_by)
        VALUES (:job_id,:started_at,:ended_at,:exit_code,:stdout,:stderr,:cpu_used,:mem_used,:triggered_by)
    """,
        result,
    )

    prev_status = job.get("last_status", "unknown")
    new_status = "success" if result["exit_code"] == 0 else "failed"
    conn.execute("UPDATE jobs SET last_status=? WHERE id=?", (new_status, job["id"]))
    conn.commit()
    conn.close()

    try:
        from services.notifier import notify_user

        should_notify = (new_status == "failed" and job.get("notify_on_fail")) or (
            new_status == "success" and prev_status == "failed" and job.get("notify_on_recover")
        )

        if should_notify:
            owner = None
            if job.get("user_id"):
                nc = get_connection()
                row = nc.execute(
                    "SELECT email, telegram_chat_id FROM users WHERE id=?",
                    (job["user_id"],),
                ).fetchone()
                nc.close()
                owner = dict(row) if row else None

            if new_status == "failed" and job.get("notify_on_fail"):
                target = job.get("command") or job.get("http_url") or job.get("ssh_host") or ""
                notify_user(
                    f"❌ Job Failed: *{job['name']}*\n`{target}`\n\n{result['stderr'][:300]}",
                    owner,
                )
            elif (
                new_status == "success" and prev_status == "failed" and job.get("notify_on_recover")
            ):
                notify_user(
                    f"✅ Job Recovered: *{job['name']}* is working again",
                    owner,
                )
    except Exception as exc:
        log.error(
            "Failed to send failure notification for job %s: %s",
            job.get("id"),
            exc,
        )
