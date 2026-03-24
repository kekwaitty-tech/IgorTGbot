"""Парсер канала @rflive (Реальный футбол) для постинга новостей."""
import requests
from bs4 import BeautifulSoup
from pathlib import Path
import json

CHANNEL_URL = "https://t.me/s/rflive"
LAST_POST_FILE = Path(__file__).parent / "last_football_post.json"


def _load_last_id() -> str:
    if LAST_POST_FILE.exists():
        return json.loads(LAST_POST_FILE.read_text()).get("last_id", "")
    return ""


def _save_last_id(post_id: str):
    LAST_POST_FILE.write_text(json.dumps({"last_id": post_id}))


def fetch_latest(max_posts: int = 5) -> list[dict]:
    """Возвращает последние посты канала как список {id, text}."""
    try:
        r = requests.get(
            CHANNEL_URL,
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.select(".tgme_widget_message_wrap")
        posts = []
        for item in items[-max_posts:]:
            text_el = item.select_one(".tgme_widget_message_text")
            id_el = item.select_one(".tgme_widget_message")
            if not text_el:
                continue
            post_id = id_el.get("data-post", "") if id_el else ""
            text = text_el.get_text(separator=" ", strip=True)
            if text:
                posts.append({"id": post_id, "text": text})
        return posts
    except Exception:
        return []


def fetch_new() -> list[dict]:
    """Возвращает только новые посты (которые ещё не отправляли)."""
    last_id = _load_last_id()
    posts = fetch_latest(max_posts=10)
    if not posts:
        return []

    # Сохраняем id последнего поста
    _save_last_id(posts[-1]["id"])

    if not last_id:
        # Первый запуск — не спамим старыми постами
        return []

    # Возвращаем только посты новее last_id
    new = []
    found = False
    for p in posts:
        if found:
            new.append(p)
        if p["id"] == last_id:
            found = True

    return new
