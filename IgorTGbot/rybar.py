"""Парсит последние посты канала @rybar для военного контекста."""
import requests
from bs4 import BeautifulSoup

MILITARY_KEYWORDS = [
    "фронт", "фронте", "наступлен", "сво", "вс рф", "армия", "армии",
    "наши", "бойц", "позици", "оборон", "атак", "удар", "обстрел",
    "лиман", "харьков", "курск", "запорожье", "херсон", "донбасс",
    "авдеевк", "часов яр", "красноарм", "покровск", "торецк",
    "войска", "бригад", "дивизи", "батальон", "десант",
    "война", "войне", "войну", "боевые",
]


def is_military_topic(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in MILITARY_KEYWORDS)


def fetch_latest(max_posts: int = 6) -> str:
    """Возвращает последние посты Рыбаря как текст."""
    try:
        r = requests.get(
            "https://t.me/s/rybar",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        soup = BeautifulSoup(r.text, "html.parser")
        posts = soup.select(".tgme_widget_message_text")
        texts = [p.get_text(separator=" ", strip=True) for p in posts[-max_posts:]]
        return "\n\n---\n\n".join(texts) if texts else ""
    except Exception as e:
        return ""
