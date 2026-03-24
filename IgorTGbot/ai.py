"""AI с личностью Семена + долгосрочная память."""
from pathlib import Path
from openai import OpenAI
from config import OPENROUTER_API_KEY, OPENROUTER_MODEL
import memory

_client = None
_personality = None

# Маппинг юзернеймов → как Семен их называет
PEOPLE = {
    "katai7":       "Кулич",
    "steldiin":     "Сережа",
    "beerybaron":   "Дед",
    "lazylynx92":   "Черный",
    "mikey_psk":    "Яблоко (Грушин)",
    "axrolxx":      "Ден",
    "tdosir":       "Сардель (иногда Сисон)",
    "drayex":       "Игорек",
    "universalir":  "Санек",
    "raventool":    "Санечка",
}


def _load_personality() -> str:
    global _personality
    if _personality is None:
        path = Path(__file__).parent / "personality.md"
        _personality = path.read_text(encoding="utf-8")
    return _personality


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=OPENROUTER_API_KEY,
        )
    return _client


def reply(post_text: str, chat_history: list[dict] = None, forced: bool = False, sender_username: str = None, active_usernames: set = None) -> str | None:
    """
    Генерирует ответ в стиле Семена.
    forced=True  — позвали по имени, отвечает всегда.
    forced=False — сам решает, есть ли что сказать. None = молчит.
    """
    personality = _load_personality()
    memories = memory.format_for_prompt()

    if forced:
        decision_rule = "Тебя позвали по имени — ты ОБЯЗАН ответить."
    else:
        decision_rule = (
            "Ты сам решаешь, вступать ли в разговор. "
            "Отвечай РЕДКО — только если тебя реально задело, есть конкретное мнение или уместная шутка. "
            "В большинстве случаев лучше промолчать. Если нет чёткой причины ответить — ответь строго: МОЛЧУ"
        )

    # Показываем только тех кто реально писал в этом разговоре
    if active_usernames:
        visible = {u: n for u, n in PEOPLE.items() if u in active_usernames}
    else:
        visible = PEOPLE

    people_block = "## Люди в этом разговоре (как их называет Семен):\n" + \
        "\n".join(f"- @{u} → {name}" for u, name in visible.items()) + \
        "\nНЕ упоминай людей которых нет в этом списке."

    sender_name = PEOPLE.get((sender_username or "").lower().lstrip("@"))
    sender_block = f"\nСейчас к тебе обращается: {sender_name} (@{sender_username})" if sender_name else ""

    system_prompt = f"""Ты — Семен. Отвечай ТОЛЬКО от его лица, точно в его стиле.

{personality}

{people_block}{sender_block}

{memories}
{decision_rule}

Правила:
- Коротко, 1-2 предложения. Максимум 3 если тема большая
- Ты живой человек в чате — отвечаешь на конкретное сообщение, не выдаёшь монолог
- Примеры в personality.md — это АРХИВ прошлых сообщений для понимания стиля. Не повторяй их дословно
- Каждый ответ должен быть реакцией именно на это сообщение
- Обращайся к людям по именам из списка, не придумывай клички
- Только текст ответа, без кавычек"""

    messages = [{"role": "system", "content": system_prompt}]
    if chat_history:
        messages.extend(chat_history[-10:])
    messages.append({"role": "user", "content": post_text})

    response = get_client().chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=messages,
        temperature=0.95,
    )

    text = (response.choices[0].message.content or "").strip()

    if not forced and text.upper().startswith("МОЛЧУ"):
        return None

    return text if text else ("..." if forced else None)


def comment_football_post(post_text: str) -> str | None:
    """Семен комментирует футбольный пост в своём стиле."""
    personality = _load_personality()
    try:
        response = get_client().chat.completions.create(
            model=OPENROUTER_MODEL,
            messages=[
                {"role": "system", "content": f"""Ты — Семен. Говоришь точно в его стиле.

{personality}

Ты сам скидываешь ребятам интересные футбольные новости и комментируешь их.
Никто тебя не просил — ты сам решил поделиться. Кратко, по-своему, с эмоцией."""},
                {"role": "user", "content":
                    f"Вот пост с канала Реальный футбол:\n\n{post_text}\n\n"
                    "Прокомментируй в своём стиле — 1-2 предложения. Можешь защитить Реал или Спартак если их касается, или просто выразить мнение."}
            ],
            temperature=0.95,
        )
        return (response.choices[0].message.content or "").strip() or None
    except Exception:
        return None


def try_extract_memory(user_text: str, semen_reply: str):
    """
    После ответа Семена — проверяет, есть ли что запомнить.
    Вызывается в фоне, не блокирует ответ.
    """
    prompt = (
        f"Сообщение в чате: \"{user_text}\"\n"
        f"Ответ Семена: \"{semen_reply}\"\n\n"
        "Есть ли здесь конкретный факт о ДРУГИХ ЛЮДЯХ или событиях (не о Семене), "
        "который стоит запомнить для будущих разговоров?\n"
        "Подходит: чьё-то имя, факт о конкретном человеке, договорённость, произошедшее событие.\n"
        "НЕ подходит: черты характера Семена, его привычки, его работа — это уже известно.\n"
        "Если есть что запомнить — напиши ОДНО короткое предложение. Если нет — ответь: НЕТ"
    )

    try:
        response = get_client().chat.completions.create(
            model=OPENROUTER_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=80,
        )
        result = (response.choices[0].message.content or "").strip()
        if result and not result.upper().startswith("НЕТ"):
            memory.save(result)
    except Exception:
        pass
