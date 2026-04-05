import logging

from models.database import get_connection

log = logging.getLogger(__name__)

SAMPLE_JOBS = [
    {
        "name": "Hello World",
        "command": 'echo "Hello from CronManager! $(date)"',
        "job_type": "shell",
        "cron_expr": "* * * * *",
        "enabled": 0,
        "tags": '["example"]',
        "description": "Simple test job — run this to verify everything works",
    },
]


def seed_sample_jobs(user_id: int):
    """Insert starter jobs for a newly created user when they have none yet."""
    conn = get_connection()

    count = conn.execute("SELECT COUNT(*) FROM jobs WHERE user_id=?", (user_id,)).fetchone()[0]
    if count > 0:
        conn.close()
        return

    for j in SAMPLE_JOBS:
        conn.execute(
            """
            INSERT INTO jobs
            (user_id, name, command, job_type,
             http_url, http_method, http_headers, http_body,
             ssh_host, ssh_port, cron_expr, enabled, tags,
             env_vars, retry_count, retry_delay, timeout_seconds,
             notify_on_fail, notify_on_recover)
            VALUES
            (?, ?, ?, ?,
             ?, ?, '{}', '',
             ?, ?, ?, ?, ?,
             '{}', 0, 60, 0,
             0, 0)
        """,
            (
                user_id,
                j["name"],
                j.get("command", ""),
                j["job_type"],
                j.get("http_url", ""),
                j.get("http_method", "GET"),
                j.get("ssh_host", ""),
                j.get("ssh_port", 22),
                j["cron_expr"],
                j["enabled"],
                j["tags"],
            ),
        )

    conn.commit()
    conn.close()
    log.info("Seeded %d sample jobs", len(SAMPLE_JOBS))
