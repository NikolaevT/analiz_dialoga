"""Обработка диалогов из Telegram"""
import sys
import logging
from pathlib import Path
from typing import List, Dict, Optional

# Добавляем корневую директорию в путь
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.chroma_manager import ChromaManager
from database.relational_db import RelationalDB
from models.ollama_client import OllamaClient
import config

logger = logging.getLogger(__name__)


class DialogueProcessor:
    """Обработчик диалогов для анализа и создания задач"""
    
    def __init__(self):
        """Инициализация процессора"""
        self.chroma_manager = ChromaManager()
        self.ollama_client = OllamaClient()
        self.relational_db = RelationalDB()
    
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
        
        # Получаем проект по chat_id из реляционной БД
        logger.info(f"[ENTITIES] Поиск проекта по chat_id: {chat_id}")
        project = None
        project_db = None
        
        # Получаем проект напрямую через метод get_project_by_chat_id
        project_db = self.relational_db.get_project_by_chat_id(chat_id)
        if project_db:
            # Получаем информацию о проекте для ChromaDB
            project = {
                "name": project_db.name,
                "description": project_db.description or "",
                "project_id": project_db.id,
                "code": project_db.code or "",
                "telegram_chat_id": chat_id
            }
            logger.info(f"[ENTITIES] Найден проект из реляционной БД: {project.get('name', 'N/A')}")
            
            # Получаем список сотрудников проекта отдельным запросом
            project_employees = self.relational_db.get_project_employees(project_db.id)
            if project_employees:
                project['employees'] = project_employees
        
        # Если не найден в реляционной БД, пробуем ChromaDB
        if not project:
            project = self.chroma_manager.get_project_by_chat_id(chat_id)
            if project:
                logger.info(f"[ENTITIES] Найден проект из ChromaDB: {project.get('name', 'N/A')}")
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
                # Пытаемся получить полную информацию из реляционной БД
                project_db_temp = None
                if project.get('code'):
                    project_db_temp = self.relational_db.get_project_by_code(project.get('code'))
                elif project.get('project_id'):
                    project_db_temp = self.relational_db.get_project_by_id(project.get('project_id'))
                
                # Получаем список сотрудников проекта
                if project_db_temp:
                    project['project_id'] = project_db_temp.id
                    project['employees'] = self.relational_db.get_project_employees(project_db_temp.id)
            else:
                projects = []
                logger.warning(f"[ENTITIES] Проекты не найдены по контексту")
        else:
            projects = [project]
            # Список сотрудников уже сохранен в project['employees'] выше
        
        # Поиск потенциальных исполнителей
        # Получаем список сотрудников проекта из реляционной БД
        project_employees = []
        if project and project.get('employees'):
            # Используем список сотрудников из проекта
            project_employees = project.get('employees', [])
            logger.info(f"[ENTITIES] Найдено {len(project_employees)} сотрудников проекта из данных проекта")
        elif project and project.get('project_id'):
            # Если список сотрудников не получен, получаем отдельным запросом
            project_employees = self.relational_db.get_project_employees(project.get('project_id'))
            logger.info(f"[ENTITIES] Найдено {len(project_employees)} сотрудников проекта по project_id")
        
        # Поиск потенциальных исполнителей через семантический поиск
        logger.info(f"[ENTITIES] Поиск потенциальных исполнителей...")
        search_query = f"{dialogue_text} {tech_context}"
        employees = self.chroma_manager.search_employees(search_query, n_results=10)
        
        # Фильтруем только сотрудников проекта, если проект известен
        if project_employees:
            employees = [emp for emp in employees if emp.get('name') in project_employees]
            logger.info(f"[ENTITIES] Отфильтровано до {len(employees)} сотрудников проекта")
        
        employees = employees[:5]  # Ограничиваем до 5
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
        
        # После получения типа задачи, пересматриваем список исполнителей с учетом типа
        issue_type = initial_task.get('issue_type', 'Task')
        if issue_type:
            # Улучшаем поиск исполнителей с учетом типа задачи
            improved_employees = self.find_assignees_by_issue_type(
                issue_type,
                entity_context.get("potential_assignees", []),
                dialogue_text,
                entity_context.get("current_project")
            )
            if improved_employees:
                entity_context["potential_assignees"] = improved_employees
                logger.info(f"[VALIDATE] Пересмотр исполнителей для типа задачи '{issue_type}': {len(improved_employees)}")
        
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
            entity_context.get("potential_assignees", []),
            task.get("issue_type")
        )
        
        task["assignee"] = validated_assignee
        task["validation_metadata"] = {
            "auto_corrected": validated_assignee != suggested_assignee,
            "matched_projects": [p.get("name") for p in entity_context.get("suggested_projects", [])],
            "matched_employees": [e.get("name") for e in entity_context.get("potential_assignees", [])]
        }
        
        return task
    
    def find_assignees_by_issue_type(self,
                                    issue_type: str,
                                    current_employees: List[Dict],
                                    dialogue_text: str,
                                    project: Optional[Dict]) -> List[Dict]:
        """
        Поиск исполнителей с учетом типа задачи
        
        Args:
            issue_type: Тип задачи (Bug, Story, Task, Epic)
            current_employees: Текущий список потенциальных исполнителей
            dialogue_text: Текст диалога для контекста
            project: Информация о проекте
        
        Returns:
            Отсортированный список исполнителей
        """
        # Маппинг типа задачи на предпочтительные должности
        issue_type_to_positions = {
            "Bug": ["QA Engineer", "QA", "Тестировщик"],
            "Story": ["Разработчик конфигураций", "Разработчик Backend C#", "Аналитик"],
            "Task": ["Разработчик конфигураций", "Разработчик Backend C#"],
            "Epic": ["Аналитик", "Руководитель отдела разработки конфигураций"],
        }
        
        preferred_positions = issue_type_to_positions.get(issue_type, [])
        
        if not preferred_positions:
            return current_employees
        
        # Разделяем на приоритетные и остальные
        priority_employees = []
        other_employees = []
        
        for emp in current_employees:
            position = emp.get("position", "")
            if any(pref_pos.lower() in position.lower() for pref_pos in preferred_positions):
                priority_employees.append(emp)
            else:
                other_employees.append(emp)
        
        # Возвращаем приоритетные первыми
        return priority_employees + other_employees
    
    def validate_assignee(self,
                         suggested_assignee: str,
                         project: str,
                         potential_assignees: List[Dict],
                         issue_type: Optional[str] = None) -> Optional[str]:
        """
        Валидация назначения исполнителя
        
        Args:
            suggested_assignee: Предложенный исполнитель
            project: Проект
            potential_assignees: Потенциальные исполнители
            issue_type: Тип задачи (для валидации соответствия должности)
        
        Returns:
            Валидированный исполнитель или None
        """
        if not potential_assignees:
            return None
        
        # Если предложен исполнитель, проверяем его
        if suggested_assignee and suggested_assignee != "None":
            for employee in potential_assignees:
                if employee.get("name") == suggested_assignee:
                    # Дополнительная проверка по типу задачи
                    if issue_type and self.is_assignee_suitable(employee, issue_type):
                        return suggested_assignee
                    # Если не подходит по типу, но есть в списке - все равно возвращаем
                    return suggested_assignee
        
        # Возвращаем первого подходящего из списка
        for employee in potential_assignees:
            employee_name = employee.get("name")
            if employee_name:
                if not issue_type or self.is_assignee_suitable(employee, issue_type):
                    return employee_name
        
        # Если нет подходящего, возвращаем первого
        if potential_assignees:
            first_employee = potential_assignees[0]
            return first_employee.get("name")
        
        return None
    
    def is_assignee_suitable(self, employee: Dict, issue_type: str) -> bool:
        """
        Проверка, подходит ли исполнитель для типа задачи
        
        Args:
            employee: Информация о сотруднике
            issue_type: Тип задачи
        
        Returns:
            True если подходит, False иначе
        """
        position = employee.get("position", "").lower()
        
        issue_type_to_positions = {
            "Bug": ["qa engineer", "qa", "тестировщик"],
            "Story": ["разработчик", "аналитик"],
            "Task": ["разработчик"],
            "Epic": ["аналитик", "руководитель"],
        }
        
        preferred_positions = issue_type_to_positions.get(issue_type, [])
        
        if not preferred_positions:
            return True  # Если нет предпочтений, считаем подходящим
        
        return any(pref_pos.lower() in position for pref_pos in preferred_positions)

