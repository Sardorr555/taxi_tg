from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    WebAppInfo,
)
from bot.config import settings


def get_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Main persistent client keyboard with Telegram WebApp integration."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="🚖 Открыть карту заказа (Mini App)",
                    web_app=WebAppInfo(url=settings.WEBAPP_URL),
                )
            ],
            [
                KeyboardButton(text="⚡️ Быстрый заказ в чате"),
                KeyboardButton(text="📜 История поездок"),
            ],
            [
                KeyboardButton(text="👤 Профиль и Бонусы"),
                KeyboardButton(text="⭐️ Избранные адреса"),
            ],
            [
                KeyboardButton(text="💬 Поддержка и SOS"),
            ]
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def get_location_request_keyboard() -> ReplyKeyboardMarkup:
    """Keyboard requesting user geolocation."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📍 Отправить моё местоположение",
                    request_location=True,
                )
            ],
            [
                KeyboardButton(text="🔙 Отмена в главное меню")
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def get_cancel_reply_keyboard() -> ReplyKeyboardMarkup:
    """Simple cancel keyboard."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔙 Главное меню")]
        ],
        resize_keyboard=True,
    )
