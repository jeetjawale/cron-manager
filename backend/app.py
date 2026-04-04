import logging
import os
import time as _time

from config import Config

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

from flask import Flask, request as flask_request
from flask_cors import CORS
from flask_jwt_extended import JWTManager, decode_token
from flask_socketio import SocketIO
from models.database import get_connection as _get_conn
from models.database import init_db
from routes.ai import ai_bp
from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.backup import backup_bp
from routes.executions import executions_bp
from routes.jobs import jobs_bp
from routes.pipelines import pipelines_bp
from routes.status import status_bp
from routes.webhooks import webhooks_bp
from routes.nodes import nodes_bp
from services.executor import set_socketio
from services.scheduler import start_scheduler

app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = Config.JWT_SECRET_KEY
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = Config.JWT_ACCESS_TOKEN_EXPIRES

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
app.register_blueprint(jobs_bp, url_prefix="/api/jobs")
app.register_blueprint(executions_bp, url_prefix="/api/executions")
app.register_blueprint(ai_bp, url_prefix="/api/ai")
app.register_blueprint(status_bp, url_prefix="/api/status")
app.register_blueprint(backup_bp, url_prefix="/api/backup")
app.register_blueprint(webhooks_bp, url_prefix="/api/webhooks")
app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
app.register_blueprint(pipelines_bp, url_prefix="/api/pipelines")
app.register_blueprint(nodes_bp, url_prefix="/api/nodes")


@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload["jti"]
    conn = _get_conn()
    row = conn.execute("SELECT jti FROM token_blocklist WHERE jti=?", (jti,)).fetchone()
    conn.close()
    return row is not None


def _prune_blocklist():
    """Delete expired entries from the JWT blocklist table."""
    conn = _get_conn()
    conn.execute(
        "DELETE FROM token_blocklist WHERE expires_at < ?", (int(_time.time()),)
    )
    conn.commit()
    conn.close()


@app.route("/api/health")
def health():
    return {"status": "ok"}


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
        log.warning("WebSocket connection rejected: no token provided")
        return False  # reject connection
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
        row = conn.execute(
            "SELECT jti FROM token_blocklist WHERE jti=?", (jti,)
        ).fetchone()
        conn.close()
        if row:
            log.warning("WebSocket connection rejected: token has been revoked")
            return False  # reject revoked token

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

_debug_mode = Config.DEBUG
_is_reloader_child = os.environ.get("WERKZEUG_RUN_MAIN") == "true"

if not _debug_mode or _is_reloader_child:
    start_scheduler()

    # Schedule hourly pruning of expired JWT tokens from the blocklist.
    # Import here to avoid a circular-import at module level.
    from services.scheduler import scheduler as _sched  # noqa: E402

    _sched.add_job(
        _prune_blocklist,
        "interval",
        hours=1,
        id="prune_blocklist",
        replace_existing=True,
    )


if __name__ == "__main__":
    socketio.run(app, debug=_debug_mode, port=5000, allow_unsafe_werkzeug=True)
