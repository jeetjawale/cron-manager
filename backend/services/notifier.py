import requests
from config import Config

def notify(message: str):
    token   = Config.TELEGRAM_BOT_TOKEN
    chat_id = Config.TELEGRAM_CHAT_ID

    if not token or not chat_id:
        print(f"[Notifier] No Telegram config — skipped: {message[:60]}")
        return

    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                'chat_id':    chat_id,
                'text':       message,
                'parse_mode': 'Markdown'
            },
            timeout=10
        )
        if resp.status_code == 200:
            print(f"[Notifier] Sent: {message[:60]}")
        else:
            print(f"[Notifier] Failed {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[Notifier] Error: {e}")