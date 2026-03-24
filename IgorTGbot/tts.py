"""ElevenLabs TTS с нормализацией текста → OGG Opus для Telegram."""
import io
import re
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings
from pydub import AudioSegment
from config import ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID

_client = None

# Alias-замены для правильных ударений на русском.
# Добавляй слова по мере того как ElevenLabs ломает произношение.
STRESS_ALIASES: dict[str, str] = {
    "Вован":  "Вова́н",
    "Денчик": "Де́нчик",
    "Гиндель": "Ги́ндель",
    "регламентировать": "рэгламэнтировать",
    "регламентируем":   "рэгламэнтируем",
    "регламентирует":   "рэгламэнтирует",
    "регламентировано": "рэгламэнтировано",
    "гражданскую":      "гражданскую",
    "комитет":          "комитэт",
    "комитете":         "комитэтэ",
    "инстанции":        "инстанции",
    "электровелосипед": "элэктровэлосипэд",
    "электровелосипеде":"элэктровэлосипэдэ",
}


def _normalize(text: str) -> str:
    """
    Готовит текст для ElevenLabs:
    - alias-замены для ударений
    - SSML-паузы по пунктуации
    - обрезка лишних пробелов
    """
    # Alias-замены (нижний регистр → ищем без учёта регистра)
    for word, alias in STRESS_ALIASES.items():
        text = re.sub(re.escape(word), alias, text, flags=re.IGNORECASE)

    # Многоточие → пауза через запятую (без SSML)
    text = re.sub(r'\.\.\.', '…', text)

    return text.strip()


def get_client() -> ElevenLabs:
    global _client
    if _client is None:
        _client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
    return _client


def synthesize_ogg(text: str) -> bytes:
    """Возвращает OGG Opus байты для отправки как голосовое в Telegram."""
    client = get_client()
    prepared = _normalize(text)

    audio_bytes = b"".join(client.text_to_speech.convert(
        voice_id=ELEVENLABS_VOICE_ID,
        text=prepared,
        model_id="eleven_multilingual_v2",
        voice_settings=VoiceSettings(
            stability=0.50,         # рекомендуемая стартовая точка
            similarity_boost=0.75,  # рекомендуемая стартовая точка
            style=0.0,              # 0 = нейтральнее, поднимай если нужно больше экспрессии
            use_speaker_boost=True,
        ),
    ))

    # MP3 → OGG Opus (формат Telegram)
    mp3 = AudioSegment.from_file(io.BytesIO(audio_bytes), format="mp3")
    buf = io.BytesIO()
    mp3.export(buf, format="ogg", codec="libopus")
    return buf.getvalue()
