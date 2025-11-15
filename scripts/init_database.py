"""Скрипт для инициализации базы данных с тестовыми данными"""
import asyncio
import sys
import os
from pathlib import Path

# Настройка кодировки для Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    os.environ['PYTHONIOENCODING'] = 'utf-8'

# Добавляем корневую директорию в путь
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.chroma_manager import ChromaManager
from database.dialogs_storage import DialogsStorage


async def init_test_data():
    """Инициализация тестовых данных"""
    print("Инициализация базы данных...")
    
    # Инициализация хранилища диалогов
    dialogs_storage = DialogsStorage()
    await dialogs_storage.init_db()
    print("✅ База данных диалогов инициализирована")
    
    # Инициализация ChromaDB
    chroma_manager = ChromaManager()
    print("✅ ChromaDB инициализирована")
    
    # Очищаем все коллекции для пересоздания векторов
    print("\n🗑️  Очистка существующих коллекций...")
    chroma_manager.clear_all_collections()
    print("✅ Коллекции очищены, векторы будут пересозданы")
    
    # Добавляем сотрудников проекта
    print("\n📝 Добавление сотрудников...")
    
    employees = [
        {
            "name": "Бондаренко Роман",
            "telegram_id": 340063604,
            "position": "QA Engineer",
            "skills": ["Тестирование", "QA", "Тест-кейсы", "Багрепорты", "Отдел тестирования"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Веселов Роман",
            "telegram_id": 736762366,
            "position": "Разработчик конфигураций",
            "skills": ["Разработка конфигураций", "Конфигурирование", "Отдел разработки конфигураций"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Голицына Алена",
            "telegram_id": 522503431,
            "position": "Разработчик Backend C#",
            "skills": ["C#", ".NET", "Backend", "ASP.NET", "Entity Framework", "SQL Server", "Отдел разработки .NET"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Горев Даниил",
            "telegram_id": 1647861070,
            "position": "Аналитик",
            "skills": ["Аналитика", "Требования", "Бизнес-анализ", "Документация", "Отдел аналитики", "Распеделение задач", "Планирование спринтов", "Написание спекофикаций"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Коурин Даниил",
            "telegram_id": 755960528,
            "position": "Разработчик конфигураций",
            "skills": ["Разработка конфигураций", "Конфигурирование", "Отдел разработки конфигураций"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Меркурьев Михаил",
            "telegram_id": 485601733,
            "position": "Генеральный директор CEO",
            "skills": ["Управление", "Руководство", "Стратегия", "Бизнес"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Николаев Тимур",
            "telegram_id": 887019043,
            "position": "Разработчик конфигураций",
            "skills": ["Разработка конфигураций", "Конфигурирование", "Отдел разработки конфигураций"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Новиков Виталий",
            "telegram_id": 590556386,
            "position": "Руководитель отдела разработки конфигураций",
            "skills": ["Управление командой", "Руководство", "Распеделение задач"],
            "projects": ["Тестовая платформа"]
        },
        {
            "name": "Смирнов Артём",
            "telegram_id": 874891874,
            "position": "Разработчик конфигураций",
            "skills": ["Разработка конфигураций", "Конфигурирование", "Отдел разработки конфигураций"],
            "projects": ["Тестовая платформа"]
        }
    ]
    
    for emp in employees:
        chroma_manager.add_employee(**emp)
        print(f"  ✅ Добавлен: {emp['name']} ({emp['position']})")
    
    # Добавляем проекты
    print("\n📁 Добавление проектов...")
    
    projects = [
        {
            "name": "Тестовая платформа",
            "description": "Low-код платформа для средних и больших it компаний для оптимизации процессов",
            "telegram_chat_id": -5003021698,
            "technologies": ["C#", ".NET", "Конфигурации", "Тестирование", "Аналитика"]
        }
    ]
    
    for proj in projects:
        chroma_manager.add_project(**proj)
        print(f"  ✅ Добавлен проект: {proj['name']}")
    
    # Добавляем информацию о чатах
    print("\n💬 Добавление информации о чатах...")
    
    for proj in projects:
        chroma_manager.add_chat(
            chat_id=proj["telegram_chat_id"],
            chat_title=f"Чат проекта {proj['name']}",
            project_id=f"project_{proj['telegram_chat_id']}"
        )
        print(f"  ✅ Добавлен чат: {proj['name']} (ID: {proj['telegram_chat_id']})")
    
    print("\n✅ Инициализация завершена!")
    print(f"\n📊 Статистика:")
    print(f"  - Сотрудников добавлено: {len(employees)}")
    print(f"  - Проектов добавлено: {len(projects)}")
    print(f"  - Чатов добавлено: {len(projects)}")
    print("\n📌 Важно:")
    print("  1. Убедитесь, что бот добавлен в чат проекта (ID: -5003021698)")
    print("  2. Проверьте, что TELEGRAM_BOT_TOKEN настроен в .env файле")
    print("  3. Убедитесь, что Ollama запущен и модели доступны")
    print("  4. Запустите бота командой: python main.py")
    print("\n💡 Использование:")
    print("  - Упомяните бота (@botname) в чате проекта для анализа диалога")
    print("  - Используйте команду /analyze для анализа последних сообщений")
    print("  - Используйте команду /status для проверки статуса бота")


if __name__ == "__main__":
    asyncio.run(init_test_data())

