import logging
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Config, log_runtime_warnings, validate_runtime
from models.database import init_db
from services.auth_tokens import prune_blocklisted_tokens, prune_refresh_tokens
from services.executor import ensure_docker_sandbox_ready, normalize_legacy_env_vars
from services.process_monitor import start_process_heartbeat
from services.scheduler import scheduler, start_scheduler, sync_jobs

if __name__ == "__main__":
    validate_runtime("scheduler")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    log_runtime_warnings(logging.getLogger(__name__), "scheduler")
    init_db()
    start_process_heartbeat("scheduler")
    normalize_legacy_env_vars()
    if not Config.SKIP_SANDBOX_WARMUP:
        ensure_docker_sandbox_ready()
    start_scheduler()
    scheduler.add_job(
        sync_jobs,
        "interval",
        seconds=Config.SCHEDULER_SYNC_SECONDS,
        id="sync_jobs",
        replace_existing=True,
    )
    scheduler.add_job(
        prune_blocklisted_tokens,
        "interval",
        hours=1,
        id="prune_blocklist",
        replace_existing=True,
    )
    scheduler.add_job(
        prune_refresh_tokens,
        "interval",
        hours=1,
        id="prune_refresh_tokens",
        replace_existing=True,
    )
    try:
        import time

        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
