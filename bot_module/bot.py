"""Основной Telegram бот"""
import asyncio
import logging
import sys
import json
import signal
from pathlib import Path
from typing import Optional, Dict

# Импорты python-telegram-bot (должны быть первыми)
from telegram import Update, Message, Chat, User  # noqa: E402
from telegram.ext import (  # noqa: E402
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)
from telegram.constants import ParseMode  # noqa: E402
from telegram.error import Conflict  # noqa: E402

# Добавляем корневую директорию в путь для наших модулей
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import config  # noqa: E402
from database.dialogs_storage import DialogsStorage  # noqa: E402
from database.chroma_manager import ChromaManager  # noqa: E402
from bot_module.dialogue_processor import DialogueProcessor  # noqa: E402

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class ProjectManagementBot:
    """Бот для управления проектами через Telegram"""
    
    def __init__(self):
        """Инициализация бота"""
        self.dialogs_storage = DialogsStorage()
        self.chroma_manager = ChromaManager()
        self.dialogue_processor = DialogueProcessor()
        self.bot_username: Optional[str] = None
        self.bot_id: Optional[int] = None
    
    async def init(self):
        """Инициализация бота и базы данных"""
        await self.dialogs_storage.init_db()
        logger.info("База данных инициализирована")
    
    def init_sync(self):
        """Синхронная инициализация базы данных"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        loop.run_until_complete(self.dialogs_storage.init_db())
        logger.info("База данных инициализирована")
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /start"""
        await update.message.reply_text(
            "Привет! Я бот для управления проектами.\n\n"
            "Я могу:\n"
            "- Анализировать диалоги в чатах проектов\n"
            "- Создавать задачи на основе обсуждений\n"
            "- Находить релевантных исполнителей\n\n"
            "Упомяни меня (@botname) в чате проекта, и я проанализирую последние сообщения!"
        )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /help"""
        help_text = """
📋 **Доступные команды:**

/start - Начать работу с ботом
/help - Показать эту справку
/analyze - Проанализировать последние сообщения в чате
/status - Показать статус бота

**Как использовать:**

1. Добавьте бота в чат проекта
2. Упомяните бота (@botname) в сообщении
3. Бот проанализирует контекст диалога и создаст задачу

**Настройка:**

Убедитесь, что в базе данных ChromaDB есть информация о:
- Проектах и их Telegram чатах
- Сотрудниках и их навыках
- Связях между проектами и сотрудниками
        """
        await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)
    
    async def analyze_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда для анализа диалога"""
        if not update.message or not update.message.chat:
            return
        
        chat = update.message.chat
        
        if chat.type == "private":
            await update.message.reply_text(
                "Эта команда работает только в групповых чатах проектов."
            )
            return
        
        await update.message.reply_text("Анализирую последние сообщения...")
        
        # Получаем диалог
        dialog = await self.dialogs_storage.get_chat_dialog(
            chat.id,
            limit=config.MAX_DIALOG_HISTORY
        )
        
        if not dialog:
            await update.message.reply_text("Не найдено сообщений для анализа.")
            return
        
        # Обрабатываем диалог
        try:
            task = self.dialogue_processor.generate_task(dialog, chat.id)
            await self.send_task_result(update, task)
        except Exception as e:
            logger.error(f"Ошибка при анализе диалога: {e}")
            await update.message.reply_text(f"Ошибка при анализе: {str(e)}")
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда для проверки статуса"""
        status_text = f"""
✅ **Статус бота:**

📊 База данных: Работает
🤖 Модели Ollama: {config.OLLAMA_BASE_URL}
📝 Модель эмбеддингов: {config.EMBEDDING_MODEL}
💬 Модель генерации: {config.GENERATION_MODEL}
        """
        await update.message.reply_text(status_text, parse_mode=ParseMode.MARKDOWN)
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка всех сообщений"""
        if not update.message:
            return
        
        message: Message = update.message
        chat: Chat = message.chat
        user: User = message.from_user
        
        if not user:
            return
        
        # Получаем информацию о боте из context
        if not self.bot_id:
            self.bot_id = context.bot.id
            try:
                bot_info = await context.bot.get_me()
                self.bot_username = bot_info.username
                logger.info(f"Информация о боте получена: @{self.bot_username} (ID: {self.bot_id})")
            except Exception as e:
                logger.warning(f"Не удалось получить информацию о боте: {e}")
        
        # Проверяем, упомянут ли бот
        is_bot_mentioned = False
        message_text = message.text or message.caption or ""
        
        # Логируем все сообщения для отладки
        logger.info(f"[MSG] Получено сообщение в чате {chat.id} (тип: {chat.type}) от {user.first_name or user.username or user.id}")
        
        # Проверяем через entities (самый надежный способ)
        logger.info(f"[CHECK] Проверка упоминаний: entities={len(message.entities) if message.entities else 0}, bot_id={self.bot_id}, bot_username=@{self.bot_username}")
        
        if message.entities:
            logger.info(f"[ENTITIES] Entities в сообщении: {[f'{e.type}({e.offset}-{e.length})' for e in message.entities]}")
            
            for entity in message.entities:
                if entity.type == "mention":
                    if message_text and entity.offset < len(message_text):
                        mentioned_text = message_text[entity.offset:entity.offset + entity.length].strip()
                        logger.info(f"[MENTION] Найдено упоминание в тексте: '{mentioned_text}'")
                        
                        # В групповых чатах проверяем упоминания
                        if chat.type in ("group", "supergroup"):
                            # Если username известен, проверяем точное совпадение
                            if self.bot_username:
                                expected_mention = f"@{self.bot_username.lower()}"
                                if mentioned_text.lower() == expected_mention:
                                    is_bot_mentioned = True
                                    logger.info(f"[OK] Бот упомянут по username: {mentioned_text} == @{self.bot_username}")
                                    break
                                else:
                                    logger.info(f"[SKIP] Упоминание не совпадает: '{mentioned_text.lower()}' != '{expected_mention}'")
                            else:
                                # Если username неизвестен, проверяем через ID бота в чате
                                logger.warning("[WARN] Username бота неизвестен, проверка упоминаний может быть неточной")
                                if mentioned_text.startswith("@"):
                                    # В групповых чатах любое упоминание может быть нашим ботом
                                    # Проверяем через участников чата
                                    try:
                                        chat_member = await context.bot.get_chat_member(chat.id, self.bot_id)
                                        if chat_member:
                                            is_bot_mentioned = True
                                            logger.info(f"[OK] Бот найден в чате, упоминание принято: {mentioned_text}")
                                            break
                                    except Exception as e:
                                        logger.warning(f"Не удалось проверить участника чата: {e}")
                                        
                elif entity.type == "text_mention":
                    if entity.user:
                        # Проверяем через ID пользователя (самый надежный способ)
                        logger.info(f"[TEXT_MENTION] Text mention: user_id={entity.user.id}, bot_id={self.bot_id}")
                        if entity.user.id == self.bot_id:
                            is_bot_mentioned = True
                            logger.info(f"[OK] Бот упомянут по ID: {entity.user.id}")
                            break
        
        # Также проверяем текст сообщения на наличие упоминания (fallback)
        if not is_bot_mentioned and message_text:
            if self.bot_username:
                bot_mention = f"@{self.bot_username}"
                if bot_mention.lower() in message_text.lower():
                    is_bot_mentioned = True
                    logger.info(f"[OK] Бот упомянут в тексте (fallback): @{self.bot_username}")
                    
        # Проверяем, есть ли reply на сообщение бота
        if not is_bot_mentioned and message.reply_to_message:
            if message.reply_to_message.from_user and message.reply_to_message.from_user.id == self.bot_id:
                is_bot_mentioned = True
                logger.info(f"[OK] Ответ на сообщение бота - считаем упоминанием")
        
        # Если бот упомянут в групповом чате, анализируем диалог
        # Важно: сначала сохраняем сообщение, затем обрабатываем упоминание
        if is_bot_mentioned and chat.type in ("group", "supergroup"):
            logger.info(f"[MENTIONED] БОТ УПОМЯНУТ в чате {chat.id} (тип: {chat.type}) пользователем {user.first_name or user.username or user.id}")
            logger.info(f"[TEXT] Текст сообщения: {message_text}")
            
            # Сохраняем сообщение с упоминанием СНАЧАЛА
            try:
                await self.dialogs_storage.save_message(
                    chat_id=chat.id,
                    message_id=message.message_id,
                    user_id=user.id,
                    username=user.username,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    text=message_text,
                    is_bot_mentioned=True
                )
                logger.info(f"[SAVE] Сообщение с упоминанием сохранено: message_id={message.message_id}")
            except Exception as e:
                logger.error(f"Ошибка при сохранении сообщения с упоминанием: {e}")
            
            # Затем обрабатываем упоминание
            await self.handle_bot_mention(update, context)
        elif chat.type in ("group", "supergroup"):
            # Сохраняем обычное сообщение (не упоминание)
            try:
                await self.dialogs_storage.save_message(
                    chat_id=chat.id,
                    message_id=message.message_id,
                    user_id=user.id,
                    username=user.username,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    text=message_text,
                    is_bot_mentioned=False
                )
            except Exception as e:
                logger.error(f"Ошибка при сохранении сообщения: {e}")
            
            # Логируем все сообщения в групповых чатах для отладки
            if message_text:
                logger.info(f"[MSG] Сообщение в чате {chat.id} от {user.first_name or user.username or user.id}: '{message_text[:100]}'")
                logger.info(f"[INFO] упоминание: {is_bot_mentioned} | bot_id: {self.bot_id} | bot_username: @{self.bot_username}")
                # Логируем entities для отладки
                if message.entities:
                    entities_info = []
                    for e in message.entities:
                        if e.offset < len(message_text):
                            entity_text = message_text[e.offset:e.offset+e.length]
                            entities_info.append(f"{e.type}:'{entity_text}'")
                        else:
                            entities_info.append(f"{e.type}:N/A")
                    logger.info(f"[ENTITIES] Entities: {entities_info}")
            else:
                logger.info(f"[MSG] Сообщение без текста в чате {chat.id} от {user.first_name or user.username or user.id}")
    
    async def handle_bot_mention(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка упоминания бота"""
        message: Message = update.message
        chat: Chat = message.chat
        
        # Отправляем сообщение о начале анализа
        status_msg = await message.reply_text("Анализирую диалог...")
        
        try:
            # Небольшая задержка, чтобы убедиться, что сообщение сохранено в БД
            import asyncio
            await asyncio.sleep(0.5)
            
            # Получаем диалог вокруг упоминания (только необработанные сообщения)
            logger.info(f"[DIALOG] Получение диалога для чата {chat.id}, message_id={message.message_id}")
            dialog = await self.dialogs_storage.get_dialog_around_mention(
                chat.id,
                message.message_id,
                context_messages=config.MAX_DIALOG_HISTORY // 2,
                only_unprocessed=True  # Получаем только необработанные сообщения
            )
            
            logger.info(f"[COUNT] Найдено необработанных сообщений в диалоге: {len(dialog)}")
            
            if not dialog:
                # Если необработанных сообщений нет, проверяем, есть ли вообще сообщения
                logger.warning("[WARN] Необработанных сообщений не найдено, проверяем все сообщения")
                dialog_all = await self.dialogs_storage.get_chat_dialog(
                    chat.id,
                    limit=10,
                    only_unprocessed=False
                )
                
                if not dialog_all:
                    await status_msg.edit_text("Ошибка: Не найдено сообщений для анализа. Убедитесь, что в чате есть сообщения.")
                    logger.error(f"Не найдено сообщений в чате {chat.id}")
                    return
                else:
                    await status_msg.edit_text("Инфо: Все сообщения уже обработаны. Новых сообщений для анализа нет.")
                    logger.info(f"Все сообщения в чате {chat.id} уже обработаны")
                    return
            
            # Логируем первые несколько сообщений для отладки
            logger.info(f"[DIALOG] Первые 3 сообщения из диалога:")
            for i, msg in enumerate(dialog[:3]):
                logger.info(f"   {i+1}. [{msg.get('first_name', 'Unknown')}]: {msg.get('text', '')[:50]}")
            
            # Генерируем задачу
            logger.info(f"[TASK] Начало генерации задачи из {len(dialog)} сообщений")
            task = self.dialogue_processor.generate_task(dialog, chat.id)
            
            # Получаем список ID сообщений, которые были обработаны
            message_ids = [msg.get('message_id') for msg in dialog if msg.get('message_id')]
            
            # Помечаем сообщения как обработанные
            if message_ids:
                task_summary = task.get('summary', 'Задача')
                await self.dialogs_storage.mark_messages_as_processed(
                    chat.id,
                    message_ids,
                    task_summary
                )
                logger.info(f"[PROCESSED] Помечено {len(message_ids)} сообщений как обработанные")
            
            # Отправляем результат
            await status_msg.edit_text("Анализ завершен!")
            await self.send_task_result(update, task)
            
        except Exception as e:
            logger.error(f"Ошибка при обработке упоминания: {e}", exc_info=True)
            await status_msg.edit_text(f"Ошибка при анализе: {str(e)}")
    
    async def send_task_result(self, update: Update, task: Dict) -> None:
        """
        Отправка результата анализа задачи
        
        Args:
            update: Обновление Telegram
            task: Словарь с задачей
        """
        # Форматируем задачу для отправки
        task_text = f"""
📋 **Задача создана:**

**Проект:** {task.get('project', 'Не указан')}
**Тип:** {task.get('issue_type', 'Task')}
**Приоритет:** {task.get('priority', 'Medium')}

**Заголовок:**
{task.get('summary', 'Без заголовка')}

**Описание:**
{task.get('description', 'Без описания')}

**Инициатор:** {task.get('initiator', 'Неизвестно')}
**Исполнитель:** {task.get('assignee', 'Не назначен')}

**Теги:** {', '.join(task.get('tags', [])) if task.get('tags') else 'Нет'}
        """
        
        # Добавляем информацию о валидации
        if task.get('validation_metadata', {}).get('auto_corrected'):
            task_text += "\n\n⚠️ Исполнитель был автоматически скорректирован системой"
        
        await update.message.reply_text(task_text, parse_mode=ParseMode.MARKDOWN)
        
        # Также отправляем JSON для удобства (опционально)
        # Экранируем специальные символы для MarkdownV2
        task_json = json.dumps(task, ensure_ascii=False, indent=2)
        # Простое экранирование для MarkdownV2
        escaped_json = task_json.replace('_', '\\_').replace('*', '\\*').replace('[', '\\[').replace(']', '\\]')
        try:
            await update.message.reply_text(
                f"```json\n{escaped_json}\n```",
                parse_mode=ParseMode.MARKDOWN_V2
            )
        except Exception as e:
            logger.warning(f"Не удалось отправить JSON в MarkdownV2: {e}")
            # Отправляем без форматирования
            await update.message.reply_text(f"<pre>{task_json}</pre>", parse_mode=ParseMode.HTML)
    
    async def post_init(self, application: Application):
        """Инициализация после запуска бота"""
        bot = application.bot
        bot_info = await bot.get_me()
        self.bot_username = bot_info.username
        self.bot_id = bot_info.id
        logger.info(f"Бот запущен: @{self.bot_username} (ID: {self.bot_id})")
    
    def run(self):
        """Запуск бота (синхронный метод)"""
        # Инициализируем БД синхронно перед запуском бота
        self.init_sync()
        
        async def post_init_callback(app: Application):
            """Callback для инициализации после запуска"""
            await self.post_init(app)
        
        async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
            """Обработчик ошибок"""
            error = context.error
            if isinstance(error, Conflict):
                logger.error("[CONFLICT] Конфликт: запущен другой экземпляр бота с тем же токеном!")
                logger.error("[CONFLICT] Остановите все другие экземпляры бота и перезапустите.")
                logger.error("[CONFLICT] Проверьте, что не запущено несколько процессов python main.py")
                # Не прерываем работу - бот попробует переподключиться
            elif isinstance(error, Exception):
                logger.error(f"Ошибка: {error}", exc_info=error)
        
        # Создаем приложение с post_init callback
        application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init_callback).build()
        
        # Регистрируем обработчик ошибок
        application.add_error_handler(error_handler)
        
        # Регистрируем обработчики
        application.add_handler(CommandHandler("start", self.start_command))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(CommandHandler("analyze", self.analyze_command))
        application.add_handler(CommandHandler("status", self.status_command))
        # Обрабатываем все текстовые сообщения (включая те, что содержат упоминания)
        # Используем фильтр, который обрабатывает текстовые сообщения и сообщения с медиа
        text_filter = (filters.TEXT | filters.CAPTION) & ~filters.COMMAND
        application.add_handler(MessageHandler(text_filter, self.handle_message))
        
        # Запускаем бота (синхронный метод)
        # run_polling создаст свой event loop
        logger.info("Запуск бота...")
        try:
            application.run_polling(
                allowed_updates=Update.ALL_TYPES,
                drop_pending_updates=True
            )
        except KeyboardInterrupt:
            logger.info("Бот остановлен пользователем")
        except Exception as e:
            logger.error(f"Критическая ошибка при запуске: {e}")
            raise
    
    async def run_async(self):
        """Запуск бота (асинхронный метод)"""
        async def post_init_callback(app: Application):
            """Callback для инициализации после запуска"""
            await self.post_init(app)
        
        # Создаем приложение с post_init callback
        application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init_callback).build()
        
        # Регистрируем обработчики
        application.add_handler(CommandHandler("start", self.start_command))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(CommandHandler("analyze", self.analyze_command))
        application.add_handler(CommandHandler("status", self.status_command))
        # Обрабатываем все текстовые сообщения (включая те, что содержат упоминания)
        # Используем фильтр, который обрабатывает текстовые сообщения и сообщения с медиа
        text_filter = (filters.TEXT | filters.CAPTION) & ~filters.COMMAND
        application.add_handler(MessageHandler(text_filter, self.handle_message))
        
        # Инициализируем и запускаем бота в async контексте
        logger.info("Запуск бота...")
        await application.initialize()
        await application.start()
        await application.updater.start_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)
        
        # Сохраняем ссылку на приложение для остановки
        self.application = application
        
        # Ожидаем бесконечно, пока не будет получен сигнал остановки
        stop_event = asyncio.Event()
        self.stop_event = stop_event
        
        # Обработчик сигнала остановки
        def signal_handler():
            logger.info("Получен сигнал остановки...")
            stop_event.set()
        
        # Устанавливаем обработчик сигнала (для Windows используется другой подход)
        if sys.platform != "win32":
            loop = asyncio.get_event_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(sig, signal_handler)
        
        try:
            # Ждем сигнала остановки
            await stop_event.wait()
        except KeyboardInterrupt:
            logger.info("Получен KeyboardInterrupt...")
            stop_event.set()
        except asyncio.CancelledError:
            logger.info("Получен сигнал отмены...")
        finally:
            # Останавливаем приложение
            logger.info("Остановка бота...")
            try:
                await application.updater.stop()
            except Exception as e:
                logger.warning(f"Ошибка при остановке updater: {e}")
            try:
                await application.stop()
            except Exception as e:
                logger.warning(f"Ошибка при остановке application: {e}")
            try:
                await application.shutdown()
            except Exception as e:
                logger.warning(f"Ошибка при shutdown: {e}")
    
    async def stop(self):
        """Остановка бота"""
        if hasattr(self, 'stop_event'):
            self.stop_event.set()



