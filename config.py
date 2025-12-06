"""Конфигурация приложения"""
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Отключаем телеметрию ChromaDB перед загрузкой других модулей
os.environ['ANONYMIZED_TELEMETRY'] = 'False'
os.environ['CHROMA_TELEMETRY_DISABLED'] = 'True'

# Подавляем ошибки telemetry от ChromaDB
logging.getLogger('chromadb.telemetry.product.posthog').setLevel(logging.CRITICAL)

# Загрузка переменных окружения
load_dotenv()

# Telegram Bot
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не установлен в переменных окружения")

# Ollama
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "qwen3-embedding:8b")
GENERATION_MODEL = os.getenv("GENERATION_MODEL", "qwen3:8b-system_promt")

# Database
CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./chroma_db")
DIALOGS_DB_PATH = os.getenv("DIALOGS_DB_PATH", "./dialogs.db")
EMPLOYEES_DB_PATH = os.getenv("EMPLOYEES_DB_PATH", "./employees.db")

# Bot Settings
MAX_DIALOG_HISTORY = int(os.getenv("MAX_DIALOG_HISTORY", "50"))
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "1024"))

# Создание директорий если не существуют
Path(CHROMA_DB_PATH).mkdir(parents=True, exist_ok=True)
Path(os.path.dirname(DIALOGS_DB_PATH) if os.path.dirname(DIALOGS_DB_PATH) else ".").mkdir(parents=True, exist_ok=True)

