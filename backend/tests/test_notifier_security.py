import sys
from email import message_from_string
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def test_notify_user_can_disable_global_fallback(monkeypatch):
    import services.notifier as notifier

    calls = []
    monkeypatch.setattr(
        notifier, "_telegram", lambda message, chat_id: calls.append(("telegram", chat_id))
    )
    monkeypatch.setattr(
        notifier, "_email", lambda message, smtp_to: calls.append(("email", smtp_to))
    )

    delivered = notifier.notify_user(
        "reset-link",
        {"email": "", "telegram_chat_id": ""},
        allow_global_fallback=False,
    )

    assert delivered is False
    assert calls == []


def test_notify_user_returns_true_when_global_fallback_used(monkeypatch):
    import services.notifier as notifier

    calls = []
    monkeypatch.setattr(
        notifier, "_telegram", lambda message, chat_id: calls.append(("telegram", chat_id))
    )
    monkeypatch.setattr(
        notifier, "_email", lambda message, smtp_to: calls.append(("email", smtp_to))
    )
    monkeypatch.setattr(notifier.Config, "TELEGRAM_CHAT_ID", "admins")
    monkeypatch.setattr(notifier.Config, "SMTP_TO", "alerts@example.com")

    delivered = notifier.notify_user(
        "alert",
        {"email": "", "telegram_chat_id": ""},
        allow_global_fallback=True,
    )

    assert delivered is True
    assert calls == [("telegram", "admins"), ("email", "alerts@example.com")]


def test_email_html_escapes_message_content(monkeypatch):
    import services.notifier as notifier

    sent = {}

    class FakeSMTP:
        def __init__(self, host, port):
            sent["host"] = host
            sent["port"] = port

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def starttls(self):
            sent["starttls"] = True

        def login(self, user, password):
            sent["login"] = (user, password)

        def sendmail(self, from_addr, to_addr, raw_message):
            sent["from"] = from_addr
            sent["to"] = to_addr
            sent["message"] = raw_message

    monkeypatch.setattr(notifier, "smtplib", type("SMTPModule", (), {"SMTP": FakeSMTP}))
    monkeypatch.setattr(notifier.Config, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(notifier.Config, "SMTP_PORT", "587")
    monkeypatch.setattr(notifier.Config, "SMTP_USER", "cron@example.com")
    monkeypatch.setattr(notifier.Config, "SMTP_PASS", "secret")
    monkeypatch.setattr(notifier.Config, "FRONTEND_URL", "https://cron.example.com")

    notifier._email("<b>bad</b><script>alert(1)</script>", "user@example.com")

    parsed = message_from_string(sent["message"])
    html_body = next(
        part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
        for part in parsed.walk()
        if part.get_content_type() == "text/html"
    )

    assert "&lt;b&gt;bad&lt;/b&gt;" in html_body
    assert "<script>alert(1)</script>" not in html_body
