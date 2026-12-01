"""Слой доступа к данным: SQLite-хранилище задач команды.

Модуль не зависит от aiogram и от config, поэтому его легко тестировать
на отдельной временной базе данных.
"""

import csv
import io
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

# Порядок колонок, единый для выборок и для CSV-экспорта.
COLUMNS = ("id", "text", "user", "created_at")

# Путь к активной базе данных; задаётся в init_db().
_db_path: Path | None = None


def init_db(db_path: str | Path) -> None:
    """Запоминает путь к БД и создаёт таблицу `tasks`, если её ещё нет.

    Вызывается один раз при старте приложения (или в тестах — с временным файлом).
    """
    global _db_path
    _db_path = Path(db_path)
    _db_path.parent.mkdir(parents=True, exist_ok=True)

    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                text       TEXT    NOT NULL,
                user       TEXT    NOT NULL,
                created_at TEXT    NOT NULL
            )
            """
        )
        # commit и close выполняет контекстный менеджер _connect().


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    """Открывает соединение с базой данных, коммитит изменения и закрывает его.

    Режим synchronous=FULL гарантирует, что каждая запись попадает на диск
    и сохраняется между перезапусками бота.
    """
    if _db_path is None:
        raise RuntimeError("База данных не инициализирована: вызовите init_db().")

    conn = sqlite3.connect(_db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA synchronous = FULL")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_task(text: str, user: str) -> int:
    """Сохраняет новую задачу и возвращает её идентификатор.

    Время создания хранится в UTC в формате ISO 8601.
    """
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with _connect() as conn:
        cursor = conn.execute(
            "INSERT INTO tasks (text, user, created_at) VALUES (?, ?, ?)",
            (text, user, created_at),
        )
        return int(cursor.lastrowid)


def get_tasks() -> list[dict[str, Any]]:
    """Возвращает все задачи в порядке добавления (от самой ранней)."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, text, user, created_at FROM tasks ORDER BY id ASC"
        ).fetchall()

    return [dict(row) for row in rows]


def tasks_to_csv_bytes(rows: Iterable[dict[str, Any]] | None = None) -> bytes:
    """Формирует CSV-файл со всеми задачами и возвращает его как байты.

    Файл кодируется в UTF-8 с BOM (utf-8-sig) и разделителем ';',
    чтобы кириллица корректно открывалась в Excel. Данные только читаются.
    """
    if rows is None:
        rows = get_tasks()

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=COLUMNS, delimiter=";", lineterminator="\r\n"
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({column: row[column] for column in COLUMNS})

    return buffer.getvalue().encode("utf-8-sig")


def format_created_at(created_at: str) -> str:
    """Переводит сохранённую UTC-метку в читаемый вид с указанием зоны."""
    try:
        moment = datetime.fromisoformat(created_at)
    except ValueError:
        return created_at

    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)

    return moment.astimezone(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
