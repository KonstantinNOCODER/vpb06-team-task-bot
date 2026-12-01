"""Обработчики команд бота: /start, /add, /list, /list_csv."""

from datetime import datetime, timezone

from aiogram import Router, html
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, Message

from database import storage

router = Router()

HELP_TEXT = (
    "Доступные команды:\n"
    "/add — добавить задачу\n"
    "/list — показать все задачи\n"
    "/list_csv — выгрузить задачи в CSV\n"
    "/start — эта справка"
)


class AddTask(StatesGroup):
    """Состояния диалога добавления задачи."""

    waiting_for_text = State()


def _author(message: Message) -> str:
    """Возвращает username автора, а при его отсутствии — отображаемое имя."""
    user = message.from_user
    if user is None:
        return "unknown"
    if user.username:
        return f"@{user.username}"
    return user.full_name or str(user.id)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Приветствует пользователя и показывает справку по командам."""
    await state.clear()
    await message.answer(
        f"Привет, {html.quote(_author(message))}!\n"
        "Это общий список задач команды.\n\n" + HELP_TEXT
    )


@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext) -> None:
    """Запускает сценарий добавления задачи и ждёт её текст."""
    await state.set_state(AddTask.waiting_for_text)
    await message.answer("Отправьте текст новой задачи одним сообщением.")


@router.message(Command("list"))
async def cmd_list(message: Message) -> None:
    """Выводит все задачи в порядке добавления."""
    tasks = storage.get_tasks()

    if not tasks:
        await message.answer("Список задач пуст. Добавьте первую через /add.")
        return

    lines = [
        f"{task['id']}. {html.quote(task['text'])}\n"
        f"    {html.quote(task['user'])}, "
        f"{storage.format_created_at(task['created_at'])}"
        for task in tasks
    ]
    await message.answer("Задачи команды:\n\n" + "\n".join(lines))


@router.message(Command("list_csv"))
async def cmd_list_csv(message: Message) -> None:
    """Формирует CSV со всеми задачами и отправляет его файлом."""
    tasks = storage.get_tasks()

    if not tasks:
        await message.answer("Список задач пуст — экспортировать нечего.")
        return

    csv_bytes = storage.tasks_to_csv_bytes(tasks)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    document = BufferedInputFile(csv_bytes, filename=f"tasks_{stamp}.csv")

    await message.answer_document(
        document, caption=f"Экспорт задач: {len(tasks)} шт."
    )


@router.message(AddTask.waiting_for_text)
async def process_task_text(message: Message, state: FSMContext) -> None:
    """Принимает текст задачи, валидирует его и сохраняет в базу данных."""
    text = (message.text or "").strip()

    if not text:
        # Пустой текст или только пробелы — остаёмся в том же состоянии.
        await message.answer(
            "Текст задачи не может быть пустым. Отправьте текст задачи ещё раз."
        )
        return

    task_id = storage.add_task(text=text, user=_author(message))
    await state.clear()  # Сбрасываем состояние после успешного добавления.
    await message.answer(f"Задача #{task_id} добавлена: {html.quote(text)}")
