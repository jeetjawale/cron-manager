import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import validate_runtime


def main():
    validate_runtime("api")
    validate_runtime("worker")
    validate_runtime("scheduler")
    validate_runtime("runner")

    from app import app

    client = app.test_client()
    response = client.get("/api/health")
    if response.status_code != 200:
        raise SystemExit(f"production smoke check failed: /api/health returned {response.status_code}")


if __name__ == "__main__":
    main()
