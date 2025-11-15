"""Обработка диалогов из Telegram"""
import sys
import logging
from pathlib import Path
from typing import List, Dict, Optional

# Добавляем корневую директорию в путь
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.chroma_manager import ChromaManager
from models.ollama_client import OllamaClient
import config

logger = logging.getLogger(__name__)


class DialogueProcessor:
    """Обработчик диалогов для анализа и создания задач"""
    
    def __init__(self):
        """Инициализация процессора"""
        self.chroma_manager = ChromaManager()
        self.ollama_client = OllamaClient()
    
    def process_dialogue(self, raw_dialogue: List[Dict]) -> tuple[str, List[str]]:
        """
        Предобработка диалога
        
        Args:
            raw_dialogue: Сырой диалог из базы
        
        Returns:
            Текст диалога и список участников
        """
        dialogue_lines = []
        participants = set()
        
        for msg in raw_dialogue:
            user_name = msg.get("first_name") or msg.get("username") or f"user_{msg.get('user_id')}"
            text = msg.get("text", "")
            
            if text:
                dialogue_lines.append(f"{user_name}: {text}")
                participants.add(user_name)
        
        dialogue_text = "\n".join(dialogue_lines)
        participants_list = list(participants)
        
        return dialogue_text, participants_list
    
    def find_relevant_entities(self, 
                               dialogue_text: str,
                               participants: List[str],
                               chat_id: int) -> Dict:
        """
        Поиск релевантных сущностей через ChromaDB
        
        Args:
            dialogue_text: Текст диалога
            participants: Участники диалога
            chat_id: ID чата
        
        Returns:
            Словарь с найденными сущностями
        """
        logger.info(f"[ENTITIES] Поиск релевантных сущностей для чата {chat_id}")
        
        # Получаем проект по chat_id
        logger.info(f"[ENTITIES] Поиск проекта по chat_id: {chat_id}")
        project = self.chroma_manager.get_project_by_chat_id(chat_id)
        if project:
            logger.info(f"[ENTITIES] Найден проект: {project.get('name', 'N/A')}")
        else:
            logger.warning(f"[ENTITIES] Проект не найден по chat_id")
        
        # Извлекаем технологический контекст
        logger.info(f"[ENTITIES] Извлечение технологического контекста...")
        tech_context_list = self.ollama_client.extract_technical_context(dialogue_text)
        tech_context = " ".join(tech_context_list)
        
        # Поиск проектов по контексту (если не найден по chat_id)
        if not project:
            logger.info(f"[ENTITIES] Поиск проектов по контексту диалога...")
            projects = self.chroma_manager.search_projects(dialogue_text, n_results=2)
            if projects:
                project = projects[0]
                logger.info(f"[ENTITIES] Найден проект по контексту: {project.get('name', 'N/A')}")
            else:
                projects = []
                logger.warning(f"[ENTITIES] Проекты не найдены по контексту")
        else:
            projects = [project]
        
        # Поиск потенциальных исполнителей
        logger.info(f"[ENTITIES] Поиск потенциальных исполнителей...")
        search_query = f"{dialogue_text} {tech_context}"
        employees = self.chroma_manager.search_employees(search_query, n_results=5)
        logger.info(f"[ENTITIES] Найдено исполнителей: {len(employees)}")
        for emp in employees:
            logger.info(f"   - {emp.get('name', 'N/A')} ({emp.get('position', 'N/A')})")
        
        result = {
            "suggested_projects": projects,
            "potential_assignees": employees,
            "tech_context": tech_context_list,
            "participants": participants,
            "current_project": project
        }
        
        logger.info(f"[ENTITIES] Поиск завершен: проектов={len(projects)}, исполнителей={len(employees)}, технологий={len(tech_context_list)}")
        return result
    
    def generate_task(self, 
                     raw_dialogue: List[Dict],
                     chat_id: int) -> Dict:
        """
        Генерация задачи из диалога
        
        Args:
            raw_dialogue: Сырой диалог
            chat_id: ID чата
        
        Returns:
            Словарь с задачей
        """
        # Предобработка диалога
        dialogue_text, participants = self.process_dialogue(raw_dialogue)
        
        # Поиск релевантных сущностей
        entity_context = self.find_relevant_entities(dialogue_text, participants, chat_id)
        
        # Генерация задачи через LLM
        initial_task = self.ollama_client.analyze_dialogue(
            dialogue_text,
            participants,
            {
                "projects": entity_context["suggested_projects"],
                "employees": entity_context["potential_assignees"],
                "technologies": entity_context["tech_context"]
            }
        )
        
        # Валидация задачи
        validated_task = self.validate_task(initial_task, entity_context)
        
        return validated_task
    
    def validate_task(self, task: Dict, entity_context: Dict) -> Dict:
        """
        Валидация и коррекция задачи
        
        Args:
            task: Первоначальная задача
            entity_context: Контекст сущностей
        
        Returns:
            Валидированная задача
        """
        # Проверка проекта
        if not task.get("project") or task["project"] == "Неизвестный проект":
            if entity_context.get("current_project"):
                task["project"] = entity_context["current_project"]["name"]
            elif entity_context.get("suggested_projects"):
                task["project"] = entity_context["suggested_projects"][0]["name"]
        
        # Валидация исполнителя
        suggested_assignee = task.get("suggested_assignee", "")
        validated_assignee = self.validate_assignee(
            suggested_assignee,
            task.get("project", ""),
            entity_context.get("potential_assignees", [])
        )
        
        task["assignee"] = validated_assignee
        task["validation_metadata"] = {
            "auto_corrected": validated_assignee != suggested_assignee,
            "matched_projects": [p.get("name") for p in entity_context.get("suggested_projects", [])],
            "matched_employees": [e.get("name") for e in entity_context.get("potential_assignees", [])]
        }
        
        return task
    
    def validate_assignee(self,
                         suggested_assignee: str,
                         project: str,
                         potential_assignees: List[Dict]) -> str:
        """
        Валидация назначения исполнителя
        
        Args:
            suggested_assignee: Предложенный исполнитель
            project: Проект
            potential_assignees: Потенциальные исполнители
        
        Returns:
            Валидированный исполнитель
        """
        # Проверяем, есть ли предложенный исполнитель в списке потенциальных
        for employee in potential_assignees:
            if employee.get("name") == suggested_assignee:
                # Проверяем, работает ли он над проектом
                if project in employee.get("projects", []):
                    return suggested_assignee
        
        # Ищем исполнителя по проекту
        if project:
            for employee in potential_assignees:
                if project in employee.get("projects", []):
                    return employee.get("name")
        
        # Возвращаем первого из потенциальных
        if potential_assignees:
            return potential_assignees[0].get("name", "Не назначен")
        
        return suggested_assignee or "Не назначен"

