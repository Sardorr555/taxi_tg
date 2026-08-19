from typing import Optional
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from app.services.localization import i18n


def get_location_keyboard(lang: str = "ru") -> ReplyKeyboardMarkup:
    btn_location = i18n.get("btn_send_location", lang=lang)
    btn_back = i18n.get("btn_back_to_menu", lang=lang)

    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn_location, request_location=True)],
            [KeyboardButton(text=btn_back)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    return keyboard


def get_cancel_order_inline_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    btn_cancel = i18n.get("btn_cancel_order", lang=lang)
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn_cancel, callback_data="cancel_active_order")]
        ]
    )
    return keyboard


def get_order_taxi_inline_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    btn_taxi = i18n.get("btn_order_taxi", lang=lang)
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn_taxi, callback_data="order_taxi_now")]
        ]
    )
    return keyboard


def get_driver_accepted_inline_keyboard(
    driver_phone: str,
    driver_username: Optional[str] = None,
    lang: str = "ru"
) -> InlineKeyboardMarkup:
    """Inline keyboard for client when driver accepts order with direct Call and Message buttons."""
    btn_call = i18n.get("btn_call_driver", lang=lang)
    btn_write = i18n.get("btn_write_driver", lang=lang)
    btn_cancel = i18n.get("btn_cancel_order", lang=lang)

    clean_phone = "".join(c for c in str(driver_phone) if c.isdigit() or c == "+")
    buttons = []

    call_btn = InlineKeyboardButton(text=f"📞 {clean_phone}", url=f"tel:{clean_phone}")

    if driver_username:
        clean_user = driver_username.replace("@", "").strip()
        write_btn = InlineKeyboardButton(text=btn_write, url=f"https://t.me/{clean_user}")
        buttons.append([call_btn, write_btn])
    else:
        buttons.append([call_btn])

    buttons.append([InlineKeyboardButton(text=btn_cancel, callback_data="cancel_active_order")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_post_registration_keyboard(lang: str = "ru") -> ReplyKeyboardMarkup:
    btn_taxi = i18n.get("btn_order_taxi", lang=lang)
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn_taxi)]
        ],
        resize_keyboard=True
    )
    return keyboard
