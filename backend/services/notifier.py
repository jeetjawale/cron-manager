import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import Config

def notify(message: str):
    """Send to all configured channels"""
    _telegram(message)
    _email(message)

def _telegram(message: str):
    token   = Config.TELEGRAM_BOT_TOKEN
    chat_id = Config.TELEGRAM_CHAT_ID
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={'chat_id': chat_id, 'text': message, 'parse_mode': 'Markdown'},
            timeout=10
        )
    except Exception as e:
        print(f"[Telegram] Error: {e}")

def _email(message: str):
    smtp_host = Config.SMTP_HOST
    smtp_port = Config.SMTP_PORT
    smtp_user = Config.SMTP_USER
    smtp_pass = Config.SMTP_PASS
    smtp_to   = Config.SMTP_TO

    if not all([smtp_host, smtp_user, smtp_pass, smtp_to]):
        return

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"CronManager Alert"
        msg['From']    = smtp_user
        msg['To']      = smtp_to

        # Plain text
        msg.attach(MIMEText(message, 'plain'))

        # HTML version
        html = f"""
        <div style="font-family:sans-serif;max-width:480px;margin:0 auto;padding:20px">
          <div style="background:#141418;border-radius:10px;padding:20px;border:1px solid #1e1e26">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:16px">
              <div style="background:#5b5fc7;width:28px;height:28px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:14px">⏱</div>
              <strong style="color:#f0f0f5;font-size:15px">cronmanager</strong>
            </div>
            <pre style="background:#0c0c10;padding:14px;border-radius:8px;color:#f0f0f5;font-size:13px;white-space:pre-wrap;word-break:break-all">{message}</pre>
            <p style="color:#4a4a5e;font-size:11px;margin-top:12px">
              View your jobs at <a href="http://localhost:5173" style="color:#5b5fc7">cronmanager</a>
            </p>
          </div>
        </div>
        """
        msg.attach(MIMEText(html, 'html'))

        with smtplib.SMTP(smtp_host, int(smtp_port)) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, smtp_to, msg.as_string())
            print(f"[Email] Sent to {smtp_to}")
    except Exception as e:
        print(f"[Email] Error: {e}")