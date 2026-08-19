from app.bot.keyboards.registration import get_contact_keyboard
from app.bot.keyboards.language import get_language_keyboard
from app.bot.keyboards.menu import get_main_menu_keyboard
from app.bot.keyboards.taxi import (
    get_location_keyboard,
    get_cancel_order_inline_keyboard,
    get_post_registration_keyboard,
)

__all__ = [
    "get_contact_keyboard",
    "get_language_keyboard",
    "get_main_menu_keyboard",
    "get_location_keyboard",
    "get_cancel_order_inline_keyboard",
    "get_post_registration_keyboard",
]
