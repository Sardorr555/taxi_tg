import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from bot.database.models import User, PromoCode
from bot.database.db import get_promo_code
from bot.states.order_states import PromoForm

logger = logging.getLogger(__name__)

router = Router(name="promo_router")


@router.message(F.text.contains("Бонусы") | (F.text == "🎁 Промокоды"))
@router.callback_query(F.data == "view_promo_section")
async def show_promo_section(event: Message | CallbackQuery, db_user: User, session: AsyncSession):
    """Displays user's bonus balance and promo code options."""
    if isinstance(event, CallbackQuery):
        await event.answer()
        message = event.message
    else:
        message = event

    # Fetch active promo codes
    stmt = select(PromoCode).where(PromoCode.is_active == True)
    res = await session.execute(stmt)
    promos = list(res.scalars().all())

    promos_list_text = ""
    for p in promos:
        disc = f"{p.discount_percent}%" if p.discount_percent > 0 else f"{int(p.discount_fixed)} ₽"
        min_order = f" (от {int(p.min_order_amount)} ₽)" if p.min_order_amount > 0 else ""
        promos_list_text += f"• <code>{p.code}</code> — скидка <b>{disc}</b>{min_order}\n"

    text = (
        f"🎁 <b>Промокоды и Бонусная программа</b>\n\n"
        f"💰 <b>Ваш бонусный баланс:</b> <code>{int(db_user.bonus_balance)} ₽</code>\n"
        f"⭐ <b>Кешбэк:</b> 3% с каждой завершенной поездки начисляется на ваш баланс!\n\n"
        f"🎟 <b>Доступные промокоды:</b>\n"
        f"{promos_list_text if promos_list_text else '• В данный момент нет активных акций'}\n"
        f"💡 <i>Промокод также можно применить прямо во время оформления заказа!</i>"
    )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎟 Ввести промокод", callback_data="activate_promo_input")
            ],
            [
                InlineKeyboardButton(text="🚖 Заказать поездку", callback_data="start_chat_order")
            ]
        ]
    )

    await message.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "activate_promo_input")
async def start_promo_activation(callback: CallbackQuery, state: FSMContext):
    """Prompts user to enter promo code."""
    await callback.answer()
    await state.set_state(PromoForm.waiting_for_code)
    await callback.message.answer(
        "🎟 Введите промокод для активации (например: <code>START10</code>, <code>TAXI2026</code>, <code>VIP50</code>):",
        parse_mode="HTML",
    )


@router.message(PromoForm.waiting_for_code, F.text)
async def process_promo_activation(message: Message, state: FSMContext, session: AsyncSession, db_user: User):
    """Validates entered promo code and credits bonus if fixed or gives confirmation."""
    code_input = message.text.strip().upper()
    await state.clear()

    promo = await get_promo_code(session, code_input)
    if not promo:
        await message.answer(
            f"❌ Промокод «<b>{code_input}</b>» не найден или его срок действия истек.",
            parse_mode="HTML",
        )
        return

    if promo.discount_fixed > 0:
        # Credit directly to user balance
        db_user.bonus_balance += promo.discount_fixed
        promo.used_count += 1
        await session.commit()
        await message.answer(
            f"🎉 <b>Промокод «{promo.code}» успешно активирован!</b>\n\n"
            f"На ваш баланс начислено <b>+{int(promo.discount_fixed)} ₽</b>.\n"
            f"Текущий баланс: <b>{int(db_user.bonus_balance)} ₽</b>",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            f"🎉 <b>Промокод «{promo.code}» активен!</b>\n\n"
            f"Вы получите скидку <b>{promo.discount_percent}%</b> при оформлении следующей поездки.",
            parse_mode="HTML",
        )
