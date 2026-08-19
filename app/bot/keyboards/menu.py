from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from app.services.localization import i18n


def get_main_menu_keyboard(lang: str = "ru") -> ReplyKeyboardMarkup:
    btn_taxi = i18n.get("btn_order_taxi", lang=lang)
    btn_friend = i18n.get("btn_invite_friend", lang=lang)
    btn_driver = i18n.get("btn_become_driver", lang=lang)

    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn_taxi, request_location=True)],
            [KeyboardButton(text=btn_friend), KeyboardButton(text=btn_driver)]
        ],
        resize_keyboard=True
    )
    return keyboard
