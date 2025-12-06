"""Модели SQLAlchemy для реляционной базы данных"""
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, ForeignKey,
    create_engine, Index, Table
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class Position(Base):
    """Должности/Роли"""
    __tablename__ = 'positions'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True, comment='Название должности')
    description = Column(Text, comment='Описание обязанностей')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связи
    employees = relationship('Employee', back_populates='position')
    
    def __repr__(self):
        return f"<Position(id={self.id}, name='{self.name}')>"


class Project(Base):
    """Проекты"""
    __tablename__ = 'projects'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, comment='Название проекта')
    code = Column(String(100), unique=True, comment='Код проекта (например, TEST_PLAT)')
    description = Column(Text, comment='Описание проекта')
    manager_bmc_id = Column(Integer, ForeignKey('employees.bmc_id'), nullable=True, comment='ID менеджера проекта в BMC')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связи
    manager = relationship('Employee', foreign_keys=[manager_bmc_id], backref='managed_projects')
    chats = relationship('Chat', back_populates='project')
    employees = relationship('Employee', secondary='employee_projects', back_populates='projects')
    generated_tasks = relationship('GeneratedTask', back_populates='project')
    
    def __repr__(self):
        return f"<Project(id={self.id}, name='{self.name}', code='{self.code}')>"


class Employee(Base):
    """Сотрудники"""
    __tablename__ = 'employees'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    bmc_id = Column(Integer, unique=True, nullable=True, comment='ID в корпоративной платформе BMC')
    telegram_id = Column(Integer, unique=True, nullable=True, comment='ID в Telegram')
    first_name = Column(String(100), nullable=False, comment='Имя')
    last_name = Column(String(100), nullable=False, comment='Фамилия')
    phone_number = Column(String(50), nullable=True, comment='Номер телефона')
    birthday = Column(DateTime, nullable=True, comment='День рождения')
    position_id = Column(Integer, ForeignKey('positions.id'), nullable=True, comment='ID должности')
    project_id = Column(Integer, ForeignKey('projects.id'), nullable=True, comment='ID проекта (если постоянная привязка)')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связи
    position = relationship('Position', back_populates='employees')
    projects = relationship('Project', secondary='employee_projects', back_populates='employees')
    chat_messages = relationship('ChatMessage', back_populates='sender')
    # Связи с задачами устанавливаются программно через bmc_id
    
    @property
    def full_name(self):
        """Полное имя сотрудника"""
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f"<Employee(id={self.id}, name='{self.full_name}', bmc_id={self.bmc_id}, telegram_id={self.telegram_id})>"


# Таблица связи многие-ко-многим для Employee-Project
employee_projects = Table(
    'employee_projects',
    Base.metadata,
    Column('employee_id', Integer, ForeignKey('employees.id'), primary_key=True),
    Column('project_id', Integer, ForeignKey('projects.id'), primary_key=True),
    Index('idx_employee_projects', 'employee_id', 'project_id')
)


class Chat(Base):
    """Чаты"""
    __tablename__ = 'chats'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(Integer, unique=True, nullable=False, comment='ID чата в Telegram')
    project_id = Column(Integer, ForeignKey('projects.id'), nullable=True, comment='ID связанного проекта')
    name = Column(String(255), nullable=True, comment='Имя чата')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связи
    project = relationship('Project', back_populates='chats')
    messages = relationship('ChatMessage', back_populates='chat')
    
    def __repr__(self):
        return f"<Chat(id={self.id}, chat_id={self.chat_id}, name='{self.name}')>"


class ChatMessage(Base):
    """Сообщения чата"""
    __tablename__ = 'chat_messages'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(Integer, nullable=False, comment='ID сообщения в Telegram')
    chat_id = Column(Integer, ForeignKey('chats.id'), nullable=False, comment='ID чата')
    sender_telegram_id = Column(Integer, ForeignKey('employees.telegram_id'), nullable=True, comment='ID отправителя в Telegram')
    text = Column(Text, nullable=True, comment='Текст сообщения')
    timestamp = Column(DateTime, default=datetime.utcnow, comment='Время отправки')
    processed = Column(Boolean, default=False, comment='Обработано ли RAG для генерации задачи')
    
    # Связи
    chat = relationship('Chat', back_populates='messages')
    sender = relationship('Employee', foreign_keys=[sender_telegram_id], back_populates='chat_messages')
    
    # Индексы
    __table_args__ = (
        Index('idx_chat_message_id', 'chat_id', 'message_id', unique=True),
        Index('idx_chat_timestamp', 'chat_id', 'timestamp'),
        Index('idx_chat_processed', 'chat_id', 'processed', 'timestamp'),
    )
    
    def __repr__(self):
        return f"<ChatMessage(id={self.id}, message_id={self.message_id}, chat_id={self.chat_id})>"


class Candidate(Base):
    """Кандидаты"""
    __tablename__ = 'candidates'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, comment='Имя кандидата')
    phone = Column(String(50), nullable=True, comment='Телефон')
    desired_position = Column(String(255), nullable=True, comment='Желаемая должность')
    bmc_id = Column(Integer, nullable=True, comment='ID после создания карточки на платформе')
    status = Column(String(50), default='submitted', comment='Статус: submitted, interview_scheduled, offer_sent, accepted, declined, rejected')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<Candidate(id={self.id}, name='{self.name}', status='{self.status}')>"


class GeneratedTask(Base):
    """Сгенерированные задачи"""
    __tablename__ = 'generated_tasks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    bmc_task_id = Column(Integer, nullable=True, unique=True, comment='ID задачи на платформе после отправки')
    summary = Column(String(500), nullable=False, comment='Краткое описание задачи')
    description = Column(Text, nullable=True, comment='Полное описание задачи')
    creator_bmc_id = Column(Integer, nullable=True, comment='ID создателя задачи (bmc_id сотрудника)')
    executor_bmc_id = Column(Integer, nullable=True, comment='ID исполнителя задачи (bmc_id сотрудника)')
    project_id = Column(Integer, ForeignKey('projects.id'), nullable=True, comment='ID проекта')
    chat_message_ids = Column(Text, nullable=True, comment='ID сообщений, на основе которых создана задача (через запятую)')
    status = Column(String(50), default='sent_to_platform', comment='Статус: sent_to_platform, confirmed_by_platform')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связи
    # Примечание: creator_bmc_id и executor_bmc_id не являются ForeignKey, 
    # так как они ссылаются на bmc_id, а не на id. Связь устанавливается программно
    project = relationship('Project', foreign_keys=[project_id], back_populates='generated_tasks')
    
    def __repr__(self):
        return f"<GeneratedTask(id={self.id}, summary='{self.summary}', status='{self.status}')>"

