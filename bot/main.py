import os
import asyncio
import logging
from dotenv import load_dotenv

# Загружаем переменные из .env до импорта локальных модулей
load_dotenv()

from aiogram import Bot, Dispatcher
try:
    from .handlers import router
except (ImportError, ValueError):
    from handlers import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(name)s - %(message)s")
logger = logging.getLogger("moneta_bot")


async def main():
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        logger.error("ОШИБКА: Переменная BOT_TOKEN не задана в файле .env!")
        return

    bot = Bot(token=bot_token)
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Бот Moneta успешно запущен...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

