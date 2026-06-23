import os
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

# Парсим ID администраторов
admin_ids_str = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = []
if admin_ids_str:
    try:
        ADMIN_IDS = [int(x.strip()) for x in admin_ids_str.split(",") if x.strip()]
    except ValueError:
        print("ERROR: Invalid ADMIN_IDS in .env, must be a list of integers separated by commas")

MASTER_SECRET_CODE = os.getenv("MASTER_SECRET_CODE", "barber2026")

# Настройки PostgreSQL
DATABASE_URL = os.getenv("DATABASE_URL")

# Режим запуска (polling или webhook)
RUN_MODE = os.getenv("RUN_MODE", "polling").lower()

# Настройки Webhook
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "")
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhook")

# Порт для вебхука (по умолчанию 8000)
try:
    PORT = int(os.getenv("PORT", "8000"))
except ValueError:
    PORT = 8000
