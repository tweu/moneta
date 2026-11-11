import os
import hmac
import hashlib
import json
import urllib.parse
from datetime import datetime
from typing import Optional
from fastapi import Header, HTTPException, Depends, status
from sqlalchemy.orm import Session
from .database import get_db
from .models import User

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DEV_MODE = os.getenv("DEV_MODE", "True").lower() in ("true", "1", "yes")
DEV_USER_ID = int(os.getenv("DEV_USER_ID", "100001"))
DEV_USER_NAME = os.getenv("DEV_USER_NAME", "Тестовый Пользователь")


def validate_telegram_init_data(init_data: str, bot_token: str) -> Optional[dict]:
    """
    Проверка подлинности Telegram initData с использованием HMAC-SHA256
    согласно официальной спецификации Telegram Web Apps.
    """
    if not init_data or not bot_token:
        return None

    try:
        parsed = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", None)
        if not received_hash:
            return None

        # Формируем строку data_check_string
        data_check_list = [f"{k}={v}" for k, v in sorted(parsed.items())]
        data_check_string = "\n".join(data_check_list)

        # Вычисляем секретный ключ = HMAC-SHA256("WebAppData", bot_token)
        secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()

        # Вычисляем ожидаемый хеш = HMAC-SHA256(secret_key, data_check_string)
        calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

        if hmac.compare_digest(received_hash, calculated_hash):
            user_raw = parsed.get("user")
            if user_raw:
                return json.loads(user_raw)
            return parsed
        return None
    except Exception:
        return None


def get_current_user(
    authorization: Optional[str] = Header(None),
    x_telegram_init_data: Optional[str] = Header(None),
    x_dev_telegram_user_id: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> User:
    """
    Аутентификация пользователя:
    1. Проверка Telegram initData из заголовка x-telegram-init-data или Bearer-токена.
    2. В режиме DEV_MODE — поддержка тестирования без Telegram-клиента.
    3. Автоматическое создание/обновление пользователя в БД.
    """
    raw_init_data = x_telegram_init_data
    if not raw_init_data and authorization and authorization.startswith("Bearer "):
        raw_init_data = authorization[7:].strip()

    telegram_user_dict = None
    if raw_init_data and BOT_TOKEN:
        telegram_user_dict = validate_telegram_init_data(raw_init_data, BOT_TOKEN)

    # Режим разработки / отладки (если нет Telegram токена или передан dev header)
    if not telegram_user_dict and DEV_MODE:
        tg_id = int(x_dev_telegram_user_id) if x_dev_telegram_user_id and x_dev_telegram_user_id.isdigit() else DEV_USER_ID
        telegram_user_dict = {
            "id": tg_id,
            "first_name": DEV_USER_NAME,
            "username": "moneta_demo"
        }

    if not telegram_user_dict:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Не удалось авторизовать пользователя Telegram. Проверьте initData."
        )

    tg_user_id = telegram_user_dict.get("id")
    if not tg_user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="В initData отсутствует идентификатор пользователя."
        )

    user = db.query(User).filter(User.telegram_user_id == tg_user_id).first()
    if not user:
        user = User(
            telegram_user_id=tg_user_id,
            username=telegram_user_dict.get("username"),
            first_name=telegram_user_dict.get("first_name"),
            currency="KGS",
            locale=telegram_user_dict.get("language_code", "ru") or "ru"
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        # Обновляем профиль при изменении данных
        updated = False
        new_fn = telegram_user_dict.get("first_name")
        new_un = telegram_user_dict.get("username")
        if new_fn and user.first_name != new_fn:
            user.first_name = new_fn
            updated = True
        if new_un and user.username != new_un:
            user.username = new_un
            updated = True
        if updated:
            db.commit()
            db.refresh(user)

    return user

