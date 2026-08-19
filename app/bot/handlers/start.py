import logging
from typing import Optional
from aiogram import Router, types
from aiogram.filters import CommandStart, CommandObject
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.user import User
from app.services.users import UsersService
from app.services.localization import i18n
from app.bot.keyboards.registration import get_contact_keyboard
from app.bot.keyboards.menu import get_main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="start")


@router.message(CommandStart())
async def handle_start(
    message: types.Message,
    command: CommandObject,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    # Check if referral payload was passed (e.g. /start ref_123456)
    ref_id: Optional[int] = None
    if command.args and command.args.startswith("ref_"):
        try:
            ref_id = int(command.args.replace("ref_", "").strip())
        except ValueError:
            ref_id = None

    users_service = UsersService(session)

    # Check if user exists and has a registered phone number
    if not user or not user.phone:
        # Create initial user record with referred_by if new
        if not user:
            user = await users_service.get_or_create_user(
                telegram_id=message.from_user.id,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name,
                username=message.from_user.username,
                language=lang,
                referred_by=ref_id
            )

        # Prompt user to share their contact phone number
        prompt_text = i18n.get("request_contact_prompt", lang=lang)
        keyboard = get_contact_keyboard(lang=lang)
        await message.answer(prompt_text, reply_markup=keyboard)
    else:
        # User already registered, show main menu
        menu_text = i18n.get("main_menu_title", lang=user.language)
        keyboard = get_main_menu_keyboard(lang=user.language)
        await message.answer(menu_text, reply_markup=keyboard)
