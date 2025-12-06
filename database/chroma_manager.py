"""Управление ChromaDB для сотрудников, проектов и чатов"""
import sys
import os
from pathlib import Path
import chromadb
from chromadb.config import Settings
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from typing import List, Dict, Optional

# Отключаем телеметрию ChromaDB перед импортом
os.environ['ANONYMIZED_TELEMETRY'] = 'False'
os.environ['CHROMA_TELEMETRY_DISABLED'] = 'True'

# Добавляем корневую директорию в путь
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import config
from models.ollama_client import OllamaClient


class OllamaEmbeddingFunction(EmbeddingFunction):
    """Кастомная функция эмбеддинга для ChromaDB, использующая Ollama"""
    
    def __init__(self):
        """Инициализация функции эмбеддинга"""
        self.ollama_client = OllamaClient()
    
    def __call__(self, input: Documents) -> Embeddings:
        """
        Генерация эмбеддингов для списка документов
        
        Args:
            input: Список текстов для векторизации
        
        Returns:
            Список векторов эмбеддингов
        """
        embeddings = []
        for text in input:
            embedding = self.ollama_client.get_embedding(text)
            if embedding:
                embeddings.append(embedding)
            else:
                # Если эмбеддинг не получен, создаем нулевой вектор нужной размерности
                embeddings.append([0.0] * config.EMBEDDING_DIMENSION)
        return embeddings


class ChromaManager:
    """Менеджер для работы с ChromaDB"""
    
    def __init__(self):
        """Инициализация ChromaDB клиента и коллекций"""
        # Телеметрия отключена через переменные окружения выше
        self.client = chromadb.PersistentClient(
            path=config.CHROMA_DB_PATH,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Создаем кастомную функцию эмбеддинга с использованием Ollama
        # Это критично для правильной работы RAG - поиск и сохранение используют одну модель
        embedding_function = OllamaEmbeddingFunction()
        
        # Коллекции с кастомной функцией эмбеддинга
        self.employees_collection = self.client.get_or_create_collection(
            name="employees",
            embedding_function=embedding_function,
            metadata={"description": "Профили сотрудников для семантического поиска"}
        )
        
        self.projects_collection = self.client.get_or_create_collection(
            name="projects",
            embedding_function=embedding_function,
            metadata={"description": "Описания проектов для семантического поиска"}
        )
        
        self.positions_collection = self.client.get_or_create_collection(
            name="positions",
            embedding_function=embedding_function,
            metadata={"description": "Описания должностей/ролей для семантического поиска"}
        )
        
        self.chats_collection = self.client.get_or_create_collection(
            name="chats",
            embedding_function=embedding_function,
            metadata={"description": "Информация о Telegram чатах"}
        )
    
    def add_employee_profile(self,
                            first_name: str,
                            last_name: str,
                            position_name: str,
                            position_description: Optional[str] = None,
                            bmc_id: Optional[int] = None,
                            telegram_id: Optional[int] = None,
                            position_id: Optional[int] = None,
                            additional_info: Optional[str] = None) -> str:
        """
        Добавить профиль сотрудника в векторную БД для семантического поиска
        
        Согласно архитектуре: векторизуем комбинацию first_name, last_name, 
        position.name, position.description для поиска по смыслу.
        
        Args:
            first_name: Имя сотрудника
            last_name: Фамилия сотрудника
            position_name: Название должности
            position_description: Описание должности/обязанностей
            bmc_id: ID в корпоративной платформе (ключевое поле для интеграции)
            telegram_id: ID в Telegram (ключевое поле для связи с ботом)
            position_id: ID должности в реляционной БД
            additional_info: Дополнительная информация (навыки, проекты и т.д.)
        
        Returns:
            ID сотрудника в ChromaDB
        """
        # Формируем текст для векторизации согласно архитектуре
        # Комбинация: имя + фамилия + должность + описание должности
        text_parts = [
            f"Имя: {first_name} {last_name}",
            f"Должность: {position_name}"
        ]
        
        if position_description:
            text_parts.append(f"Описание: {position_description}")
        
        if additional_info:
            text_parts.append(additional_info)
        
        text_for_embedding = ". ".join(text_parts)
        
        # Метаданные для связи с реляционной БД
        meta = {
            "first_name": first_name,
            "last_name": last_name,
            "position_name": position_name,
            "position_id": str(position_id) if position_id else "",
            "bmc_id": str(bmc_id) if bmc_id else "",
            "telegram_id": str(telegram_id) if telegram_id else "",
        }
        
        # ID для вектора (используем bmc_id или telegram_id)
        if bmc_id:
            employee_id = f"employee_bmc_{bmc_id}"
        elif telegram_id:
            employee_id = f"employee_tg_{telegram_id}"
        else:
            employee_id = f"employee_{first_name}_{last_name}".replace(" ", "_")
        
        self.employees_collection.add(
            documents=[text_for_embedding],
            metadatas=[meta],
            ids=[employee_id]
        )
        
        return employee_id
    
    def add_employee(self, 
                     name: str,
                     telegram_id: int,
                     position: str,
                     skills: List[str],
                     projects: List[str],
                     metadata: Optional[Dict] = None) -> str:
        """
        Устаревший метод для обратной совместимости.
        Используйте add_employee_profile для новой архитектуры.
        """
        # Разделяем имя на first_name и last_name
        name_parts = name.split(" ", 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ""
        
        additional_info = f"Навыки: {', '.join(skills)}. Проекты: {', '.join(projects)}"
        
        return self.add_employee_profile(
            first_name=first_name,
            last_name=last_name,
            position_name=position,
            telegram_id=telegram_id,
            additional_info=additional_info,
            **{**(metadata or {})}
        )
    
    def add_project_description(self,
                               name: str,
                               description: str,
                               project_id: Optional[int] = None,
                               code: Optional[str] = None,
                               additional_info: Optional[str] = None) -> str:
        """
        Добавить описание проекта в векторную БД для семантического поиска
        
        Согласно архитектуре: векторизуем name + description для поиска по смыслу.
        
        Args:
            name: Название проекта
            description: Описание проекта
            project_id: ID проекта в реляционной БД
            code: Код проекта (например, TEST_PLAT)
            additional_info: Дополнительная информация (технологии и т.д.)
        
        Returns:
            ID проекта в ChromaDB
        """
        # Формируем текст для векторизации согласно архитектуре
        # Комбинация: название + описание
        text_parts = [
            f"Название: {name}",
            f"Описание: {description}"
        ]
        
        if additional_info:
            text_parts.append(additional_info)
        
        text_for_embedding = ". ".join(text_parts)
        
        # Метаданные для связи с реляционной БД
        meta = {
            "name": name,
            "description": description,
            "project_id": str(project_id) if project_id else "",
            "code": code or "",
        }
        
        # ID для вектора
        if project_id:
            vector_id = f"project_{project_id}"
        elif code:
            vector_id = f"project_code_{code}"
        else:
            vector_id = f"project_{name}".replace(" ", "_")
        
        self.projects_collection.add(
            documents=[text_for_embedding],
            metadatas=[meta],
            ids=[vector_id]
        )
        
        return vector_id
    
    def add_project(self,
                    name: str,
                    description: str,
                    telegram_chat_id: int,
                    technologies: List[str],
                    metadata: Optional[Dict] = None) -> str:
        """
        Устаревший метод для обратной совместимости.
        Используйте add_project_description для новой архитектуры.
        """
        additional_info = f"Технологии: {', '.join(technologies)}"
        
        return self.add_project_description(
            name=name,
            description=description,
            additional_info=additional_info,
            **{**(metadata or {})}
        )
    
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
    
    def add_position_description(self,
                                 name: str,
                                 description: Optional[str] = None,
                                 position_id: Optional[int] = None) -> str:
        """
        Добавить описание должности/роли в векторную БД для семантического поиска
        
        Согласно архитектуре: векторизуем name + description для поиска по смыслу.
        
        Args:
            name: Название должности
            description: Описание обязанностей
            position_id: ID должности в реляционной БД
        
        Returns:
            ID должности в ChromaDB
        """
        # Формируем текст для векторизации согласно архитектуре
        text_parts = [f"Название: {name}"]
        
        if description:
            text_parts.append(f"Описание: {description}")
        
        text_for_embedding = ". ".join(text_parts)
        
        # Метаданные для связи с реляционной БД
        meta = {
            "name": name,
            "description": description or "",
            "position_id": str(position_id) if position_id else "",
        }
        
        # ID для вектора
        if position_id:
            vector_id = f"position_{position_id}"
        else:
            vector_id = f"position_{name}".replace(" ", "_")
        
        self.positions_collection.add(
            documents=[text_for_embedding],
            metadatas=[meta],
            ids=[vector_id]
        )
        
        return vector_id
    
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
                # Формируем полное имя из first_name и last_name
                first_name = metadata.get("first_name", "")
                last_name = metadata.get("last_name", "")
                full_name = f"{first_name} {last_name}".strip() if (first_name or last_name) else None
                
                employees.append({
                    "name": full_name,
                    "first_name": first_name,
                    "last_name": last_name,
                    "telegram_id": int(metadata.get("telegram_id", 0)) if metadata.get("telegram_id") else None,
                    "bmc_id": int(metadata.get("bmc_id", 0)) if metadata.get("bmc_id") else None,
                    "position": metadata.get("position_name", ""),
                    "position_id": int(metadata.get("position_id", 0)) if metadata.get("position_id") else None
                })
        
        return employees
    
    def search_positions(self,
                        query: str,
                        n_results: int = 5) -> List[Dict]:
        """
        Поиск должностей по запросу (семантический поиск)
        
        Args:
            query: Текст запроса
            n_results: Количество результатов
        
        Returns:
            Список найденных должностей с метаданными
        """
        results = self.positions_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        positions = []
        if results['metadatas'] and results['metadatas'][0]:
            for metadata in results['metadatas'][0]:
                positions.append({
                    "name": metadata.get("name"),
                    "description": metadata.get("description"),
                    "position_id": int(metadata.get("position_id", 0)) if metadata.get("position_id") else None
                })
        
        return positions
    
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
                # Формируем полное имя из first_name и last_name
                first_name = metadata.get("first_name", "")
                last_name = metadata.get("last_name", "")
                full_name = f"{first_name} {last_name}".strip() if (first_name or last_name) else None
                
                return {
                    "name": full_name,
                    "first_name": first_name,
                    "last_name": last_name,
                    "telegram_id": int(metadata.get("telegram_id", 0)) if metadata.get("telegram_id") else None,
                    "bmc_id": int(metadata.get("bmc_id", 0)) if metadata.get("bmc_id") else None,
                    "position": metadata.get("position_name", ""),
                    "position_id": int(metadata.get("position_id", 0)) if metadata.get("position_id") else None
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
            
            try:
                self.client.delete_collection(name="positions")
                print("  ✅ Коллекция 'positions' удалена")
            except Exception as e:
                print(f"  ⚠️ Коллекция 'positions' не найдена или уже удалена: {e}")
            
            # Пересоздаем коллекции с кастомной функцией эмбеддинга
            embedding_function = OllamaEmbeddingFunction()
            
            self.employees_collection = self.client.get_or_create_collection(
                name="employees",
                embedding_function=embedding_function,
                metadata={"description": "Профили сотрудников для семантического поиска"}
            )
            
            self.projects_collection = self.client.get_or_create_collection(
                name="projects",
                embedding_function=embedding_function,
                metadata={"description": "Описания проектов для семантического поиска"}
            )
            
            self.positions_collection = self.client.get_or_create_collection(
                name="positions",
                embedding_function=embedding_function,
                metadata={"description": "Описания должностей/ролей для семантического поиска"}
            )
            
            self.chats_collection = self.client.get_or_create_collection(
                name="chats",
                embedding_function=embedding_function,
                metadata={"description": "Информация о Telegram чатах"}
            )
            
            print("  ✅ Коллекции пересозданы")
        except Exception as e:
            print(f"  ❌ Ошибка при очистке коллекций: {e}")
            raise

