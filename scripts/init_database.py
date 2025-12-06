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

from database.relational_db import RelationalDB
from database.chroma_manager import ChromaManager
from database.dialogs_storage import DialogsStorage
from database.sync_manager import SyncManager
import config


async def init_test_data():
    """Инициализация тестовых данных согласно новой архитектуре"""
    print("=" * 60)
    print("Инициализация базы данных (новая архитектура)")
    print("=" * 60)
    
    # 1. Инициализация хранилища диалогов (SQLite)
    print("\n📦 Шаг 1: Инициализация хранилища диалогов...")
    dialogs_storage = DialogsStorage()
    await dialogs_storage.init_db()
    print("✅ База данных диалогов инициализирована")
    
    # 2. Инициализация реляционной БД (SQLAlchemy)
    print("\n📦 Шаг 2: Инициализация реляционной БД...")
    relational_db = RelationalDB(db_path=config.EMPLOYEES_DB_PATH)
    relational_db.init_db()
    print("✅ Реляционная БД инициализирована")
    
    # 3. Инициализация векторной БД (ChromaDB)
    print("\n📦 Шаг 3: Инициализация векторной БД...")
    chroma_manager = ChromaManager()
    print("✅ ChromaDB инициализирована")
    
    # Очищаем все коллекции для пересоздания векторов
    print("\n🗑️  Очистка существующих коллекций...")
    chroma_manager.clear_all_collections()
    print("✅ Коллекции очищены, векторы будут пересозданы")
    
    # 4. Создание должностей в реляционной БД
    print("\n📝 Шаг 4: Создание должностей в реляционной БД...")
    
    positions_data = [
        {
            "name": "QA Engineer",
            "description": "Отвечает за тестирование функционала, поиск багов, написание тест-кейсов"
        },
        {
            "name": "Разработчик конфигураций",
            "description": "Отвечает за разработку и поддержку конфигураций в системе"
        },
        {
            "name": "Разработчик Backend C#",
            "description": "Отвечает за разработку backend-части приложений на C# и .NET"
        },
        {
            "name": "Аналитик",
            "description": "Отвечает за анализ требований, бизнес-анализ, документацию, распределение задач, планирование спринтов, написание спецификаций"
        },
        {
            "name": "Генеральный директор CEO",
            "description": "Руководит компанией, определяет стратегию развития"
        },
        {
            "name": "Руководитель отдела разработки конфигураций",
            "description": "Управляет командой разработчиков конфигураций, распределяет задачи"
        }
    ]
    
    position_map = {}  # Для связи названий должностей с их ID
    for pos_data in positions_data:
        position = relational_db.create_position(
            name=pos_data["name"],
            description=pos_data["description"]
        )
        position_map[pos_data["name"]] = position.id
        print(f"  ✅ Создана должность: {pos_data['name']}")
    
    # 5. Создание проекта в реляционной БД
    print("\n📁 Шаг 5: Создание проекта в реляционной БД...")
    
    project = relational_db.create_project(
        name="Тестовая платформа",
        code="TEST_PLAT",
        description="Low-код платформа для средних и больших it компаний для оптимизации процессов"
    )
    print(f"  ✅ Создан проект: {project.name} (ID: {project.id})")
    
    # 6. Создание сотрудников в реляционной БД
    print("\n👥 Шаг 6: Создание сотрудников в реляционной БД...")
    
    employees_data = [
        {
            "first_name": "Роман",
            "last_name": "Бондаренко",
            "phone_number": "79536448577",
            "department": "Отдел тестирования",
            "position_name": "QA Engineer"
        },
        {
            "first_name": "Роман",
            "last_name": "Веселов",
            "phone_number": "79641546116",
            "department": "Отдел разработки конфигураций",
            "position_name": "Разработчик конфигураций"
        },
        {
            "first_name": "Алена",
            "last_name": "Голицына",
            "phone_number": "79051508075",
            "department": "Отдел разработки .NET",
            "position_name": "Разработчик Backend C#"
        },
        {
            "first_name": "Даниил",
            "last_name": "Горев",
            "phone_number": "79536557801",
            "department": "Отдел аналитики",
            "position_name": "Аналитик"
        },
        {
            "first_name": "Даниил",
            "last_name": "Коурин",
            "phone_number": "79066094261",
            "department": "Отдел разработки конфигураций",
            "position_name": "Разработчик конфигураций"
        },
        {
            "first_name": "Михаил",
            "last_name": "Меркурьев",
            "phone_number": "79206469979",
            "department": "",
            "position_name": "Генеральный директор CEO"
        },
        {
            "first_name": "Тимур",
            "last_name": "Николаев",
            "phone_number": "79121598408",
            "department": "Отдел разработки конфигураций",
            "position_name": "Разработчик конфигураций"
        },
        {
            "first_name": "Виталий",
            "last_name": "Новиков",
            "phone_number": "79536462442",
            "department": "Отдел разработки конфигураций",
            "position_name": "Руководитель отдела разработки конфигураций"
        },
        {
            "first_name": "Артём",
            "last_name": "Смирнов",
            "phone_number": "79066093673",
            "department": "Отдел разработки конфигураций",
            "position_name": "Разработчик конфигураций"
        }
    ]
    
    # Telegram ID нужно будет установить позже или получить из базы
    # Временно используем None, можно будет обновить через API
    telegram_ids = {
        "Роман Бондаренко": 340063604,
        "Роман Веселов": 736762366,
        "Алена Голицына": 522503431,
        "Даниил Горев": 1647861070,
        "Даниил Коурин": 755960528,
        "Михаил Меркурьев": 485601733,
        "Тимур Николаев": 887019043,
        "Виталий Новиков": 590556386,
        "Артём Смирнов": 874891874,
    }
    
    for emp_data in employees_data:
        position_id = position_map.get(emp_data["position_name"])
        full_name = f"{emp_data['first_name']} {emp_data['last_name']}"
        telegram_id = telegram_ids.get(full_name)
        
        employee = relational_db.create_employee(
            first_name=emp_data["first_name"],
            last_name=emp_data["last_name"],
            phone_number=emp_data.get("phone_number"),
            telegram_id=telegram_id,
            position_id=position_id,
            project_id=project.id
        )
        # Добавляем сотрудника к проекту (многие-ко-многим)
        relational_db.add_employee_to_project(employee.id, project.id)
        print(f"  ✅ Создан сотрудник: {employee.full_name} ({emp_data['position_name']}) - {emp_data.get('department', 'Без отдела')}")
    
    # 7. Создание чата в реляционной БД
    print("\n💬 Шаг 7: Создание чата в реляционной БД...")
    
    chat = relational_db.create_chat(
        chat_id=-5003021698,
        project_id=project.id,
        name="Чат проекта Тестовая платформа"
    )
    print(f"  ✅ Создан чат: {chat.name} (ID: {chat.chat_id})")
    
    # 8. Синхронизация данных в векторную БД
    print("\n🔄 Шаг 8: Синхронизация данных в векторную БД...")
    sync_manager = SyncManager(relational_db, chroma_manager)
    sync_manager.sync_all()
    
    print("\n" + "=" * 60)
    print("✅ Инициализация завершена!")
    print("=" * 60)
    
    print(f"\n📊 Статистика:")
    print(f"  - Должностей создано: {len(positions_data)}")
    print(f"  - Проектов создано: 1")
    print(f"  - Сотрудников создано: {len(employees_data)}")
    print(f"  - Чатов создано: 1")
    print(f"  - Векторов синхронизировано: {len(positions_data) + 1 + len(employees_data)}")
    
    print("\n📌 Важно:")
    print("  1. Реляционная БД хранит структурированные данные (employees.db)")
    print("  2. Векторная БД хранит эмбеддинги для семантического поиска (chroma_db)")
    print("  3. Используйте SyncManager для синхронизации при обновлении данных")
    print("  4. Убедитесь, что бот добавлен в чат проекта (ID: -5003021698)")
    print("  5. Проверьте, что TELEGRAM_BOT_TOKEN настроен в .env файле")
    print("  6. Убедитесь, что Ollama запущен и модели доступны")
    print("  7. Запустите бота командой: python main.py")
    
    print("\n💡 Использование:")
    print("  - Упомяните бота (@botname) в чате проекта для анализа диалога")
    print("  - Используйте команду /analyze для анализа последних сообщений")
    print("  - Используйте команду /status для проверки статуса бота")
    print("\n🔍 Архитектура:")
    print("  - Реляционная БД: точный доступ к структурированным данным")
    print("  - Векторная БД: семантический поиск для RAG")
    print("  - Синхронизация: автоматическое обновление векторов при изменении данных")


if __name__ == "__main__":
    asyncio.run(init_test_data())
