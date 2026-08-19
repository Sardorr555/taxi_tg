import logging
from typing import Optional
from aiogram import Router, F, types
from aiogram.filters import Command
from app.database.models.user import User
from app.services.localization import i18n
from app.bot.keyboards.menu import get_main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="menu")


@router.message(Command("menu"))
@router.message(F.text.in_([
    "⬅️ Назад в меню",
    "⬅️ Менюга қайтиш",
    "Назад в меню",
    "Менюга қайтиш"
]))
async def handle_menu(
    message: types.Message,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    menu_text = i18n.get("main_menu_title", lang=current_lang)
    keyboard = get_main_menu_keyboard(lang=current_lang)
    await message.answer(menu_text, reply_markup=keyboard)
