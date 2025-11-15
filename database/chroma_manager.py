"""Управление ChromaDB для сотрудников, проектов и чатов"""
import sys
import os
from pathlib import Path
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional

# Отключаем телеметрию ChromaDB перед импортом
os.environ['ANONYMIZED_TELEMETRY'] = 'False'
os.environ['CHROMA_TELEMETRY_DISABLED'] = 'True'

# Добавляем корневую директорию в путь
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import config


class ChromaManager:
    """Менеджер для работы с ChromaDB"""
    
    def __init__(self):
        """Инициализация ChromaDB клиента и коллекций"""
        # Телеметрия отключена через переменные окружения выше
        self.client = chromadb.PersistentClient(
            path=config.CHROMA_DB_PATH,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Коллекции
        self.employees_collection = self.client.get_or_create_collection(
            name="employees",
            metadata={"description": "Информация о сотрудниках"}
        )
        
        self.projects_collection = self.client.get_or_create_collection(
            name="projects",
            metadata={"description": "Информация о проектах"}
        )
        
        self.chats_collection = self.client.get_or_create_collection(
            name="chats",
            metadata={"description": "Информация о Telegram чатах"}
        )
    
    def add_employee(self, 
                     name: str,
                     telegram_id: int,
                     position: str,
                     skills: List[str],
                     projects: List[str],
                     metadata: Optional[Dict] = None) -> str:
        """
        Добавить сотрудника в базу
        
        Args:
            name: Имя сотрудника
            telegram_id: Telegram ID
            position: Должность
            skills: Список навыков
            projects: Список проектов
            metadata: Дополнительные метаданные
        
        Returns:
            ID сотрудника в ChromaDB
        """
        employee_id = f"employee_{telegram_id}"
        
        # Текст для эмбеддинга: имя + должность + навыки + проекты
        text_for_embedding = f"{name} {position} {' '.join(skills)} {' '.join(projects)}"
        
        meta = {
            "name": name,
            "telegram_id": str(telegram_id),
            "position": position,
            "skills": ",".join(skills),
            "projects": ",".join(projects),
            **(metadata or {})
        }
        
        self.employees_collection.add(
            documents=[text_for_embedding],
            metadatas=[meta],
            ids=[employee_id]
        )
        
        return employee_id
    
    def add_project(self,
                    name: str,
                    description: str,
                    telegram_chat_id: int,
                    technologies: List[str],
                    metadata: Optional[Dict] = None) -> str:
        """
        Добавить проект в базу
        
        Args:
            name: Название проекта
            description: Описание проекта
            telegram_chat_id: ID Telegram чата проекта
            technologies: Список технологий
            metadata: Дополнительные метаданные
        
        Returns:
            ID проекта в ChromaDB
        """
        project_id = f"project_{telegram_chat_id}"
        
        # Текст для эмбеддинга: название + описание + технологии
        text_for_embedding = f"{name} {description} {' '.join(technologies)}"
        
        meta = {
            "name": name,
            "description": description,
            "telegram_chat_id": str(telegram_chat_id),
            "technologies": ",".join(technologies),
            **(metadata or {})
        }
        
        self.projects_collection.add(
            documents=[text_for_embedding],
            metadatas=[meta],
            ids=[project_id]
        )
        
        return project_id
    
    def add_chat(self,
                 chat_id: int,
                 chat_title: str,
                 project_id: Optional[str] = None,
                 metadata: Optional[Dict] = None) -> str:
        """
        Добавить чат в базу
        
        Args:
            chat_id: ID Telegram чата
            chat_title: Название чата
            project_id: ID связанного проекта (опционально)
            metadata: Дополнительные метаданные
        
        Returns:
            ID чата в ChromaDB
        """
        chat_db_id = f"chat_{chat_id}"
        
        text_for_embedding = f"{chat_title} {project_id or ''}"
        
        meta = {
            "chat_id": str(chat_id),
            "chat_title": chat_title,
            "project_id": project_id or "",
            **(metadata or {})
        }
        
        self.chats_collection.add(
            documents=[text_for_embedding],
            metadatas=[meta],
            ids=[chat_db_id]
        )
        
        return chat_db_id
    
    def search_employees(self, 
                        query: str,
                        n_results: int = 5,
                        filters: Optional[Dict] = None) -> List[Dict]:
        """
        Поиск сотрудников по запросу
        
        Args:
            query: Текст запроса
            n_results: Количество результатов
            filters: Фильтры поиска
        
        Returns:
            Список найденных сотрудников с метаданными
        """
        results = self.employees_collection.query(
            query_texts=[query],
            n_results=n_results,
            where=filters
        )
        
        employees = []
        if results['metadatas'] and results['metadatas'][0]:
            for metadata in results['metadatas'][0]:
                employees.append({
                    "name": metadata.get("name"),
                    "telegram_id": int(metadata.get("telegram_id", 0)),
                    "position": metadata.get("position"),
                    "skills": metadata.get("skills", "").split(",") if metadata.get("skills") else [],
                    "projects": metadata.get("projects", "").split(",") if metadata.get("projects") else []
                })
        
        return employees
    
    def search_projects(self,
                       query: str,
                       n_results: int = 3) -> List[Dict]:
        """
        Поиск проектов по запросу
        
        Args:
            query: Текст запроса
            n_results: Количество результатов
        
        Returns:
            Список найденных проектов с метаданными
        """
        results = self.projects_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        projects = []
        if results['metadatas'] and results['metadatas'][0]:
            for metadata in results['metadatas'][0]:
                projects.append({
                    "name": metadata.get("name"),
                    "description": metadata.get("description"),
                    "telegram_chat_id": int(metadata.get("telegram_chat_id", 0)),
                    "technologies": metadata.get("technologies", "").split(",") if metadata.get("technologies") else []
                })
        
        return projects
    
    def get_project_by_chat_id(self, chat_id: int) -> Optional[Dict]:
        """
        Получить проект по ID Telegram чата
        
        Args:
            chat_id: ID Telegram чата
        
        Returns:
            Информация о проекте или None
        """
        try:
            # Используем query с фильтром
            results = self.projects_collection.get(
                where={"telegram_chat_id": str(chat_id)},
                limit=1
            )
            
            if results['metadatas'] and len(results['metadatas']) > 0:
                metadata = results['metadatas'][0]
                return {
                    "name": metadata.get("name"),
                    "description": metadata.get("description"),
                    "telegram_chat_id": int(metadata.get("telegram_chat_id", 0)),
                    "technologies": metadata.get("technologies", "").split(",") if metadata.get("technologies") else []
                }
        except Exception as e:
            print(f"Ошибка при поиске проекта по chat_id: {e}")
        
        return None
    
    def get_employee_by_telegram_id(self, telegram_id: int) -> Optional[Dict]:
        """
        Получить сотрудника по Telegram ID
        
        Args:
            telegram_id: Telegram ID сотрудника
        
        Returns:
            Информация о сотруднике или None
        """
        try:
            results = self.employees_collection.get(
                where={"telegram_id": str(telegram_id)},
                limit=1
            )
            
            if results['metadatas'] and len(results['metadatas']) > 0:
                metadata = results['metadatas'][0]
                return {
                    "name": metadata.get("name"),
                    "telegram_id": int(metadata.get("telegram_id", 0)),
                    "position": metadata.get("position"),
                    "skills": metadata.get("skills", "").split(",") if metadata.get("skills") else [],
                    "projects": metadata.get("projects", "").split(",") if metadata.get("projects") else []
                }
        except Exception as e:
            print(f"Ошибка при поиске сотрудника по telegram_id: {e}")
        
        return None
    
    def clear_all_collections(self):
        """
        Очистить все коллекции (удалить все данные)
        """
        try:
            # Удаляем коллекции
            try:
                self.client.delete_collection(name="employees")
                print("  ✅ Коллекция 'employees' удалена")
            except Exception as e:
                print(f"  ⚠️ Коллекция 'employees' не найдена или уже удалена: {e}")
            
            try:
                self.client.delete_collection(name="projects")
                print("  ✅ Коллекция 'projects' удалена")
            except Exception as e:
                print(f"  ⚠️ Коллекция 'projects' не найдена или уже удалена: {e}")
            
            try:
                self.client.delete_collection(name="chats")
                print("  ✅ Коллекция 'chats' удалена")
            except Exception as e:
                print(f"  ⚠️ Коллекция 'chats' не найдена или уже удалена: {e}")
            
            # Пересоздаем коллекции
            self.employees_collection = self.client.get_or_create_collection(
                name="employees",
                metadata={"description": "Информация о сотрудниках"}
            )
            
            self.projects_collection = self.client.get_or_create_collection(
                name="projects",
                metadata={"description": "Информация о проектах"}
            )
            
            self.chats_collection = self.client.get_or_create_collection(
                name="chats",
                metadata={"description": "Информация о Telegram чатах"}
            )
            
            print("  ✅ Коллекции пересозданы")
        except Exception as e:
            print(f"  ❌ Ошибка при очистке коллекций: {e}")
            raise

