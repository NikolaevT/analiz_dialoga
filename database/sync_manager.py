"""Менеджер синхронизации между реляционной и векторной БД"""
import sys
import logging
from pathlib import Path
from typing import List, Optional

# Добавляем корневую директорию в путь
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from database.relational_db import RelationalDB
from database.chroma_manager import ChromaManager
from database.models import Employee, Position, Project

logger = logging.getLogger(__name__)


class SyncManager:
    """Менеджер для синхронизации данных между реляционной и векторной БД"""
    
    def __init__(self, relational_db: RelationalDB, chroma_manager: ChromaManager):
        """
        Инициализация менеджера синхронизации
        
        Args:
            relational_db: Экземпляр менеджера реляционной БД
            chroma_manager: Экземпляр менеджера векторной БД
        """
        self.relational_db = relational_db
        self.chroma_manager = chroma_manager
    
    def sync_all_positions(self):
        """Синхронизировать все должности из реляционной БД в векторную"""
        positions = self.relational_db.get_all_positions()
        logger.info(f"Синхронизация {len(positions)} должностей...")
        
        for position in positions:
            self.chroma_manager.add_position_description(
                name=position.name,
                description=position.description,
                position_id=position.id
            )
        
        logger.info(f"✅ Синхронизировано {len(positions)} должностей")
    
    def sync_all_projects(self):
        """Синхронизировать все проекты из реляционной БД в векторную"""
        projects = self.relational_db.get_all_projects()
        logger.info(f"Синхронизация {len(projects)} проектов...")
        
        for project in projects:
            self.chroma_manager.add_project_description(
                name=project.name,
                description=project.description,
                project_id=project.id,
                code=project.code
            )
        
        logger.info(f"✅ Синхронизировано {len(projects)} проектов")
    
    def sync_all_employees(self):
        """Синхронизировать всех сотрудников из реляционной БД в векторную"""
        employees = self.relational_db.get_all_employees()
        logger.info(f"Синхронизация {len(employees)} сотрудников...")
        
        synced_count = 0
        for employee in employees:
            # Получаем информацию о должности
            position_name = ""
            position_description = None
            position_id = None
            
            if employee.position:
                position_name = employee.position.name
                position_description = employee.position.description
                position_id = employee.position.id
            
            # Формируем дополнительную информацию (проекты)
            additional_info_parts = []
            if employee.projects:
                project_names = [p.name for p in employee.projects]
                additional_info_parts.append(f"Проекты: {', '.join(project_names)}")
            
            additional_info = ". ".join(additional_info_parts) if additional_info_parts else None
            
            # Добавляем профиль в векторную БД
            self.chroma_manager.add_employee_profile(
                first_name=employee.first_name,
                last_name=employee.last_name,
                position_name=position_name,
                position_description=position_description,
                bmc_id=employee.bmc_id,
                telegram_id=employee.telegram_id,
                position_id=position_id,
                additional_info=additional_info
            )
            synced_count += 1
        
        logger.info(f"✅ Синхронизировано {synced_count} сотрудников")
    
    def sync_employee(self, employee_id: int):
        """Синхронизировать одного сотрудника"""
        employee = self.relational_db.get_employee_by_id(employee_id)
        if not employee:
            logger.warning(f"Сотрудник с ID {employee_id} не найден")
            return
        
        # Получаем информацию о должности
        position_name = ""
        position_description = None
        position_id = None
        
        if employee.position:
            position_name = employee.position.name
            position_description = employee.position.description
            position_id = employee.position.id
        
        # Формируем дополнительную информацию
        additional_info_parts = []
        if employee.projects:
            project_names = [p.name for p in employee.projects]
            additional_info_parts.append(f"Проекты: {', '.join(project_names)}")
        
        additional_info = ". ".join(additional_info_parts) if additional_info_parts else None
        
        # Добавляем/обновляем профиль в векторной БД
        self.chroma_manager.add_employee_profile(
            first_name=employee.first_name,
            last_name=employee.last_name,
            position_name=position_name,
            position_description=position_description,
            bmc_id=employee.bmc_id,
            telegram_id=employee.telegram_id,
            position_id=position_id,
            additional_info=additional_info
        )
        
        logger.info(f"✅ Синхронизирован сотрудник: {employee.full_name}")
    
    def sync_project(self, project_id: int):
        """Синхронизировать один проект"""
        project = self.relational_db.get_project_by_id(project_id)
        if not project:
            logger.warning(f"Проект с ID {project_id} не найден")
            return
        
        self.chroma_manager.add_project_description(
            name=project.name,
            description=project.description,
            project_id=project.id,
            code=project.code
        )
        
        logger.info(f"✅ Синхронизирован проект: {project.name}")
    
    def sync_position(self, position_id: int):
        """Синхронизировать одну должность"""
        position = self.relational_db.get_position_by_id(position_id)
        if not position:
            logger.warning(f"Должность с ID {position_id} не найдена")
            return
        
        self.chroma_manager.add_position_description(
            name=position.name,
            description=position.description,
            position_id=position.id
        )
        
        logger.info(f"✅ Синхронизирована должность: {position.name}")
    
    def sync_all(self):
        """Синхронизировать все данные (должности, проекты, сотрудники)"""
        logger.info("🔄 Начало полной синхронизации...")
        
        self.sync_all_positions()
        self.sync_all_projects()
        self.sync_all_employees()
        
        logger.info("✅ Полная синхронизация завершена")
    
    def sync_on_employee_update(self, employee_id: int):
        """
        Синхронизировать сотрудника после обновления в реляционной БД
        
        Используйте этот метод после обновления данных сотрудника,
        чтобы векторная БД оставалась актуальной.
        """
        self.sync_employee(employee_id)
    
    def sync_on_project_update(self, project_id: int):
        """
        Синхронизировать проект после обновления в реляционной БД
        
        Используйте этот метод после обновления данных проекта,
        чтобы векторная БД оставалась актуальной.
        """
        self.sync_project(project_id)
    
    def sync_on_position_update(self, position_id: int):
        """
        Синхронизировать должность после обновления в реляционной БД
        
        Используйте этот метод после обновления данных должности,
        чтобы векторная БД оставалась актуальной.
        """
        self.sync_position(position_id)
        
        # Также нужно обновить всех сотрудников с этой должностью
        employees = self.relational_db.get_all_employees()
        for employee in employees:
            if employee.position_id == position_id:
                self.sync_employee(employee.id)

