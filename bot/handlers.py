import os
from dotenv import load_dotenv
from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton

load_dotenv()

router = Router()


def get_webapp_url() -> str:
    url = os.getenv("WEBAPP_URL", "https://your-domain.com").strip().rstrip("/")
    sep = "&" if "?" in url else "?"
    if "ngrok" in url and "ngrok-skip-browser-warning" not in url:
        url = f"{url}{sep}ngrok-skip-browser-warning=true"
        sep = "&"
    url = f"{url}{sep}v=1.2"
    return url


@router.message(CommandStart())
async def handle_start(message: types.Message):
    """
    Обработка команды /start:
    Приветствие и кнопка запуска Telegram Mini App 'Moneta'.
    """
    webapp_url = get_webapp_url()
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🪙 Открыть Moneta",
                    web_app=WebAppInfo(url=webapp_url)
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛍️ Найти товар в Бишкеке",
                    web_app=WebAppInfo(url=f"{webapp_url}#laptops")
                )
            ]
        ]
    )

    greeting_text = (
        f"👋 Привет, {message.from_user.first_name}!\n\n"
        "Добро пожаловать в **Moneta** — персональный финансовый планировщик для Бишкека 🇰🇬.\n\n"
        "✨ **Что умеет Moneta:**\n"
        "• 💰 Вести простой учёт доходов и расходов в сомах (KGS)\n"
        "• 📊 Планировать бюджет и контролировать лимиты трат\n"
        "• 🛍️ Искать товары и технику по реальным ценам магазинов Бишкека\n"
        "• 🎯 Рассчитывать персональный сценарий накопления на покупку\n\n"
        "Нажмите кнопку ниже или перейдите по прямой ссылке:\n"
        f"🔗 {webapp_url}"
    )

    await message.answer(
        text=greeting_text,
        reply_markup=keyboard,
        parse_mode="Markdown"
    )


@router.message()
async def handle_any_other_message(message: types.Message):
    """
    Обработка любых других сообщений (текста, кнопок):
    Отвечаем приветствием и кнопкой для открытия Mini App.
    """
    await handle_start(message)

