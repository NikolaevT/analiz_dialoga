"""Хранение диалогов из Telegram чатов"""
import sys
import logging
from pathlib import Path
import aiosqlite
import json
from datetime import datetime
from typing import List, Dict, Optional

# Добавляем корневую директорию в путь
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import config

logger = logging.getLogger(__name__)


class DialogsStorage:
    """Хранилище диалогов в SQLite"""
    
    def __init__(self):
        """Инициализация хранилища"""
        self.db_path = config.DIALOGS_DB_PATH
    
    async def init_db(self):
        """Инициализация базы данных"""
        async with aiosqlite.connect(self.db_path) as db:
            # Создаем основную таблицу сообщений
            await db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    user_id INTEGER,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    text TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    is_bot_mentioned BOOLEAN DEFAULT 0,
                    is_processed BOOLEAN DEFAULT 0,
                    UNIQUE(chat_id, message_id)
                )
            """)
            
            # Миграция: добавляем поле is_processed, если его нет
            try:
                cursor = await db.execute("PRAGMA table_info(messages)")
                columns = await cursor.fetchall()
                column_names = [col[1] for col in columns]
                
                if 'is_processed' not in column_names:
                    logger.info("[MIGRATION] Добавление поля is_processed в таблицу messages...")
                    await db.execute("""
                        ALTER TABLE messages 
                        ADD COLUMN is_processed BOOLEAN DEFAULT 0
                    """)
                    logger.info("[OK] Поле is_processed добавлено")
            except Exception as e:
                logger.warning(f"Ошибка при проверке/добавлении поля is_processed: {e}")
            
            # Таблица для отслеживания обработанных задач
            await db.execute("""
                CREATE TABLE IF NOT EXISTS processed_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    mention_message_id INTEGER NOT NULL,
                    task_summary TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    message_ids TEXT,
                    UNIQUE(chat_id, mention_message_id)
                )
            """)
            
            # Создаем индексы
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_timestamp 
                ON messages(chat_id, timestamp)
            """)
            
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_mentioned 
                ON messages(chat_id, is_bot_mentioned, timestamp)
            """)
            
            # Создаем индекс для is_processed только если поле существует
            try:
                await db.execute("""
                    CREATE INDEX IF NOT EXISTS idx_chat_processed 
                    ON messages(chat_id, is_processed, timestamp)
                """)
            except Exception as e:
                logger.warning(f"Не удалось создать индекс idx_chat_processed: {e}")
            
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_processed_tasks_chat 
                ON processed_tasks(chat_id, created_at)
            """)
            
            await db.commit()
            logger.info("[INIT] База данных инициализирована")
    
    async def save_message(self,
                          chat_id: int,
                          message_id: int,
                          user_id: Optional[int],
                          username: Optional[str],
                          first_name: Optional[str],
                          last_name: Optional[str],
                          text: Optional[str],
                          is_bot_mentioned: bool = False):
        """
        Сохранить сообщение в базу
        
        Args:
            chat_id: ID чата
            message_id: ID сообщения
            user_id: ID пользователя
            username: Username пользователя
            first_name: Имя пользователя
            last_name: Фамилия пользователя
            text: Текст сообщения
            is_bot_mentioned: Упомянут ли бот
        """
        async with aiosqlite.connect(self.db_path) as db:
            try:
                # Проверяем, существует ли сообщение
                cursor = await db.execute("""
                    SELECT is_processed FROM messages 
                    WHERE chat_id = ? AND message_id = ?
                """, (chat_id, message_id))
                existing = await cursor.fetchone()
                
                # Если сообщение существует, сохраняем его is_processed
                # Если новое, используем значение по умолчанию (False)
                if existing:
                    # existing - это Row объект, используем обращение по имени колонки
                    try:
                        is_processed_value = bool(existing["is_processed"]) if existing["is_processed"] is not None else False
                    except (KeyError, IndexError):
                        is_processed_value = False
                else:
                    is_processed_value = False
                
                await db.execute("""
                    INSERT OR REPLACE INTO messages 
                    (chat_id, message_id, user_id, username, first_name, last_name, text, is_bot_mentioned, is_processed, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    chat_id, message_id, user_id, username, 
                    first_name, last_name, text, is_bot_mentioned, is_processed_value,
                    datetime.now().isoformat()
                ))
                await db.commit()
            except Exception as e:
                logger.error(f"Ошибка сохранения сообщения: {e}")
    
    async def get_chat_dialog(self,
                             chat_id: int,
                             limit: int = None,
                             since_message_id: Optional[int] = None,
                             only_unprocessed: bool = True) -> List[Dict]:
        """
        Получить диалог из чата
        
        Args:
            chat_id: ID чата
            limit: Ограничение количества сообщений
            since_message_id: Начать с определенного сообщения (для контекста)
            only_unprocessed: Получать только необработанные сообщения
        
        Returns:
            Список сообщений
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            
            if since_message_id:
                # Получаем сообщения после определенного сообщения
                if only_unprocessed:
                    query = """
                        SELECT * FROM messages 
                        WHERE chat_id = ? AND message_id >= ? AND (is_processed = 0 OR is_processed IS NULL)
                        ORDER BY timestamp ASC
                    """
                else:
                    query = """
                        SELECT * FROM messages 
                        WHERE chat_id = ? AND message_id >= ?
                        ORDER BY timestamp ASC
                    """
                params = (chat_id, since_message_id)
            else:
                # Получаем последние N сообщений
                if only_unprocessed:
                    query = """
                        SELECT * FROM messages 
                        WHERE chat_id = ? AND (is_processed = 0 OR is_processed IS NULL)
                        ORDER BY timestamp DESC
                    """
                else:
                    query = """
                        SELECT * FROM messages 
                        WHERE chat_id = ?
                        ORDER BY timestamp DESC
                    """
                params = (chat_id,)
            
            if limit:
                query += f" LIMIT {limit}"
            
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            
            messages = []
            for row in rows:
                # Проверяем наличие поля is_processed через keys()
                is_processed = bool(row["is_processed"]) if "is_processed" in row.keys() else False
                messages.append({
                    "message_id": row["message_id"],
                    "user_id": row["user_id"],
                    "username": row["username"],
                    "first_name": row["first_name"],
                    "last_name": row["last_name"],
                    "text": row["text"],
                    "timestamp": row["timestamp"],
                    "is_bot_mentioned": bool(row["is_bot_mentioned"]),
                    "is_processed": is_processed
                })
            
            # Если получали в обратном порядке, разворачиваем
            if not since_message_id:
                messages.reverse()
            
            return messages
    
    async def mark_messages_as_processed(self, chat_id: int, message_ids: List[int], task_summary: str = ""):
        """
        Пометить сообщения как обработанные
        
        Args:
            chat_id: ID чата
            message_ids: Список ID сообщений
            task_summary: Краткое описание задачи
        """
        if not message_ids:
            return
        
        async with aiosqlite.connect(self.db_path) as db:
            try:
                # Помечаем сообщения как обработанные
                placeholders = ",".join("?" * len(message_ids))
                await db.execute(f"""
                    UPDATE messages 
                    SET is_processed = 1 
                    WHERE chat_id = ? AND message_id IN ({placeholders})
                """, (chat_id, *message_ids))
                
                # Сохраняем информацию о задаче
                await db.execute("""
                    INSERT OR REPLACE INTO processed_tasks 
                    (chat_id, mention_message_id, task_summary, message_ids)
                    VALUES (?, ?, ?, ?)
                """, (chat_id, message_ids[0] if message_ids else None, task_summary, ",".join(map(str, message_ids))))
                
                await db.commit()
                logger.info(f"[PROCESSED] Помечено {len(message_ids)} сообщений как обработанные в чате {chat_id}")
            except Exception as e:
                logger.error(f"Ошибка при пометке сообщений как обработанных: {e}")
    
    async def get_last_processed_message_id(self, chat_id: int) -> Optional[int]:
        """
        Получить ID последнего обработанного сообщения в чате
        
        Args:
            chat_id: ID чата
        
        Returns:
            ID последнего обработанного сообщения или None
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT MAX(message_id) as max_id FROM messages 
                WHERE chat_id = ? AND is_processed = 1
            """, (chat_id,))
            row = await cursor.fetchone()
            return row["max_id"] if row and row["max_id"] else None
    
    async def get_dialog_around_mention(self,
                                       chat_id: int,
                                       mentioned_message_id: int,
                                       context_messages: int = 20,
                                       only_unprocessed: bool = True) -> List[Dict]:
        """
        Получить диалог вокруг упоминания бота
        
        Args:
            chat_id: ID чата
            mentioned_message_id: ID сообщения с упоминанием
            context_messages: Количество сообщений до и после упоминания
            only_unprocessed: Получать только необработанные сообщения
        
        Returns:
            Список сообщений контекста
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            
            # Сначала пытаемся найти сообщение с упоминанием
            cursor = await db.execute("""
                SELECT timestamp FROM messages 
                WHERE chat_id = ? AND message_id = ?
            """, (chat_id, mentioned_message_id))
            row = await cursor.fetchone()
            
            if not row:
                # Если сообщение не найдено (еще не сохранено или его нет),
                # получаем последние сообщения из чата как fallback
                logger.warning(f"Сообщение {mentioned_message_id} не найдено в БД, используем последние сообщения")
                return await self.get_chat_dialog(chat_id, limit=context_messages * 2, only_unprocessed=only_unprocessed)
            
            mention_timestamp = row["timestamp"]
            
            # Получаем все сообщения из чата, фильтруя обработанные если нужно
            if only_unprocessed:
                query = """
                    SELECT * FROM messages 
                    WHERE chat_id = ? AND (is_processed = 0 OR is_processed IS NULL)
                    ORDER BY timestamp DESC
                    LIMIT ?
                """
            else:
                query = """
                    SELECT * FROM messages 
                    WHERE chat_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                """
            
            cursor = await db.execute(query, (chat_id, context_messages * 2 + 10))
            all_rows = await cursor.fetchall()
            
            # Находим индекс сообщения с упоминанием
            mention_index = None
            for i, row in enumerate(all_rows):
                if row["message_id"] == mentioned_message_id:
                    mention_index = i
                    break
            
            if mention_index is None:
                # Если не нашли упоминание в последних сообщениях, возвращаем последние необработанные
                logger.warning(f"Упоминание {mentioned_message_id} не найдено в последних сообщениях")
                messages = []
                for row in all_rows[:context_messages * 2]:
                    # Проверяем наличие поля is_processed через keys()
                    is_processed = bool(row["is_processed"]) if "is_processed" in row.keys() else False
                    messages.append({
                        "message_id": row["message_id"],
                        "user_id": row["user_id"],
                        "username": row["username"],
                        "first_name": row["first_name"],
                        "last_name": row["last_name"],
                        "text": row["text"],
                        "timestamp": row["timestamp"],
                        "is_bot_mentioned": bool(row["is_bot_mentioned"]),
                        "is_processed": is_processed
                    })
                messages.reverse()  # Возвращаем в хронологическом порядке
                return messages
            
            # Берем сообщения вокруг упоминания
            start_index = max(0, mention_index - context_messages)
            end_index = min(len(all_rows), mention_index + context_messages + 1)
            
            selected_rows = all_rows[start_index:end_index]
            
            messages = []
            for row in selected_rows:
                # Проверяем наличие поля is_processed через keys()
                is_processed = bool(row["is_processed"]) if "is_processed" in row.keys() else False
                messages.append({
                    "message_id": row["message_id"],
                    "user_id": row["user_id"],
                    "username": row["username"],
                    "first_name": row["first_name"],
                    "last_name": row["last_name"],
                    "text": row["text"],
                    "timestamp": row["timestamp"],
                    "is_bot_mentioned": bool(row["is_bot_mentioned"]),
                    "is_processed": is_processed
                })
            
            messages.reverse()  # Возвращаем в хронологическом порядке
            return messages
    
    async def get_last_mentioned_dialog(self,
                                       chat_id: int,
                                       limit: int = 50) -> List[Dict]:
        """
        Получить последний диалог с упоминанием бота
        
        Args:
            chat_id: ID чата
            limit: Количество сообщений
        
        Returns:
            Список сообщений
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            
            # Находим последнее упоминание
            cursor = await db.execute("""
                SELECT message_id FROM messages 
                WHERE chat_id = ? AND is_bot_mentioned = 1
                ORDER BY timestamp DESC
                LIMIT 1
            """, (chat_id,))
            row = await cursor.fetchone()
            
            if not row:
                return await self.get_chat_dialog(chat_id, limit)
            
            mentioned_message_id = row["message_id"]
            return await self.get_dialog_around_mention(chat_id, mentioned_message_id, limit // 2)

