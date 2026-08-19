import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import User, OrderStatus
from bot.services.order_service import get_user_order_history
from bot.keyboards.inline import get_repeat_order_keyboard

logger = logging.getLogger(__name__)

router = Router(name="history_router")


@router.message(F.text == "📜 История поездок")
async def show_order_history(message: Message, db_user: User, session: AsyncSession):
    """Displays user's recent trips."""
    orders = await get_user_order_history(session, db_user.id, limit=6)

    if not orders:
        await message.answer(
            "📜 <b>История поездок пуста</b>\n\n"
            "Вы еще не совершали поездок. Сделайте свой первый заказ прямо сейчас!",
            parse_mode="HTML",
        )
        return

    await message.answer("📜 <b>Ваши недавние поездки:</b>", parse_mode="HTML")

    status_emojis = {
        OrderStatus.COMPLETED.value: "✅ Завершена",
        OrderStatus.CANCELLED.value: "❌ Отменена",
        OrderStatus.CREATED.value: "🔍 В поиске",
        OrderStatus.ACCEPTED.value: "🚘 В пути",
        OrderStatus.ARRIVED.value: "📍 Ожидание",
        OrderStatus.IN_PROGRESS.value: "🛣 В пути",
    }

    for order in orders:
        date_str = order.created_at.strftime("%d.%m.%Y %H:%M") if order.created_at else ""
        card = (
            f"🚖 <b>Заказ #{order.order_number}</b> ({date_str})\n"
            f"📍 {order.pickup_address}\n"
            f"🏁 {order.dropoff_address}\n"
            f"💰 <b>{int(order.final_price)} ₽</b> • {order.tariff_code.capitalize()} • {status_emojis.get(order.status, order.status)}"
        )
        if order.driver_car:
            card += f"\n🚘 {order.driver_car} ({order.driver_plate or ''})"

        await message.answer(
            text=card,
            reply_markup=get_repeat_order_keyboard(order.id),
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("repeat_order:"))
async def on_repeat_order(callback: CallbackQuery, session: AsyncSession, db_user: User):
    """Allows 1-click re-ordering of a previous trip."""
    order_id = int(callback.data.split(":")[1])
    from bot.database.models import Order
    from sqlalchemy import select
    
    stmt = select(Order).where(Order.id == order_id)
    res = await session.execute(stmt)
    prev_order = res.scalar_one_or_none()

    if not prev_order:
        await callback.answer("Заказ не найден.")
        return

    await callback.answer("Повтор заказа...")
    from bot.services.order_service import create_new_order
    from bot.keyboards.inline import get_active_order_keyboard

    new_order = await create_new_order(
        session=session,
        user=db_user,
        pickup_address=prev_order.pickup_address,
        dropoff_address=prev_order.dropoff_address,
        tariff_code=prev_order.tariff_code,
        pickup_coords=(prev_order.pickup_lat, prev_order.pickup_lon),
        dropoff_coords=(prev_order.dropoff_lat, prev_order.dropoff_lon),
        payment_method=prev_order.payment_method,
    )

    await callback.message.answer(
        text=(
            f"🔁 <b>Повторный заказ #{new_order.order_number} оформлен!</b>\n\n"
            f"📍 <b>Откуда:</b> {new_order.pickup_address}\n"
            f"🏁 <b>Куда:</b> {new_order.dropoff_address}\n"
            f"🚖 <b>Тариф:</b> {new_order.tariff_code.capitalize()}\n"
            f"💰 <b>Стоимость:</b> {int(new_order.final_price)} ₽\n\n"
            f"🔍 <i>Ищем свободную машину...</i>"
        ),
        reply_markup=get_active_order_keyboard(new_order.id, new_order.status),
        parse_mode="HTML",
    )
