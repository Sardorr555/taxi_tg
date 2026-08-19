import logging
from typing import Optional
from aiogram import Router, F, types
from aiogram.types import ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.user import User
from app.services.users import UsersService
from app.services.referrals import ReferralsService
from app.services.localization import i18n
from app.bot.keyboards.language import get_language_keyboard
from app.bot.keyboards.registration import get_contact_keyboard

logger = logging.getLogger(__name__)
router = Router(name="registration")


@router.message(F.contact)
async def handle_contact(
    message: types.Message,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    contact = message.contact
    if not contact:
        return

    # Security check: Ensure the shared contact belongs to the current Telegram user
    if contact.user_id != message.from_user.id:
        logger.warning(
            f"User {message.from_user.id} attempted to submit a non-matching contact (user_id={contact.user_id})."
        )
        error_text = i18n.get("fake_contact_error", lang=lang)
        keyboard = get_contact_keyboard(lang=lang)
        await message.answer(error_text, reply_markup=keyboard)
        return

    phone = contact.phone_number.strip()
    if not phone.startswith("+"):
        phone = f"+{phone}"

    users_service = UsersService(session)
    user = await users_service.get_or_create_user(
        telegram_id=message.from_user.id,
        first_name=message.from_user.first_name,
        last_name=message.from_user.last_name,
        username=message.from_user.username,
        phone=phone,
        language=lang
    )

    # If referred_by exists on user, link referral in referrals table
    if user.referred_by:
        referrals_service = ReferralsService(session)
        await referrals_service.record_referral(
            referrer_telegram_id=user.referred_by,
            referred_user_id=user.id
        )

    # Show language selection prompt
    lang_prompt = i18n.get("select_language_prompt", lang=lang)
    inline_keyboard = get_language_keyboard()
    
    # Remove reply keyboard and show inline language picker
    await message.answer(
        lang_prompt,
        reply_markup=inline_keyboard
    )
