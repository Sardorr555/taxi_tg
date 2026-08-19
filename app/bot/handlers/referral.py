import logging
from typing import Optional
from aiogram import Router, F, types, Bot
from aiogram.filters import Command
from app.database.models.user import User
from app.services.referrals import ReferralsService
from app.services.localization import i18n

logger = logging.getLogger(__name__)
router = Router(name="referral")


@router.message(Command("invite"))
@router.message(F.text.in_([
    "👥 Пригласить друга",
    "👥 Дўстни таклиф қилиш",
    "Пригласить друга",
    "Дўстни таклиф қилиш"
]))
async def handle_referral(
    message: types.Message,
    bot: Bot,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    bot_info = await bot.get_me()
    bot_username = bot_info.username or "taxi_bot"

    ref_link = ReferralsService.generate_referral_link(
        bot_username=bot_username,
        telegram_id=message.from_user.id
    )

    text_msg = i18n.get("referral_info", lang=current_lang, ref_link=ref_link)
    await message.answer(text_msg)
