import logging

from models.database import get_connection

log = logging.getLogger(__name__)

SAMPLE_JOBS = [
    {
        'name':        'System Health Check',
        'command':     'echo "CPU: $(top -bn1 | grep load | awk \'{printf "%.2f", $(NF-2)}\')%" && echo "Disk: $(df -h / | awk \'NR==2{print $5}\')" && echo "Memory: $(free -m | awk \'NR==2{printf "%.1f%%", $3*100/$2}\')"',
        'job_type':    'shell',
        'cron_expr':   '*/5 * * * *',
        'enabled':     0,
        'tags':        '["monitoring","system"]',
        'description': 'Monitor CPU, disk and memory every 5 minutes',
    },
    {
        'name':        'Ping Google DNS',
        'command':     '',
        'job_type':    'port',
        'ssh_host':    '8.8.8.8',
        'ssh_port':    53,
        'cron_expr':   '*/5 * * * *',
        'enabled':     0,
        'tags':        '["monitoring","network"]',
        'description': 'Check if Google DNS port 53 is reachable',
    },
    {
        'name':        'Check Website',
        'command':     '',
        'job_type':    'http',
        'http_url':    'https://example.com',
        'http_method': 'GET',
        'cron_expr':   '*/10 * * * *',
        'enabled':     0,
        'tags':        '["monitoring","http"]',
        'description': 'Ping a website every 10 minutes',
    },
    {
        'name':        'Clean Temp Files',
        'command':     'find /tmp -type f -mtime +7 -delete && echo "Cleaned files older than 7 days"',
        'job_type':    'shell',
        'cron_expr':   '0 2 * * *',
        'enabled':     0,
        'tags':        '["cleanup","daily"]',
        'description': 'Delete temp files older than 7 days at 2am daily',
    },
    {
        'name':        'Disk Usage Report',
        'command':     'df -h && echo "---" && du -sh /* 2>/dev/null | sort -rh | head -10',
        'job_type':    'shell',
        'cron_expr':   '0 8 * * 1',
        'enabled':     0,
        'tags':        '["monitoring","weekly"]',
        'description': 'Weekly disk usage report every Monday at 8am',
    },
    {
        'name':        'Hello World',
        'command':     'echo "Hello from CronManager! $(date)"',
        'job_type':    'shell',
        'cron_expr':   '* * * * *',
        'enabled':     0,
        'tags':        '["example"]',
        'description': 'Simple test job — run this to verify everything works',
    },
]

def seed_sample_jobs(user_id: int):
    """Insert sample jobs for a new admin user. Only runs once."""
    conn = get_connection()

    # Check if already seeded
    count = conn.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]
    if count > 0:
        conn.close()
        return

    for j in SAMPLE_JOBS:
        conn.execute("""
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
        """, (
            user_id,
            j['name'],
            j.get('command', ''),
            j['job_type'],
            j.get('http_url', ''),
            j.get('http_method', 'GET'),
            j.get('ssh_host', ''),
            j.get('ssh_port', 22),
            j['cron_expr'],
            j['enabled'],
            j['tags'],
        ))

    conn.commit()
    conn.close()
    log.info("Seeded %d sample jobs", len(SAMPLE_JOBS))