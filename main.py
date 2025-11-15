"""Главный файл для запуска бота"""
import asyncio
import logging
import sys
from pathlib import Path

# Настройка event loop для Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Добавляем текущую директорию в путь
sys.path.insert(0, str(Path(__file__).parent))

from bot_module.bot import ProjectManagementBot

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


def main():
    """Главная функция запуска бота"""
    try:
        bot = ProjectManagementBot()
        logger.info("Инициализация бота...")
        
        # БД будет инициализирована внутри bot.run()
        # Запускаем бота (run_polling создаст свой event loop)
        bot.run()
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)


if __name__ == "__main__":
    main()

