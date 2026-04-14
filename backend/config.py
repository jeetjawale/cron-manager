import os
from datetime import timedelta
from typing import Iterable
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name, default):
    return os.getenv(name, "true" if default else "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _is_local_origin(url):
    if not url:
        return False
    try:
        host = urlparse(url).hostname
    except Exception:
        return False
    return host in {"localhost", "127.0.0.1"}


class Config:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    PORT = int(os.getenv("PORT", "5000"))
    DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
    DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", "2"))
    DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "20"))
    WORKER_POLL_SECONDS = float(os.getenv("WORKER_POLL_SECONDS", "1.0"))
    SCHEDULER_SYNC_SECONDS = int(os.getenv("SCHEDULER_SYNC_SECONDS", "15"))
    PROCESS_STALE_JOB_THRESHOLD_SECONDS = int(os.getenv("PROCESS_STALE_JOB_THRESHOLD_SECONDS", "3600"))
    PROCESS_HEARTBEAT_SECONDS = int(os.getenv("PROCESS_HEARTBEAT_SECONDS", "5"))
    PROCESS_STALE_SECONDS = int(os.getenv("PROCESS_STALE_SECONDS", "20"))
    RUNNER_POLL_SECONDS = float(os.getenv("RUNNER_POLL_SECONDS", "1.0"))
    RUNNER_TASK_TIMEOUT_GRACE_SECONDS = int(os.getenv("RUNNER_TASK_TIMEOUT_GRACE_SECONDS", "15"))
    WORKER_MODE = os.getenv("WORKER_MODE", "external").strip().lower()
    RUN_SCHEDULER = _env_bool("RUN_SCHEDULER", True)
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
    DEBUG = _env_bool("DEBUG", True)
    PASSWORD_RESET_DEBUG_TOKENS = _env_bool("PASSWORD_RESET_DEBUG_TOKENS", DEBUG) or DEBUG
    INITIAL_ADMIN_BOOTSTRAP_TOKEN = os.getenv("INITIAL_ADMIN_BOOTSTRAP_TOKEN", "").strip()
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "example-jwt-secret-do-not-use-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "15")))
    REFRESH_TOKEN_EXPIRES = timedelta(days=int(os.getenv("REFRESH_TOKEN_DAYS", "30")))
    REFRESH_TOKEN_COOKIE_NAME = os.getenv("REFRESH_TOKEN_COOKIE_NAME", "cm_refresh_token")
    COOKIE_SECURE = _env_bool("COOKIE_SECURE", not DEBUG)
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = os.getenv("SMTP_PORT", "587")
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASS = os.getenv("SMTP_PASS", "")
    SMTP_TO = os.getenv("SMTP_TO", "")
    FIELD_ENCRYPT_KEY = os.getenv("FIELD_ENCRYPT_KEY", "")
    SSH_KEY_ROOT = os.getenv("SSH_KEY_ROOT", "").strip()
    NORMALIZE_LEGACY_SECRETS_ON_STARTUP = _env_bool("NORMALIZE_LEGACY_SECRETS_ON_STARTUP", True)
    SHELL_RUNNER = os.getenv("SHELL_RUNNER", "docker").lower()
    ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK = _env_bool("ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK", False)
    UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED = _env_bool(
        "UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED", False
    )
    ENFORCE_RUNTIME_GUARDS = _env_bool("ENFORCE_RUNTIME_GUARDS", True)
    DOCKER_SANDBOX_IMAGE = os.getenv("DOCKER_SANDBOX_IMAGE", "busybox:1.36.1")
    DOCKER_SANDBOX_CPUS = os.getenv("DOCKER_SANDBOX_CPUS", "1.0")
    DOCKER_SANDBOX_MEMORY = os.getenv("DOCKER_SANDBOX_MEMORY", "256m")
    DOCKER_SANDBOX_PIDS_LIMIT = int(os.getenv("DOCKER_SANDBOX_PIDS_LIMIT", "128"))
    DOCKER_SANDBOX_TMPFS_SIZE = os.getenv("DOCKER_SANDBOX_TMPFS_SIZE", "64m")
    SKIP_SANDBOX_WARMUP = _env_bool("SKIP_SANDBOX_WARMUP", False)


def validate_runtime(process_role="api"):
    errors = []

    if not Config.DATABASE_URL:
        errors.append("DATABASE_URL is required")
    if Config.WORKER_MODE not in {"inline", "external"}:
        errors.append("WORKER_MODE must be 'inline' or 'external'")
    if Config.SHELL_RUNNER not in {"docker", "local"}:
        errors.append("SHELL_RUNNER must be 'docker' or 'local'")
    if process_role not in {"api", "worker", "scheduler", "runner"}:
        errors.append("process_role must be api, worker, scheduler, or runner")

    if not Config.DEBUG:
        if process_role == "api" and Config.RUN_SCHEDULER:
            errors.append(
                "RUN_SCHEDULER=true is not allowed for the api process when DEBUG=false; "
                "run the dedicated scheduler process instead"
            )
        if Config.WORKER_MODE == "inline":
            errors.append("WORKER_MODE=inline is only allowed when DEBUG=true")
        if Config.SHELL_RUNNER != "docker":
            errors.append("SHELL_RUNNER=docker is required when DEBUG=false")
        if Config.ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK:
            errors.append("ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK=true is only allowed when DEBUG=true")
        if not Config.COOKIE_SECURE and not _is_local_origin(Config.FRONTEND_URL):
            errors.append("COOKIE_SECURE=true is required when DEBUG=false")
        if Config.JWT_SECRET_KEY == "example-jwt-secret-do-not-use-in-production":
            errors.append("JWT_SECRET_KEY must be changed before running with DEBUG=false")
        if len(Config.JWT_SECRET_KEY) < 32:
            errors.append("JWT_SECRET_KEY must be at least 32 characters long")
        if not Config.FIELD_ENCRYPT_KEY:
            errors.append("FIELD_ENCRYPT_KEY is required when DEBUG=false")
    if Config.ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK and not Config.UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED:
        errors.append(
            "UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED=true is required when "
            "ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK=true"
        )

    if errors and Config.ENFORCE_RUNTIME_GUARDS:
        raise RuntimeError("Invalid runtime configuration:\n- " + "\n- ".join(errors))

    return errors


def iter_runtime_warnings(process_role="api") -> Iterable[str]:
    if Config.SHELL_RUNNER == "docker":
        yield (
            f"{process_role} is configured for Docker-backed shell execution. "
            "If this process can access the Docker socket or Docker daemon, treat it as high trust."
        )
        yield (
            "Shell jobs are isolated from the job's perspective, but Docker daemon access still expands "
            "the host compromise boundary."
        )
    else:
        yield (
            f"{process_role} is configured for local shell execution. "
            "Shell jobs run directly on the host and should be treated as fully privileged."
        )

    if Config.ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK:
        yield (
            "Unsafe local shell fallback is enabled. Docker execution failures may downgrade to direct "
            "host shell execution in DEBUG mode."
        )

    if Config.SKIP_SANDBOX_WARMUP:
        yield("Docker sandbox warmup is disabled via SKIP_SANDBOX_WARMUP=true.")

    if process_role == "api" and Config.RUN_SCHEDULER:
        yield(
            "Embedded scheduler startup in the api process is intended for debug/local use only. "
            "Production deployments should run backend/scripts/run_scheduler.py separately."
        )


def log_runtime_warnings(logger, process_role="api"):
    for warning in iter_runtime_warnings(process_role):
        logger.warning(warning)
