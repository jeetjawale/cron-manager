import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    BASE_DIR             = os.path.dirname(os.path.abspath(__file__))
    DB_PATH              = os.path.join(BASE_DIR, "cron_manager.db")
    ANTHROPIC_API_KEY    = os.getenv("ANTHROPIC_API_KEY", "")
    TELEGRAM_BOT_TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID     = os.getenv("TELEGRAM_CHAT_ID", "")
    DEBUG                = os.getenv("DEBUG", "true").lower() == "true"
    FRONTEND_URL         = os.getenv("FRONTEND_URL", "http://localhost:5173")
    JWT_SECRET_KEY       = os.getenv("JWT_SECRET_KEY", "change-this-in-production-32chars!!")
    JWT_ACCESS_TOKEN_EXPIRES = 86400
    ADMIN_CODE           = os.getenv("ADMIN_CODE", "")
    SMTP_HOST            = os.getenv("SMTP_HOST", "")
    SMTP_PORT            = os.getenv("SMTP_PORT", "587")
    SMTP_USER            = os.getenv("SMTP_USER", "")
    SMTP_PASS            = os.getenv("SMTP_PASS", "")
    SMTP_TO              = os.getenv("SMTP_TO", "")
    FIELD_ENCRYPT_KEY = os.getenv("FIELD_ENCRYPT_KEY", "")