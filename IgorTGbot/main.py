"""Точка входа."""
import asyncio
import traceback
from bot import bot, dp
from config import TELEGRAM_TOKEN


async def main():
    if not TELEGRAM_TOKEN:
        print("❌ TELEGRAM_TOKEN не задан в .env")
        return
    print("✅ Семен запускается...")
    from bot import setup_scheduler
    setup_scheduler()
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Остановлен.")
    except Exception:
        traceback.print_exc()
    input("\nНажми Enter для выхода...")
