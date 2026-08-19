import logging
from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import User

logger = logging.getLogger(__name__)

router = Router(name="profile_router")


@router.message(F.text == "👤 Профиль и Бонусы")
async def show_user_profile(message: Message, db_user: User):
    """Displays the user profile card."""
    # Calculate status tier based on total rides
    if db_user.total_rides >= 20:
        tier = "💎 Platinum VIP (Кешбэк 7%)"
    elif db_user.total_rides >= 5:
        tier = "🥇 Gold (Кешбэк 5%)"
    else:
        tier = "🥈 Silver (Кешбэк 3%)"

    profile_card = (
        f"👤 <b>Личный профиль пассажира</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🏷 <b>Имя:</b> {db_user.full_name}\n"
        f"🆔 <b>ID клиента:</b> <code>{db_user.telegram_id}</code>\n"
        f"⭐️ <b>Рейтинг пассажира:</b> {db_user.rating:.2f} ⭐\n"
        f"🚕 <b>Совершено поездок:</b> {db_user.total_rides}\n"
        f"🎖 <b>Уровень лояльности:</b> {tier}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Бонусный счет:</b> <b>{int(db_user.bonus_balance)} ₽</b>\n"
        f"💡 <i>Бонусами можно оплачивать до 50% стоимости любых поездок.</i>"
    )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎟 Ввести промокод", callback_data="activate_promo_input"),
                InlineKeyboardButton(text="⭐️ Избранные места", callback_data="add_new_favorite"),
            ],
            [
                InlineKeyboardButton(text="🚖 Заказать такси", callback_data="start_chat_order")
            ]
        ]
    )

    await message.answer(text=profile_card, reply_markup=kb, parse_mode="HTML")
