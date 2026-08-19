import logging
from typing import Optional
from aiogram import Router, F, types
from aiogram.filters import Command
from app.database.models.user import User
from app.services.localization import i18n

logger = logging.getLogger(__name__)
router = Router(name="driver")


@router.message(Command("driver"))
@router.message(F.text.in_([
    "🚗 Стать водителем",
    "🚗 Ҳайдовчи бўлиш",
    "Стать водителем",
    "Ҳайдовчи бўлиш"
]))
async def handle_become_driver(
    message: types.Message,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    text_msg = i18n.get("become_driver_info", lang=current_lang)
    await message.answer(text_msg)
