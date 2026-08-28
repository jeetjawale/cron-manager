import logging
import os
import time as _time
import uuid

from config import Config, log_runtime_warnings, validate_runtime

# ── Logging ──────────────────────────────────────────────────────────────────
# FORMAT: timestamp  level  logger-name: message
# In Docker / production stdout is captured by the container runtime.
# In dev you see the same output in your terminal.
logging.basicConfig(
    level=logging.DEBUG if Config.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
# Silence noisy third-party loggers unless something actually breaks
logging.getLogger("apscheduler").setLevel(logging.WARNING)
logging.getLogger("werkzeug").setLevel(logging.WARNING)
logging.getLogger("engineio").setLevel(logging.WARNING)
logging.getLogger("socketio").setLevel(logging.WARNING)

log = logging.getLogger(__name__)
validate_runtime("api")
log_runtime_warnings(log, "api")

from functools import wraps
from flask import Flask, g, session as ws_session, request as flask_request
from flask_cors import CORS
from flask_jwt_extended import JWTManager, decode_token
from flask_socketio import SocketIO, join_room, disconnect
from werkzeug.middleware.proxy_fix import ProxyFix


# ---------------------------------------------------------------------------
# Auth Helpers (SocketIO specific)
# ---------------------------------------------------------------------------

def ws_authenticated(f):
    """Decorator to check token blocklist and API key validity on every event."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        # 1. Check JWT JTI against blocklist
        jti = ws_session.get("jti")
        if jti:
            conn = _get_conn()
            row = conn.execute("SELECT jti FROM token_blocklist WHERE jti=?", (jti,)).fetchone()
            conn.close()
            if row:
                log.warning("WebSocket event rejected: token has been revoked")
                disconnect()
                return
        
        # 2. Check API key validity
        api_key_id = ws_session.get("api_key_id")
        if api_key_id:
            conn = _get_conn()
            row = conn.execute(
                "SELECT id FROM api_keys WHERE id=? AND revoked_at IS NULL AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)",
                (api_key_id,)
            ).fetchone()
            conn.close()
            if not row:
                log.warning("WebSocket event rejected: API key has been revoked or expired")
                disconnect()
                return
                
        return f(*args, **kwargs)
    return wrapped
from models.database import get_connection as _get_conn
from models.database import init_db
from routes.ai import ai_bp
from routes.analytics import analytics_bp
from routes.audit import audit_bp
from routes.auth import auth_bp
from routes.backup import backup_bp
from routes.executions import executions_bp
from routes.jobs import jobs_bp
from routes.pipelines import pipelines_bp
from routes.status import status_bp
from routes.webhooks import webhooks_bp
from routes.nodes import nodes_bp
from routes.ssh_credentials import ssh_credentials_bp
from services.executor import ensure_docker_sandbox_ready, normalize_legacy_env_vars, set_socketio
from services.auth_helpers import (
    auth_required,
    get_request_user,
    get_user_by_username,
    request_has_permission,
)
from services.auth_tokens import prune_blocklisted_tokens, prune_refresh_tokens
from services.execution_runtime import _socket_rooms_for_user
from services.process_monitor import start_process_heartbeat
from services.security import verify_api_key
from services.scheduler import is_scheduler_running, start_scheduler

app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = Config.JWT_SECRET_KEY
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = Config.JWT_ACCESS_TOKEN_EXPIRES

# Fix X-Forwarded-For handling: trust the last proxy hop only.
# This ensures request.remote_addr returns the real client IP from X-Real-IP
# or the rightmost entry in X-Forwarded-For, preventing spoofing by attackers
# who set X-Forwarded-For: fake-ip in their request headers.
# Adjust x_for/x_proto if you have multiple reverse proxies chained.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=0)

CORS(app, origins=[Config.FRONTEND_URL], supports_credentials=True)

jwt = JWTManager(app)
socketio = SocketIO(
    app,
    cors_allowed_origins=Config.FRONTEND_URL,
    logger=False,
    engineio_logger=False,
)
set_socketio(socketio)

app.register_blueprint(auth_bp, url_prefix="/api/auth")
app.register_blueprint(audit_bp, url_prefix="/api/audit")
app.register_blueprint(jobs_bp, url_prefix="/api/jobs")
app.register_blueprint(executions_bp, url_prefix="/api/executions")
app.register_blueprint(ai_bp, url_prefix="/api/ai")
app.register_blueprint(status_bp, url_prefix="/api/status")
app.register_blueprint(backup_bp, url_prefix="/api/backup")
app.register_blueprint(webhooks_bp, url_prefix="/api/webhooks")
app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
app.register_blueprint(pipelines_bp, url_prefix="/api/pipelines")
app.register_blueprint(nodes_bp, url_prefix="/api/nodes")
app.register_blueprint(ssh_credentials_bp, url_prefix="/api/ssh-credentials")
_STARTED_AT = _time.time()


@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload["jti"]
    conn = _get_conn()
    row = conn.execute("SELECT jti FROM token_blocklist WHERE jti=?", (jti,)).fetchone()
    conn.close()
    return row is not None


@app.before_request
def _mark_request_start():
    g._request_started_at = _time.time()
    g.request_id = flask_request.headers.get("X-Request-Id") or uuid.uuid4().hex


@app.after_request
def _log_request(response):
    started_at = getattr(g, "_request_started_at", _time.time())
    duration_ms = round((_time.time() - started_at) * 1000, 2)
    actor = None
    try:
        actor = get_request_user()
    except Exception:
        actor = None
    request_id = getattr(g, "request_id", "-")
    response.headers["X-Request-Id"] = request_id
    log.info(
        'request_id=%s method=%s path="%s" status=%s duration_ms=%s remote="%s" user="%s"',
        request_id,
        flask_request.method,
        flask_request.path,
        response.status_code,
        duration_ms,
        flask_request.remote_addr or "-",
        actor["username"] if actor else "-",
    )
    return response


@app.route("/api/health")
def health():
    db_ok = True
    pending_queue = 0
    running_queue = 0
    runner_pending = 0
    runner_running = 0
    oldest_pending_queue_seconds = 0
    oldest_runner_pending_seconds = 0
    heartbeats = {}
    expected_services = ["scheduler"] if Config.RUN_SCHEDULER else []
    if Config.WORKER_MODE == "external":
        expected_services.extend(["worker", "runner"])
    conn = None
    try:
        conn = _get_conn()
        pending_queue = conn.execute(
            "SELECT COUNT(*) FROM execution_queue WHERE status='pending'"
        ).fetchone()[0]
        running_queue = conn.execute(
            "SELECT COUNT(*) FROM execution_queue WHERE status='running'"
        ).fetchone()[0]
        runner_pending = conn.execute(
            "SELECT COUNT(*) FROM runner_tasks WHERE status='pending'"
        ).fetchone()[0]
        runner_running = conn.execute(
            "SELECT COUNT(*) FROM runner_tasks WHERE status='running'"
        ).fetchone()[0]
        oldest_pending_row = conn.execute(
            """
            SELECT EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MIN(created_at)))
            FROM execution_queue
            WHERE status='pending'
            """
        ).fetchone()
        oldest_runner_pending_row = conn.execute(
            """
            SELECT EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MIN(created_at)))
            FROM runner_tasks
            WHERE status='pending'
            """
        ).fetchone()
        oldest_pending_queue_seconds = int(oldest_pending_row[0] or 0)
        oldest_runner_pending_seconds = int(oldest_runner_pending_row[0] or 0)
        rows = conn.execute(
            """
            SELECT process_type, COUNT(*) AS active
            FROM process_heartbeats
            WHERE updated_at >= CURRENT_TIMESTAMP - (%s * INTERVAL '1 second')
            GROUP BY process_type
            """,
            (Config.PROCESS_STALE_SECONDS,),
        ).fetchall()
        heartbeats = {row["process_type"]: row["active"] for row in rows}
    except Exception:
        db_ok = False
    finally:
        if conn is not None:
            conn.close()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "error",
        "uptime_seconds": int(_time.time() - _STARTED_AT),
        "scheduler_enabled": Config.RUN_SCHEDULER,
        "scheduler_running": is_scheduler_running(),
        "queue": {
            "pending": pending_queue,
            "running": running_queue,
            "runner_pending": runner_pending,
            "runner_running": runner_running,
            "oldest_pending_seconds": oldest_pending_queue_seconds,
            "oldest_runner_pending_seconds": oldest_runner_pending_seconds,
        },
        "services": {
            "api": heartbeats.get("api", 0),
            "worker": heartbeats.get("worker", 0),
            "scheduler": heartbeats.get("scheduler", 0),
            "runner": heartbeats.get("runner", 0),
        },
        "stale_services": [
            service
            for service in expected_services
            if heartbeats.get(service, 0) == 0
        ],
    }, 200 if db_ok else 503


@app.route("/api/metrics")
@auth_required()
def metrics():
    user = get_request_user()
    if not user or not request_has_permission(user, "view_analytics"):
        return {"error": "Permission denied"}, 403

    conn = None
    try:
        conn = _get_conn()
        counts = {
            "jobs_total": conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],
            "executions_total": conn.execute("SELECT COUNT(*) FROM executions").fetchone()[0],
            "failed_last_24h": conn.execute(
                """
                SELECT COUNT(*) FROM executions
                WHERE exit_code != 0 AND started_at >= CURRENT_TIMESTAMP - INTERVAL '24 hours'
                """
            ).fetchone()[0],
            "queue_pending": conn.execute(
                "SELECT COUNT(*) FROM execution_queue WHERE status='pending'"
            ).fetchone()[0],
            "queue_running": conn.execute(
                "SELECT COUNT(*) FROM execution_queue WHERE status='running'"
            ).fetchone()[0],
            "queue_oldest_pending_seconds": int(
                conn.execute(
                    """
                    SELECT EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MIN(created_at)))
                    FROM execution_queue
                    WHERE status='pending'
                    """
                ).fetchone()[0]
                or 0
            ),
            "pipeline_runs_last_24h": conn.execute(
                """
                SELECT COUNT(*) FROM pipeline_runs
                WHERE started_at >= CURRENT_TIMESTAMP - INTERVAL '24 hours'
                """
            ).fetchone()[0],
            "runner_tasks_pending": conn.execute(
                "SELECT COUNT(*) FROM runner_tasks WHERE status='pending'"
            ).fetchone()[0],
            "runner_tasks_running": conn.execute(
                "SELECT COUNT(*) FROM runner_tasks WHERE status='running'"
            ).fetchone()[0],
            "runner_tasks_oldest_pending_seconds": int(
                conn.execute(
                    """
                    SELECT EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MIN(created_at)))
                    FROM runner_tasks
                    WHERE status='pending'
                    """
                ).fetchone()[0]
                or 0
            ),
            "worker_heartbeats": conn.execute(
                """
                SELECT COUNT(*) FROM process_heartbeats
                WHERE process_type='worker'
                  AND updated_at >= CURRENT_TIMESTAMP - (%s * INTERVAL '1 second')
                """,
                (Config.PROCESS_STALE_SECONDS,),
            ).fetchone()[0],
            "scheduler_heartbeats": conn.execute(
                """
                SELECT COUNT(*) FROM process_heartbeats
                WHERE process_type='scheduler'
                  AND updated_at >= CURRENT_TIMESTAMP - (%s * INTERVAL '1 second')
                """,
                (Config.PROCESS_STALE_SECONDS,),
            ).fetchone()[0],
            "runner_heartbeats": conn.execute(
                """
                SELECT COUNT(*) FROM process_heartbeats
                WHERE process_type='runner'
                  AND updated_at >= CURRENT_TIMESTAMP - (%s * INTERVAL '1 second')
                """,
                (Config.PROCESS_STALE_SECONDS,),
            ).fetchone()[0],
        }
    finally:
        if conn is not None:
            conn.close()
    return counts


@socketio.on("connect")
def on_connect():
    # Verify JWT on WebSocket connect — reject unauthenticated clients.
    # The client passes the token as a query param (?token=...) or via
    # the Authorization header.
    token = flask_request.args.get("token", "")
    if not token:
        auth = flask_request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if not token:
        token = flask_request.args.get("api_key", "")
    if not token:
        log.warning("WebSocket connection rejected: no token provided")
        return False  # reject connection
    if token.startswith("cmk_"):
        user, api_key = verify_api_key(token)
        if not user:
            log.warning("WebSocket connection rejected: invalid API key")
            return False
            
        # Store API key ID for subsequent event verification (SEC-005)
        ws_session["api_key_id"] = api_key["id"]
        ws_session["auth_type"] = "api_key"
        
        for room in _socket_rooms_for_user(user):
            join_room(room)
        log.debug("WebSocket client connected via API key %s", api_key["id"])
        return True
    try:
        payload = decode_token(token)
    except Exception:
        log.warning("WebSocket connection rejected: invalid token")
        return False  # reject connection

    # FIX: also check the blocklist — a logged-out token must not open a WS.
    # decode_token() only validates the signature; it does NOT consult the DB.
    jti = payload.get("jti")
    if jti:
        conn = _get_conn()
        row = conn.execute("SELECT jti FROM token_blocklist WHERE jti=?", (jti,)).fetchone()
        conn.close()
        if row:
            log.warning("WebSocket connection rejected: token has been revoked")
            return False  # reject revoked token
            
        # Store JTI for subsequent event verification (SEC-005)
        ws_session["jti"] = jti
        ws_session["auth_type"] = "jwt"

    user = get_user_by_username(payload.get("sub"))
    if not user:
        log.warning("WebSocket connection rejected: user not found")
        return False
    for room in _socket_rooms_for_user(user):
        join_room(room)
    log.debug("WebSocket client connected")


@socketio.on("disconnect")
def on_disconnect():
    log.debug("WebSocket client disconnected")


# ---------------------------------------------------------------------------
# Startup — always initialise the DB (idempotent: uses IF NOT EXISTS).
# The scheduler guard prevents the Werkzeug reloader from spawning two
# scheduler threads in debug mode: only the *child* process (the one that
# actually handles requests) has WERKZEUG_RUN_MAIN set to "true".
# In production (non-debug) the guard is always True, so the scheduler
# starts normally.
# ---------------------------------------------------------------------------
init_db()
start_process_heartbeat(
    "api",
    details_provider=lambda: {
        "port": Config.PORT,
        "scheduler_enabled": Config.RUN_SCHEDULER,
    },
)

_debug_mode = Config.DEBUG
_is_reloader_child = os.environ.get("WERKZEUG_RUN_MAIN") == "true"

if not _debug_mode or _is_reloader_child:
    try:
        if Config.NORMALIZE_LEGACY_SECRETS_ON_STARTUP:
            normalized = normalize_legacy_env_vars()
            if normalized:
                log.info("Normalized %s legacy plaintext env_vars rows", normalized)
        if Config.SKIP_SANDBOX_WARMUP:
            log.warning("Skipping Docker sandbox warmup because SKIP_SANDBOX_WARMUP=true")
        else:
            ensure_docker_sandbox_ready()
    except Exception as exc:
        if Config.DEBUG:
            log.warning("Docker sandbox warmup failed: %s", exc)
        else:
            log.exception("Docker sandbox warmup failed")
            raise
    if Config.RUN_SCHEDULER and Config.DEBUG:
        start_scheduler()

        # Schedule hourly pruning of expired JWT tokens from the blocklist.
        # Import here to avoid a circular-import at module level.
        from services.scheduler import scheduler as _sched  # noqa: E402

        _sched.add_job(
            prune_blocklisted_tokens,
            "interval",
            hours=1,
            id="prune_blocklist",
            replace_existing=True,
        )
        _sched.add_job(
            prune_refresh_tokens,
            "interval",
            hours=1,
            id="prune_refresh_tokens",
            replace_existing=True,
        )


if __name__ == "__main__":
    socketio.run(
        app,
        host="0.0.0.0",
        debug=_debug_mode,
        port=Config.PORT,
        allow_unsafe_werkzeug=True,
    )
