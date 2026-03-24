"""Telegram бот — читает чат, отвечает текстом в стиле Семена."""
import asyncio
import json
import logging
import random
from pathlib import Path
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.enums import ChatType
from aiogram.client.session.aiohttp import AiohttpSession
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz
from config import TELEGRAM_TOKEN
import ai
import football

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger(__name__)

bot = Bot(token=TELEGRAM_TOKEN, session=AiohttpSession(timeout=120))
dp = Dispatcher()

# История чата для контекста (chat_id → список сообщений)
_history: dict[int, list[dict]] = {}
_active_senders: dict[int, set[str]] = {}  # chat_id → set of usernames

# Активные чаты — сохраняются в файл, переживают перезапуск
_CHATS_FILE = Path(__file__).parent / "active_chats.json"

# Username реального Семена — бот не реагирует на его сообщения
OWNER_USERNAME = "smorozov7"


def _load_active_chats() -> set[int]:
    if _CHATS_FILE.exists():
        return set(json.loads(_CHATS_FILE.read_text()))
    return set()


def _save_active_chats(chats: set[int]):
    _CHATS_FILE.write_text(json.dumps(list(chats)))


_active_chats: set[int] = _load_active_chats()


def _add_to_history(chat_id: int, role: str, text: str, username: str = ""):
    if chat_id not in _history:
        _history[chat_id] = []
    _history[chat_id].append({"role": role, "content": text})
    if len(_history[chat_id]) > 20:
        _history[chat_id] = _history[chat_id][-20:]
    if username:
        if chat_id not in _active_senders:
            _active_senders[chat_id] = set()
        _active_senders[chat_id].add(username.lower())


def _is_group(message: Message) -> bool:
    return message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)


def _is_owner(message: Message) -> bool:
    return (message.from_user.username or "").lower() == OWNER_USERNAME.lower()


@dp.message(Command("start"))
async def cmd_start(message: Message):
    if not _is_group(message):
        return
    _active_chats.add(message.chat.id)
    _save_active_chats(_active_chats)


@dp.message(Command("stop"))
async def cmd_stop(message: Message):
    if not _is_group(message):
        return
    _active_chats.discard(message.chat.id)
    _save_active_chats(_active_chats)
    await message.answer("Семен замолчал.")


@dp.message(Command("text"))
async def cmd_text_mode(message: Message):
    """Ответить текстом (для отладки)."""
    if not _is_group(message):
        return
    if message.chat.id not in _active_chats:
        return
    post = message.text.replace("/text", "").strip()
    if not post:
        return
    response = await asyncio.get_event_loop().run_in_executor(
        None, ai.reply, post, _history.get(message.chat.id)
    )
    if response:
        _add_to_history(message.chat.id, "user", post)
        _add_to_history(message.chat.id, "assistant", response)
        await message.answer(response)


TRIGGER_WORDS = ["семен", "семён", "semen"]


def _extract_text(message: Message) -> str | None:
    """Извлекает текст из сообщения — обычного, пересланного или с подписью."""
    # Обычный текст
    if message.text:
        return message.text
    # Фото/видео/документ с подписью
    if message.caption:
        return message.caption
    # Пересланный пост без текста — берём описание типа контента
    if message.forward_origin:
        return "[переслал пост без текста]"
    return None


@dp.message(F.text & ~F.text.startswith("/"))
@dp.message(F.caption)
@dp.message(F.forward_origin)
async def handle_message(message: Message):
    """Семен всегда отвечает когда его зовут, и иногда сам вступает в разговор."""
    if not _is_group(message):
        return
    if message.chat.id not in _active_chats:
        return
    text = _extract_text(message)
    if not text:
        return

    text_lower = text.lower()
    forced = any(w in text_lower for w in TRIGGER_WORDS)

    # Пересланный пост — всегда реагируем
    if message.forward_origin and not message.text:
        forced = True

    # Если не позвали — отвечаем только в 25% случаев
    if not forced and random.random() > 0.25:
        return

    chat_id = message.chat.id
    loop = asyncio.get_event_loop()
    sender = message.from_user.username or ""

    log.info(f"[{message.from_user.full_name}] {text}")

    active = _active_senders.get(chat_id, set())
    response = await loop.run_in_executor(
        None, ai.reply, text, _history.get(chat_id), forced, sender, active
    )

    if response is None:
        return

    log.info(f"[Семен] {response}")

    _add_to_history(chat_id, "user", text, sender)
    _add_to_history(chat_id, "assistant", response)

    loop.run_in_executor(None, ai.try_extract_memory, text, response)

    await message.answer(response)


# ── Футбольные новости ─────────────────────────────────────────────────────────

@dp.message(Command("rf"))
async def cmd_football(message: Message):
    """Последние посты с @rflive — Семен комментирует."""
    if not _is_group(message):
        return
    loop = asyncio.get_event_loop()
    posts = await loop.run_in_executor(None, football.fetch_latest, 3)
    if not posts:
        await message.answer("хуй знает, канал не отвечает")
        return
    for post in posts:
        comment = await loop.run_in_executor(None, ai.comment_football_post, post["text"])
        if comment:
            await message.answer(f"{post['text']}\n\n— {comment}")
        else:
            await message.answer(post["text"])


async def send_football_news():
    """Проверяет новые посты @rflive и отправляет в активные чаты."""
    if not _active_chats:
        return
    loop = asyncio.get_event_loop()
    new_posts = await loop.run_in_executor(None, football.fetch_new)
    for post in new_posts:
        comment = await loop.run_in_executor(None, ai.comment_football_post, post["text"])
        for chat_id in list(_active_chats):
            try:
                if comment:
                    await bot.send_message(chat_id, f"{post['text']}\n\n— {comment}")
                else:
                    await bot.send_message(chat_id, post["text"])
            except Exception as e:
                log.error(f"[Футбол] Ошибка отправки в {chat_id}: {e}")


def setup_scheduler():
    moscow = pytz.timezone("Europe/Moscow")
    scheduler = AsyncIOScheduler(timezone=moscow)
    # Проверяем новые посты каждые 30 минут
    scheduler.add_job(send_football_news, "interval", minutes=30)
    scheduler.start()
    log.info("[Планировщик] Футбольные новости каждые 30 минут")
