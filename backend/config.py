import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    BASE_DIR            = os.path.dirname(os.path.abspath(__file__))
    DB_PATH             = os.path.join(BASE_DIR, "cron_manager.db")
    ANTHROPIC_API_KEY   = os.getenv("ANTHROPIC_API_KEY", "")
    TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "")
    DEBUG               = os.getenv("DEBUG", "true").lower() == "true"
    FRONTEND_URL        = os.getenv("FRONTEND_URL", "http://localhost:5173")
    JWT_SECRET_KEY      = os.getenv("JWT_SECRET_KEY", "change-this-super-secret-key-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = 86400  # 24 hours