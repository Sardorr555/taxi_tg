from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from app.services.localization import i18n


def get_contact_keyboard(lang: str = "ru") -> ReplyKeyboardMarkup:
    button_text = i18n.get("btn_share_contact", lang=lang)
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=button_text, request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    return keyboard
