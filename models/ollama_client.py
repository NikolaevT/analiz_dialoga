"""Клиент для работы с Ollama моделями"""
import sys
import logging
from pathlib import Path
import ollama
import json
from typing import List, Dict, Optional

# Добавляем корневую директорию в путь
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import config

logger = logging.getLogger(__name__)


class OllamaClient:
    """Клиент для работы с Ollama API"""
    
    def __init__(self):
        """Инициализация клиента Ollama"""
        self.base_url = config.OLLAMA_BASE_URL
        self.embedding_model = config.EMBEDDING_MODEL
        self.generation_model = config.GENERATION_MODEL
        
        # Настройка клиента (если нужен кастомный хост)
        # По умолчанию ollama использует localhost:11434
        if self.base_url != "http://localhost:11434":
            self.client = ollama.Client(host=self.base_url)
        else:
            self.client = ollama.Client()
    
    def get_embedding(self, text: str) -> List[float]:
        """
        Получить эмбеддинг для текста
        
        Args:
            text: Текст для векторизации
        
        Returns:
            Вектор эмбеддинга
        """
        try:
            logger.info(f"[EMBEDDING] Запрос эмбеддинга для текста ({len(text)} символов)")
            logger.debug(f"[EMBEDDING] Текст: {text[:200]}...")
            
            response = self.client.embeddings(
                model=self.embedding_model,
                prompt=text
            )
            
            embedding = response.get('embedding', [])
            logger.info(f"[EMBEDDING] Получен эмбеддинг размерности {len(embedding)}")
            return embedding
        except Exception as e:
            logger.error(f"[EMBEDDING] Ошибка при получении эмбеддинга: {e}")
            return []
    
    def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Получить эмбеддинги для списка текстов
        
        Args:
            texts: Список текстов для векторизации
        
        Returns:
            Список векторов эмбеддингов
        """
        embeddings = []
        for text in texts:
            embedding = self.get_embedding(text)
            if embedding:
                embeddings.append(embedding)
        return embeddings
    
    def generate_text(self, 
                     prompt: str,
                     system_prompt: Optional[str] = None,
                     temperature: float = 0.7) -> str:
        """
        Сгенерировать текст с помощью LLM
        
        Args:
            prompt: Пользовательский промпт
            system_prompt: Системный промпт (опционально)
            temperature: Температура генерации
        
        Returns:
            Сгенерированный текст
        """
        try:
            messages = []
            if system_prompt:
                messages.append({
                    'role': 'system',
                    'content': system_prompt
                })
                logger.info(f"[LLM] Системный промпт: {system_prompt[:100]}...")
            
            messages.append({
                'role': 'user',
                'content': prompt
            })
            
            logger.info(f"[LLM] Запрос к модели {self.generation_model} (temperature={temperature})")
            logger.info(f"[LLM] Промпт ({len(prompt)} символов): {prompt[:200]}...")
            
            response = self.client.chat(
                model=self.generation_model,
                messages=messages,
                options={
                    'temperature': temperature
                }
            )
            
            result = response.get('message', {}).get('content', '')
            logger.info(f"[LLM] Получен ответ ({len(result)} символов): {result[:200]}...")
            
            return result
        except Exception as e:
            logger.error(f"[LLM] Ошибка при генерации текста: {e}")
            return ""
    
    def analyze_dialogue(self, 
                        dialogue_text: str,
                        participants: List[str],
                        context: Dict) -> Dict:
        """
        Анализ диалога и генерация задачи
        
        Args:
            dialogue_text: Текст диалога
            participants: Список участников
            context: Контекст (проекты, сотрудники, технологии)
        
        Returns:
            Словарь с результатами анализа
        """
        logger.info(f"[ANALYZE] Начало анализа диалога")
        logger.info(f"[ANALYZE] Участники: {', '.join(participants)}")
        logger.info(f"[ANALYZE] Длина диалога: {len(dialogue_text)} символов")
        logger.info(f"[ANALYZE] Проекты: {[p.get('name', '') for p in context.get('projects', [])]}")
        logger.info(f"[ANALYZE] Исполнители: {[e.get('name', '') for e in context.get('employees', [])]}")
        logger.info(f"[ANALYZE] Технологии: {', '.join(context.get('technologies', []))}")
        
        system_prompt = """Ты - AI-ассистент для автоматизации управления проектами в IT компании.
Твоя задача - анализировать диалоги из Telegram и создавать структурированные задачи.
Отвечай только в формате JSON без дополнительных комментариев."""
        
        prompt = f"""
Проанализируй следующий диалог из Telegram и создай задачу.

ДИАЛОГ:
{dialogue_text}

УЧАСТНИКИ:
{', '.join(participants)}

КОНТЕКСТ:
- Возможные проекты: {[p.get('name', '') for p in context.get('projects', [])]}
- Потенциальные исполнители: {[e.get('name', '') for e in context.get('employees', [])]}
- Технологии: {', '.join(context.get('technologies', []))}

ИНСТРУКЦИИ:
1. Определи суть задачи из диалога
2. Выбери наиболее подходящий проект из списка или определи по контексту
3. Определи тип задачи: Bug, Story, Task, Epic
4. Определи приоритет: Highest, High, Medium, Low
5. Определи инициатора из участников диалога
6. Предложи исполнителя из списка потенциальных исполнителей, учитывая:
   - Для типа Bug: выбирай QA Engineer (тестировщика)
   - Для задач с Backend/C#: выбирай Разработчик Backend C#
   - Для задач с конфигурациями: выбирай Разработчик конфигураций
   - Для анализа и планирования: выбирай Аналитик
   - Для Epic и крупных задач: выбирай Аналитик или Руководителя отдела
   
ВАЖНО: Выбирай ТОЛЬКО из списка потенциальных исполнителей. Исполнитель должен соответствовать типу задачи.

ВЕРНИ ТОЛЬКО JSON БЕЗ MARKDOWN РАЗМЕТКИ:
{{
  "project": "Название проекта",
  "summary": "Краткий заголовок задачи",
  "description": "Подробное описание",
  "issue_type": "Bug",
  "priority": "High",
  "initiator": "Имя инициатора",
  "suggested_assignee": "Имя исполнителя",
  "tags": ["tag1", "tag2"]
}}
"""
        
        response_text = self.generate_text(prompt, system_prompt)
        
        # Попытка извлечь JSON из ответа
        try:
            # Удаляем markdown разметку если есть
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()
            
            result = json.loads(response_text)
            logger.info(f"[ANALYZE] Задача успешно сгенерирована: {result.get('summary', 'N/A')}")
            logger.debug(f"[ANALYZE] Полная задача: {json.dumps(result, ensure_ascii=False, indent=2)}")
            return result
        except json.JSONDecodeError as e:
            logger.error(f"[ANALYZE] Ошибка парсинга JSON: {e}")
            logger.error(f"[ANALYZE] Ответ модели: {response_text}")
            # Возвращаем базовую структуру
            fallback_result = {
                "project": context.get('projects', [{}])[0].get('name', 'Неизвестный проект') if context.get('projects') else "Неизвестный проект",
                "summary": "Задача из Telegram",
                "description": dialogue_text[:500],
                "issue_type": "Task",
                "priority": "Medium",
                "initiator": participants[0] if participants else "Неизвестно",
                "suggested_assignee": context.get('employees', [{}])[0].get('name', 'Не назначен') if context.get('employees') else "Не назначен",
                "tags": []
            }
            logger.warning(f"[ANALYZE] Используется fallback результат: {fallback_result}")
            return fallback_result
    
    def extract_technical_context(self, text: str) -> List[str]:
        """
        Извлечь технологический контекст из текста
        
        Args:
            text: Текст для анализа
        
        Returns:
            Список найденных технологий
        """
        logger.info(f"[TECH] Извлечение технологий из текста ({len(text)} символов)")
        prompt = f"""Извлеки из следующего текста упоминания технологий, фреймворков, инструментов разработки.
Верни только список через запятую, без объяснений.

Текст:
{text}

Технологии:"""
        
        response = self.generate_text(prompt, temperature=0.3)
        technologies = [tech.strip() for tech in response.split(",") if tech.strip()]
        logger.info(f"[TECH] Найдено технологий: {len(technologies)} - {', '.join(technologies)}")
        return technologies

