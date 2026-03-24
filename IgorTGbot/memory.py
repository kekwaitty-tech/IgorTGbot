"""Долгосрочная память Игоря — запоминает интересные моменты из чатов."""
import json
from pathlib import Path
from datetime import datetime

MEMORY_FILE = Path(__file__).parent / "memory.json"
MAX_MEMORIES = 30


def load() -> list[dict]:
    if not MEMORY_FILE.exists():
        return []
    return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))


def save(text: str):
    memories = load()
    memories.append({
        "text": text,
        "date": datetime.now().strftime("%d.%m.%Y"),
    })
    if len(memories) > MAX_MEMORIES:
        memories = memories[-MAX_MEMORIES:]
    MEMORY_FILE.write_text(
        json.dumps(memories, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def format_for_prompt() -> str:
    """Возвращает блок памяти для system prompt (~200-300 токенов)."""
    memories = load()
    if not memories:
        return ""
    lines = [f"- [{m['date']}] {m['text']}" for m in memories[-15:]]
    return "\n## Из прошлых разговоров Игорь помнит:\n" + "\n".join(lines) + "\n"
