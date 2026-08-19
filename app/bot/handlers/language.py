import logging
from typing import Optional
from aiogram import Router, F, types
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.user import User
from app.services.users import UsersService
from app.services.localization import i18n
from app.bot.keyboards.language import get_language_keyboard
from app.bot.keyboards.menu import get_main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="language")


@router.message(Command("language"))
async def handle_language_command(
    message: types.Message,
    user: Optional[User],
    lang: str
) -> None:
    prompt_text = i18n.get("select_language_prompt", lang=lang)
    keyboard = get_language_keyboard()
    await message.answer(prompt_text, reply_markup=keyboard)


@router.callback_query(F.data.startswith("lang_"))
async def handle_language_callback(
    callback: types.CallbackQuery,
    session: AsyncSession,
    user: Optional[User]
) -> None:
    selected_lang = callback.data.replace("lang_", "").strip()
    if selected_lang not in ("ru", "uz"):
        selected_lang = "ru"

    users_service = UsersService(session)
    await users_service.update_language(
        telegram_id=callback.from_user.id,
        language=selected_lang
    )

    await callback.answer()

    # Edit inline message or confirm change
    try:
        await callback.message.delete()
    except Exception:
        pass

    # Send post-registration message with taxi button
    welcome_text = i18n.get("post_registration_welcome", lang=selected_lang)
    order_inline = get_order_taxi_inline_keyboard(lang=selected_lang)
    menu_keyboard = get_main_menu_keyboard(lang=selected_lang)

    # 1. Send the welcome message with the direct inline order button
    await callback.message.answer(
        welcome_text,
        reply_markup=order_inline
    )
    # 2. Also set the persistent reply keyboard
    await callback.message.answer(
        i18n.get("main_menu_title", lang=selected_lang),
        reply_markup=menu_keyboard
    )
