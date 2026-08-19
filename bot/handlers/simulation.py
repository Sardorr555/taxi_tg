import asyncio
import logging
from aiogram import Router, F
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from bot.database.models import Order, OrderStatus
from bot.services.order_service import assign_simulated_driver, update_order_status
from bot.keyboards.inline import get_active_order_keyboard, get_rating_keyboard

logger = logging.getLogger(__name__)

router = Router(name="simulation_router")


@router.callback_query(F.data.startswith("simulate_driver:"))
async def on_simulate_driver_lifecycle(callback: CallbackQuery, session: AsyncSession):
    """Simulates the entire real-time lifecycle of an order for testing and demo."""
    await callback.answer("⚡️ Запуск симуляции водителя...")
    order_id = int(callback.data.split(":")[1])

    # Step 1: Assign driver (ACCEPTED)
    order = await assign_simulated_driver(session, order_id)
    if not order:
        await callback.message.answer("Заказ не найден.")
        return

    accepted_text = (
        f"🚘 <b>Водитель найден и выехал к вам!</b>\n\n"
        f"👤 <b>Водитель:</b> {order.driver_name} (⭐️ {order.driver_rating})\n"
        f"🚗 <b>Автомобиль:</b> {order.driver_car}\n"
        f"🔢 <b>Госномер:</b> <code>{order.driver_plate}</code>\n"
        f"📞 <b>Телефон:</b> {order.driver_phone}\n\n"
        f"⏱ <b>Время подачи:</b> ~3-4 минуты"
    )

    try:
        await callback.message.edit_text(
            text=accepted_text,
            reply_markup=get_active_order_keyboard(order.id, OrderStatus.ACCEPTED.value),
            parse_mode="HTML",
        )
    except Exception:
        pass

    # Asynchronous task to progress order status
    asyncio.create_task(_run_simulation_steps(callback.bot, callback.message.chat.id, order.id))


async def _run_simulation_steps(bot, chat_id: int, order_id: int):
    """Background progressor for simulation."""
    await asyncio.sleep(4)

    # Step 2: Driver Arrived
    from bot.database.db import async_session
    async with async_session() as session:
        order = await update_order_status(session, order_id, OrderStatus.ARRIVED)
        if not order or order.status == OrderStatus.CANCELLED.value:
            return

    arrived_text = (
        f"📍 <b>Водитель ожидает вас на месте посадки!</b>\n\n"
        f"🚘 <b>{order.driver_car}</b>, госномер <code>{order.driver_plate}</code>\n"
        f"⏳ Бесплатное время ожидания: <b>3 минуты</b>.\n"
        f"Выходите, пожалуйста, к автомобилю."
    )
    await bot.send_message(
        chat_id=chat_id,
        text=arrived_text,
        reply_markup=get_active_order_keyboard(order.id, OrderStatus.ARRIVED.value),
        parse_mode="HTML",
    )

    await asyncio.sleep(5)

    # Step 3: In Progress
    async with async_session() as session:
        order = await update_order_status(session, order_id, OrderStatus.IN_PROGRESS)
        if not order or order.status == OrderStatus.CANCELLED.value:
            return

    in_progress_text = (
        f"🛣 <b>Поездка началась!</b>\n\n"
        f"🏁 Направляемся по адресу: <b>{order.dropoff_address}</b>.\n"
        f"Желаем комфортной и безопасной дороги!"
    )
    await bot.send_message(
        chat_id=chat_id,
        text=in_progress_text,
        reply_markup=get_active_order_keyboard(order.id, OrderStatus.IN_PROGRESS.value),
        parse_mode="HTML",
    )

    await asyncio.sleep(6)

    # Step 4: Completed
    async with async_session() as session:
        order = await update_order_status(session, order_id, OrderStatus.COMPLETED)
        if not order or order.status == OrderStatus.CANCELLED.value:
            return
            
    cashback = round(order.final_price * 0.03, 1)

    completed_text = (
        f"🏁 <b>Поездка успешно завершена!</b>\n\n"
        f"🧾 <b>Электронный чек:</b>\n"
        f"• Номер заказа: #{order.order_number}\n"
        f"• Маршрут: {order.pickup_address} ➡️ {order.dropoff_address}\n"
        f"• Дистанция: {order.distance_km} км\n"
        f"• Итого к оплате: <b>{int(order.final_price)} ₽</b>\n"
        f"🎁 Начислен кешбэк: <b>+{cashback} ₽</b> бонусами\n\n"
        f"🌟 <b>Пожалуйста, оцените качество поездки:</b>"
    )

    await bot.send_message(
        chat_id=chat_id,
        text=completed_text,
        reply_markup=get_rating_keyboard(order.id),
        parse_mode="HTML",
    )
