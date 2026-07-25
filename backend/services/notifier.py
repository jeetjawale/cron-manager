import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

import requests
from config import Config
from models.database import get_connection

log = logging.getLogger(__name__)

# Circuit breaker thresholds
FAILURE_THRESHOLD = 3
RECOVERY_TIMEOUT_SECONDS = 300  # 5 minutes


def _get_circuit_state(service_name):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM circuit_breakers WHERE service_name = ?", (service_name,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _update_circuit_success(service_name):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE circuit_breakers
            SET state = 'closed', failure_count = 0, last_success_at = CURRENT_TIMESTAMP
            WHERE service_name = ?
            """,
            (service_name,),
        )
        conn.commit()
    finally:
        conn.close()


def _update_circuit_failure(service_name):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT failure_count FROM circuit_breakers WHERE service_name = ?", (service_name,)
        ).fetchone()
        new_count = (row["failure_count"] or 0) + 1

        state = "closed"
        opened_at_sql = "NULL"
        if new_count >= FAILURE_THRESHOLD:
            state = "open"
            opened_at_sql = "CURRENT_TIMESTAMP"
            log.error("Circuit breaker OPENED for service: %s", service_name)

        conn.execute(
            f"""
            UPDATE circuit_breakers
            SET state = ?, failure_count = ?, last_failure_at = CURRENT_TIMESTAMP, opened_at = {opened_at_sql}
            WHERE service_name = ?
            """,
            (state, new_count, service_name),
        )
        conn.commit()
    finally:
        conn.close()


def _is_circuit_closed(service_name):
    state = _get_circuit_state(service_name)
    if not state:
        return True

    if state["state"] == "closed":
        return True

    if state["state"] == "open":
        # Check if we should try a half-open state
        from datetime import datetime, timezone
        opened_at = state["opened_at"]
        if not opened_at:
             return True
             
        if isinstance(opened_at, str):
            opened_at = datetime.fromisoformat(opened_at.replace("Z", "+00:00"))

        if (datetime.now(timezone.utc) - opened_at).total_seconds() > RECOVERY_TIMEOUT_SECONDS:
            log.info("Circuit breaker HALF-OPEN for service: %s (recovery attempt)", service_name)
            return True

    return False


def notify(message: str):
    """Send to all globally configured channels (admin fallback)."""
    _telegram(message, Config.TELEGRAM_CHAT_ID)
    _email(message, Config.SMTP_TO)


def notify_user(message: str, user: dict, *, allow_global_fallback: bool = True):
    """Send to a specific user's configured channels.
    Falls back to global config if the user has no contact details set.
    """
    sent = False

    user_email = (user or {}).get("email", "").strip()
    user_telegram = (user or {}).get("telegram_chat_id", "").strip()

    if user_telegram:
        _telegram(message, user_telegram)
        sent = True
    if user_email:
        _email(message, user_email)
        sent = True

    # No personal contact details — fall back to global config so alerts
    # don't silently disappear
    if not sent and allow_global_fallback:
        notify(message)
        return True
    return sent


def _telegram(message: str, chat_id: str):
    token = Config.TELEGRAM_BOT_TOKEN
    if not token or not chat_id:
        return

    if not _is_circuit_closed("telegram"):
        log.warning("[Telegram] Circuit is open, skipping notification")
        return

    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"},
            timeout=10,
        )
        resp.raise_for_status()
        _update_circuit_success("telegram")
    except Exception as e:
        log.error("[Telegram] Failed to send notification: %s", e)
        _update_circuit_failure("telegram")


def _email(message: str, smtp_to: str):
    smtp_host = Config.SMTP_HOST
    smtp_port = Config.SMTP_PORT
    smtp_user = Config.SMTP_USER
    smtp_pass = Config.SMTP_PASS

    if not all([smtp_host, smtp_user, smtp_pass, smtp_to]):
        return

    if not _is_circuit_closed("email"):
        log.warning("[Email] Circuit is open, skipping notification")
        return

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "CronManager Alert"
        msg["From"] = smtp_user
        msg["To"] = smtp_to

        # Plain text
        msg.attach(MIMEText(message, "plain"))

        # HTML version
        safe_message = escape(message)
        html = f"""
        <div style="font-family:sans-serif;max-width:480px;margin:0 auto;padding:20px">
          <div style="background:#141418;border-radius:10px;padding:20px;border:1px solid #1e1e26">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:16px">
              <div style="background:#5b5fc7;width:28px;height:28px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:14px">⏱</div>
              <strong style="color:#f0f0f5;font-size:15px">cronmanager</strong>
            </div>
            <pre style="background:#0c0c10;padding:14px;border-radius:8px;color:#f0f0f5;font-size:13px;white-space:pre-wrap;word-break:break-all">{safe_message}</pre>
            <p style="color:#4a4a5e;font-size:11px;margin-top:12px">
              View your jobs at <a href="{Config.FRONTEND_URL}" style="color:#5b5fc7">cronmanager</a>
            </p>
          </div>
        </div>
        """
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(smtp_host, int(smtp_port)) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, smtp_to, msg.as_string())
            log.info("[Email] Sent to %s", smtp_to)
            _update_circuit_success("email")
    except Exception as e:
        log.error("[Email] Failed to send notification: %s", e)
        _update_circuit_failure("email")
