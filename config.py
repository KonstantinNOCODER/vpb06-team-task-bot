"""Конфигурация проекта: загрузка настроек из переменных окружения."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Корень проекта — каталог, в котором лежит этот файл.
BASE_DIR = Path(__file__).resolve().parent

# Читаем .env из корня проекта (реальный токен в код не попадает).
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError(
        "Переменная BOT_TOKEN не найдена. "
        "Создайте файл .env по образцу .env.example и укажите токен бота."
    )

# Путь к файлу базы данных SQLite (можно переопределить через .env).
DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "tasks.db"))
