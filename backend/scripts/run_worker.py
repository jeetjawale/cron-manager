import logging
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import log_runtime_warnings, validate_runtime
from models.database import init_db
from services.process_monitor import start_process_heartbeat
from services.worker import start_worker

if __name__ == "__main__":
    validate_runtime("worker")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    log_runtime_warnings(logging.getLogger(__name__), "worker")
    init_db()
    start_process_heartbeat("worker")
    start_worker()
