"""Менеджер для работы с реляционной базой данных"""
import sys
import logging
from pathlib import Path
from typing import List, Dict, Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session, joinedload
from sqlalchemy.exc import IntegrityError
from datetime import datetime

# Добавляем корневую директорию в путь
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from database.models import (
    Base, Employee, Position, Project, Chat, ChatMessage,
    Candidate, GeneratedTask
)
import config

logger = logging.getLogger(__name__)


class RelationalDB:
    """Менеджер для работы с реляционной БД"""
    
    def __init__(self, db_path: Optional[str] = None):
        """
        Инициализация менеджера БД
        
        Args:
            db_path: Путь к файлу БД (по умолчанию из config)
        """
        self.db_path = db_path or getattr(config, 'EMPLOYEES_DB_PATH', './employees.db')
        
        # Создаем engine и sessionmaker
        self.engine = create_engine(
            f'sqlite:///{self.db_path}',
            echo=False,
            connect_args={'check_same_thread': False}  # Для SQLite
        )
        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
    
    def init_db(self):
        """Инициализация базы данных (создание таблиц)"""
        try:
            Base.metadata.create_all(self.engine)
            logger.info(f"[INIT] Реляционная БД инициализирована: {self.db_path}")
        except Exception as e:
            logger.error(f"Ошибка инициализации БД: {e}")
            raise
    
    def get_session(self) -> Session:
        """Получить сессию БД"""
        return self.SessionLocal()
    
    # ========== CRUD для Positions ==========
    
    def create_position(self, name: str, description: Optional[str] = None) -> Position:
        """Создать должность"""
        session = self.get_session()
        try:
            position = Position(name=name, description=description)
            session.add(position)
            session.commit()
            session.refresh(position)
            logger.info(f"Создана должность: {name}")
            return position
        except IntegrityError:
            session.rollback()
            logger.warning(f"Должность '{name}' уже существует")
            return session.query(Position).filter_by(name=name).first()
        finally:
            session.close()
    
    def get_position_by_id(self, position_id: int) -> Optional[Position]:
        """Получить должность по ID"""
        session = self.get_session()
        try:
            return session.query(Position).filter_by(id=position_id).first()
        finally:
            session.close()
    
    def get_position_by_name(self, name: str) -> Optional[Position]:
        """Получить должность по названию"""
        session = self.get_session()
        try:
            return session.query(Position).filter_by(name=name).first()
        finally:
            session.close()
    
    def get_all_positions(self) -> List[Position]:
        """Получить все должности"""
        session = self.get_session()
        try:
            positions = session.query(Position).all()
            session.expunge_all()
            return positions
        finally:
            session.close()
    
    # ========== CRUD для Projects ==========
    
    def create_project(self,
                      name: str,
                      code: Optional[str] = None,
                      description: Optional[str] = None,
                      manager_bmc_id: Optional[int] = None) -> Project:
        """Создать проект"""
        session = self.get_session()
        try:
            project = Project(
                name=name,
                code=code,
                description=description,
                manager_bmc_id=manager_bmc_id
            )
            session.add(project)
            session.commit()
            session.refresh(project)
            logger.info(f"Создан проект: {name}")
            return project
        except IntegrityError:
            session.rollback()
            logger.warning(f"Проект с кодом '{code}' уже существует")
            if code:
                return session.query(Project).filter_by(code=code).first()
            return session.query(Project).filter_by(name=name).first()
        finally:
            session.close()
    
    def get_project_by_id(self, project_id: int) -> Optional[Project]:
        """Получить проект по ID"""
        session = self.get_session()
        try:
            project = session.query(Project).filter_by(id=project_id).first()
            if project:
                session.expunge(project)
            return project
        finally:
            session.close()
    
    def get_project_by_code(self, code: str) -> Optional[Project]:
        """Получить проект по коду"""
        session = self.get_session()
        try:
            project = session.query(Project).filter_by(code=code).first()
            if project:
                session.expunge(project)
            return project
        finally:
            session.close()
    
    def get_all_projects(self) -> List[Project]:
        """Получить все проекты"""
        session = self.get_session()
        try:
            projects = session.query(Project).all()
            session.expunge_all()
            return projects
        finally:
            session.close()
    
    # ========== CRUD для Employees ==========
    
    def create_employee(self,
                       first_name: str,
                       last_name: str,
                       telegram_id: Optional[int] = None,
                       bmc_id: Optional[int] = None,
                       position_id: Optional[int] = None,
                       project_id: Optional[int] = None,
                       phone_number: Optional[str] = None,
                       birthday: Optional[datetime] = None) -> Employee:
        """Создать сотрудника"""
        session = self.get_session()
        try:
            employee = Employee(
                first_name=first_name,
                last_name=last_name,
                telegram_id=telegram_id,
                bmc_id=bmc_id,
                position_id=position_id,
                project_id=project_id,
                phone_number=phone_number,
                birthday=birthday
            )
            session.add(employee)
            session.commit()
            session.refresh(employee)
            logger.info(f"Создан сотрудник: {employee.full_name}")
            return employee
        except IntegrityError:
            session.rollback()
            logger.warning(f"Сотрудник с telegram_id={telegram_id} или bmc_id={bmc_id} уже существует")
            if telegram_id:
                return session.query(Employee).filter_by(telegram_id=telegram_id).first()
            if bmc_id:
                return session.query(Employee).filter_by(bmc_id=bmc_id).first()
            raise
        finally:
            session.close()
    
    def get_employee_by_id(self, employee_id: int) -> Optional[Employee]:
        """Получить сотрудника по ID с загруженными связями (position, projects)"""
        session = self.get_session()
        try:
            employee = session.query(Employee).options(
                joinedload(Employee.position),
                joinedload(Employee.projects)
            ).filter_by(id=employee_id).first()
            if employee:
                session.expunge_all()
            return employee
        finally:
            session.close()
    
    def get_employee_by_telegram_id(self, telegram_id: int) -> Optional[Employee]:
        """Получить сотрудника по Telegram ID"""
        session = self.get_session()
        try:
            return session.query(Employee).filter_by(telegram_id=telegram_id).first()
        finally:
            session.close()
    
    def get_employee_by_bmc_id(self, bmc_id: int) -> Optional[Employee]:
        """Получить сотрудника по BMC ID"""
        session = self.get_session()
        try:
            return session.query(Employee).filter_by(bmc_id=bmc_id).first()
        finally:
            session.close()
    
    def get_all_employees(self) -> List[Employee]:
        """Получить всех сотрудников с загруженными связями (position, projects)"""
        session = self.get_session()
        try:
            # Используем joinedload для eager loading связанных объектов
            employees = session.query(Employee).options(
                joinedload(Employee.position),
                joinedload(Employee.projects)
            ).all()
            # Отсоединяем объекты от сессии, но данные уже загружены
            session.expunge_all()
            return employees
        finally:
            session.close()
    
    def update_employee(self, employee_id: int, **kwargs) -> Optional[Employee]:
        """Обновить данные сотрудника"""
        session = self.get_session()
        try:
            employee = session.query(Employee).filter_by(id=employee_id).first()
            if not employee:
                return None
            
            for key, value in kwargs.items():
                if hasattr(employee, key):
                    setattr(employee, key, value)
            
            employee.updated_at = datetime.utcnow()
            session.commit()
            session.refresh(employee)
            return employee
        finally:
            session.close()
    
    def add_employee_to_project(self, employee_id: int, project_id: int):
        """Добавить сотрудника к проекту (многие-ко-многим)"""
        session = self.get_session()
        try:
            employee = session.query(Employee).filter_by(id=employee_id).first()
            project = session.query(Project).filter_by(id=project_id).first()
            
            if employee and project:
                if project not in employee.projects:
                    employee.projects.append(project)
                    session.commit()
                    logger.info(f"Сотрудник {employee.full_name} добавлен к проекту {project.name}")
        finally:
            session.close()
    
    # ========== CRUD для Chats ==========
    
    def create_chat(self,
                   chat_id: int,
                   project_id: Optional[int] = None,
                   name: Optional[str] = None) -> Chat:
        """Создать чат"""
        session = self.get_session()
        try:
            chat = Chat(chat_id=chat_id, project_id=project_id, name=name)
            session.add(chat)
            session.commit()
            session.refresh(chat)
            logger.info(f"Создан чат: {chat_id}")
            return chat
        except IntegrityError:
            session.rollback()
            logger.warning(f"Чат с ID {chat_id} уже существует")
            return session.query(Chat).filter_by(chat_id=chat_id).first()
        finally:
            session.close()
    
    def get_chat_by_id(self, chat_id: int) -> Optional[Chat]:
        """Получить чат по ID"""
        session = self.get_session()
        try:
            chat = session.query(Chat).filter_by(chat_id=chat_id).first()
            if chat:
                # Экспортируем объект из сессии
                session.expunge(chat)
            return chat
        finally:
            session.close()
    
    def get_project_by_chat_id(self, chat_id: int, include_employees: bool = False) -> Optional[Project]:
        """Получить проект по ID Telegram чата
        
        Args:
            chat_id: ID Telegram чата
            include_employees: Если True, загружает сотрудников проекта через eager loading
        
        Returns:
            Проект или None
        """
        session = self.get_session()
        try:
            from database.models import Chat, Employee
            from sqlalchemy.orm import joinedload
            chat = session.query(Chat).filter_by(chat_id=chat_id).first()
            if chat and chat.project_id:
                query = session.query(Project).filter_by(id=chat.project_id)
                if include_employees:
                    query = query.options(joinedload(Project.employees).joinedload(Employee.position))
                project = query.first()
                if project:
                    # Экспортируем проект и его сотрудников из сессии
                    if include_employees:
                        # Экспортируем сотрудников отдельно
                        employees_list = list(project.employees)
                        for emp in employees_list:
                            session.expunge(emp)
                            if emp.position:
                                session.expunge(emp.position)
                    session.expunge(project)
                return project
            return None
        finally:
            session.close()
    
    def get_project_employees(self, project_id: int) -> List[str]:
        """Получить список имен сотрудников проекта
        
        Args:
            project_id: ID проекта
        
        Returns:
            Список полных имен сотрудников
        """
        session = self.get_session()
        try:
            from database.models import Project, Employee
            from sqlalchemy.orm import joinedload
            project = session.query(Project).options(
                joinedload(Project.employees).joinedload(Employee.position)
            ).filter_by(id=project_id).first()
            if project:
                return [emp.full_name for emp in project.employees]
            return []
        finally:
            session.close()
    
    def get_chat_by_project_id(self, project_id: int) -> Optional[Chat]:
        """Получить чат по ID проекта"""
        session = self.get_session()
        try:
            return session.query(Chat).filter_by(project_id=project_id).first()
        finally:
            session.close()
    
    # ========== CRUD для ChatMessages ==========
    
    def create_chat_message(self,
                           message_id: int,
                           chat_id: int,
                           text: Optional[str] = None,
                           sender_telegram_id: Optional[int] = None,
                           timestamp: Optional[datetime] = None) -> ChatMessage:
        """Создать сообщение чата"""
        session = self.get_session()
        try:
            # Проверяем, существует ли чат
            chat = session.query(Chat).filter_by(chat_id=chat_id).first()
            if not chat:
                # Создаем чат, если его нет
                chat = self.create_chat(chat_id=chat_id)
                session = self.get_session()  # Новая сессия после создания чата
            
            message = ChatMessage(
                message_id=message_id,
                chat_id=chat.id,  # Используем внутренний ID чата
                text=text,
                sender_telegram_id=sender_telegram_id,
                timestamp=timestamp or datetime.utcnow()
            )
            session.add(message)
            session.commit()
            session.refresh(message)
            return message
        except IntegrityError:
            session.rollback()
            logger.warning(f"Сообщение {message_id} в чате {chat_id} уже существует")
            return session.query(ChatMessage).join(Chat).filter(
                Chat.chat_id == chat_id,
                ChatMessage.message_id == message_id
            ).first()
        finally:
            session.close()
    
    def get_chat_messages(self,
                         chat_id: int,
                         limit: Optional[int] = None,
                         only_unprocessed: bool = False) -> List[ChatMessage]:
        """Получить сообщения чата"""
        session = self.get_session()
        try:
            chat = session.query(Chat).filter_by(chat_id=chat_id).first()
            if not chat:
                return []
            
            query = session.query(ChatMessage).filter_by(chat_id=chat.id)
            
            if only_unprocessed:
                query = query.filter_by(processed=False)
            
            query = query.order_by(ChatMessage.timestamp.desc())
            
            if limit:
                query = query.limit(limit)
            
            return query.all()
        finally:
            session.close()
    
    def mark_messages_as_processed(self, message_ids: List[int], chat_id: int):
        """Пометить сообщения как обработанные"""
        session = self.get_session()
        try:
            chat = session.query(Chat).filter_by(chat_id=chat_id).first()
            if not chat:
                return
            
            session.query(ChatMessage).filter(
                ChatMessage.chat_id == chat.id,
                ChatMessage.message_id.in_(message_ids)
            ).update({'processed': True}, synchronize_session=False)
            
            session.commit()
            logger.info(f"Помечено {len(message_ids)} сообщений как обработанные")
        finally:
            session.close()
    
    # ========== CRUD для Candidates ==========
    
    def create_candidate(self,
                        name: str,
                        phone: Optional[str] = None,
                        desired_position: Optional[str] = None,
                        bmc_id: Optional[int] = None,
                        status: str = 'submitted') -> Candidate:
        """Создать кандидата"""
        session = self.get_session()
        try:
            candidate = Candidate(
                name=name,
                phone=phone,
                desired_position=desired_position,
                bmc_id=bmc_id,
                status=status
            )
            session.add(candidate)
            session.commit()
            session.refresh(candidate)
            logger.info(f"Создан кандидат: {name}")
            return candidate
        finally:
            session.close()
    
    # ========== CRUD для GeneratedTasks ==========
    
    def create_generated_task(self,
                             summary: str,
                             description: Optional[str] = None,
                             creator_bmc_id: Optional[int] = None,
                             executor_bmc_id: Optional[int] = None,
                             project_id: Optional[int] = None,
                             chat_message_ids: Optional[List[int]] = None,
                             status: str = 'sent_to_platform') -> GeneratedTask:
        """Создать сгенерированную задачу"""
        session = self.get_session()
        try:
            task = GeneratedTask(
                summary=summary,
                description=description,
                creator_bmc_id=creator_bmc_id,
                executor_bmc_id=executor_bmc_id,
                project_id=project_id,
                chat_message_ids=','.join(map(str, chat_message_ids)) if chat_message_ids else None,
                status=status
            )
            session.add(task)
            session.commit()
            session.refresh(task)
            logger.info(f"Создана задача: {summary}")
            return task
        finally:
            session.close()
    
    def update_task_status(self, task_id: int, status: str, bmc_task_id: Optional[int] = None):
        """Обновить статус задачи"""
        session = self.get_session()
        try:
            task = session.query(GeneratedTask).filter_by(id=task_id).first()
            if task:
                task.status = status
                if bmc_task_id:
                    task.bmc_task_id = bmc_task_id
                task.updated_at = datetime.utcnow()
                session.commit()
        finally:
            session.close()

