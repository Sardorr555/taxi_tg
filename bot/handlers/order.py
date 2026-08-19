import json
import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, Location
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from bot.database.models import User, Order, OrderStatus, PaymentMethod
from bot.database.db import get_active_tariffs, get_tariff_by_code, get_promo_code
from bot.states.order_states import OrderForm, FeedbackForm
from bot.keyboards.reply import get_location_request_keyboard, get_main_reply_keyboard
from bot.keyboards.inline import (
    get_tariffs_keyboard,
    get_options_keyboard,
    get_payment_methods_keyboard,
    get_order_confirmation_keyboard,
    get_active_order_keyboard,
    get_rating_keyboard,
)
from bot.services.geocoding import reverse_geocode, forward_geocode
from bot.services.pricing import calculate_haversine_distance, estimate_duration_minutes, calculate_order_price, OPTIONS_PRICING
from bot.services.order_service import (
    create_new_order,
    get_active_order_for_user,
    update_order_status,
)

logger = logging.getLogger(__name__)

router = Router(name="order_router")


# --- ORDER ENTRY POINT ---
@router.message(F.text == "⚡️ Быстрый заказ в чате")
@router.callback_query(F.data == "start_chat_order")
async def start_chat_order_flow(event: Message | CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    """Starts the step-by-step chat ordering flow."""
    if isinstance(event, CallbackQuery):
        await event.answer()
        message = event.message
    else:
        message = event

    # Check if there is an active order
    active = await get_active_order_for_user(session, db_user.id)
    if active:
        await message.answer(
            f"⚠️ У вас уже есть активный заказ <b>#{active.order_number}</b> со статусом: {active.status}.\n"
            f"Завершите или отмените его перед созданием нового.",
            reply_markup=get_active_order_keyboard(active.id, active.status),
            parse_mode="HTML",
        )
        return

    await state.clear()
    await state.set_state(OrderForm.waiting_for_pickup)
    await state.update_data(
        selected_tariff="economy",
        selected_options=[],
        payment_method="cash",
        promo_code=None,
        comment=None,
    )

    prompt = (
        "📍 <b>Шаг 1 из 4: Откуда вас забрать?</b>\n\n"
        "Отправьте адрес текстом (например: <i>ул. Тверская, 12</i>) "
        "или нажмите кнопку ниже, чтобы передать текущую геопозицию с телефона."
    )
    await message.answer(
        text=prompt,
        reply_markup=get_location_request_keyboard(),
        parse_mode="HTML",
    )


# --- STEP 1: PICKUP LOCATION ---
@router.message(OrderForm.waiting_for_pickup, F.location)
async def process_pickup_location(message: Message, state: FSMContext):
    """Handles location point A from GPS pin."""
    lat = message.location.latitude
    lon = message.location.longitude
    address = await reverse_geocode(lat, lon)

    await state.update_data(
        pickup_address=address,
        pickup_lat=lat,
        pickup_lon=lon,
    )
    await state.set_state(OrderForm.waiting_for_dropoff)

    await message.answer(
        f"✅ <b>Точка посадки:</b> {address}\n\n"
        f"🏁 <b>Шаг 2 из 4: Куда едем?</b>\n"
        f"Напишите адрес назначения (например: <i>Красная площадь, 1</i> или <i>Аэропорт Шереметьево</i>):",
        reply_markup=get_main_reply_keyboard(),
        parse_mode="HTML",
    )


@router.message(OrderForm.waiting_for_pickup, F.text)
async def process_pickup_text(message: Message, state: FSMContext):
    """Handles location point A from text input."""
    if message.text == "🔙 Отмена в главное меню" or message.text == "🔙 Главное меню":
        await state.clear()
        await message.answer("Заказ отменен.", reply_markup=get_main_reply_keyboard())
        return

    text = message.text.strip()
    geocode_info = await forward_geocode(text)
    
    lat = geocode_info["lat"] if geocode_info else 55.7558
    lon = geocode_info["lon"] if geocode_info else 37.6173
    display_addr = geocode_info["display_name"] if geocode_info else text

    await state.update_data(
        pickup_address=text,
        pickup_lat=lat,
        pickup_lon=lon,
    )
    await state.set_state(OrderForm.waiting_for_dropoff)

    await message.answer(
        f"✅ <b>Точка посадки:</b> {text}\n\n"
        f"🏁 <b>Шаг 2 из 4: Куда едем?</b>\n"
        f"Напишите адрес или место назначения:",
        reply_markup=get_main_reply_keyboard(),
        parse_mode="HTML",
    )


# --- STEP 2: DROPOFF LOCATION ---
@router.message(OrderForm.waiting_for_dropoff, F.text)
async def process_dropoff_text(message: Message, state: FSMContext, session: AsyncSession):
    """Handles location point B and presents tariff selection."""
    if message.text == "🔙 Главное меню":
        await state.clear()
        await message.answer("Заказ отменен.", reply_markup=get_main_reply_keyboard())
        return

    text = message.text.strip()
    geocode_info = await forward_geocode(text)

    lat = geocode_info["lat"] if geocode_info else 55.7512
    lon = geocode_info["lon"] if geocode_info else 37.6184

    data = await state.get_data()
    p_lat = data.get("pickup_lat", 55.7558)
    p_lon = data.get("pickup_lon", 37.6173)

    distance_km = calculate_haversine_distance(p_lat, p_lon, lat, lon)
    duration_min = estimate_duration_minutes(distance_km)

    await state.update_data(
        dropoff_address=text,
        dropoff_lat=lat,
        dropoff_lon=lon,
        distance_km=distance_km,
        duration_min=duration_min,
    )
    await state.set_state(OrderForm.choosing_tariff)

    tariffs = await get_active_tariffs(session)
    selected_tariff = data.get("selected_tariff", "economy")

    # Render summary card
    summary_text = (
        f"🚖 <b>Маршрут поездки:</b>\n"
        f"📍 <b>Откуда:</b> {data.get('pickup_address')}\n"
        f"🏁 <b>Куда:</b> {text}\n"
        f"📏 <b>Расстояние:</b> ~{distance_km} км (~{duration_min} мин в пути)\n\n"
        f"👉 <b>Шаг 3 из 4: Выберите тариф:</b>"
    )

    await message.answer(
        text=summary_text,
        reply_markup=get_tariffs_keyboard(tariffs, selected_tariff),
        parse_mode="HTML",
    )


# --- TARIFF & OPTIONS HANDLERS ---
@router.callback_query(F.data.startswith("select_tariff:"))
async def on_select_tariff(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    """Updates selected tariff in state."""
    tariff_code = callback.data.split(":")[1]
    await state.update_data(selected_tariff=tariff_code)

    tariffs = await get_active_tariffs(session)
    await callback.message.edit_reply_markup(
        reply_markup=get_tariffs_keyboard(tariffs, tariff_code)
    )
    await callback.answer(f"Выбран тариф: {tariff_code.capitalize()}")


@router.callback_query(F.data == "confirm_tariff_next")
async def on_confirm_tariff_next(callback: CallbackQuery, state: FSMContext):
    """Proceeds to options / wishes."""
    await callback.answer()
    data = await state.get_data()
    selected_options = data.get("selected_options", [])
    await state.set_state(OrderForm.choosing_options)

    await callback.message.edit_text(
        text=(
            "✨ <b>Дополнительные пожелания к поездке:</b>\n\n"
            "Нажмите на опцию, чтобы включить или выключить её:"
        ),
        reply_markup=get_options_keyboard(selected_options),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("toggle_option:"))
async def on_toggle_option(callback: CallbackQuery, state: FSMContext):
    """Toggles option on/off."""
    opt_key = callback.data.split(":")[1]
    data = await state.get_data()
    options = list(data.get("selected_options", []))

    if opt_key in options:
        options.remove(opt_key)
        await callback.answer("Опция убрана")
    else:
        options.append(opt_key)
        await callback.answer("Опция добавлена")

    await state.update_data(selected_options=options)
    await callback.message.edit_reply_markup(reply_markup=get_options_keyboard(options))


@router.callback_query(F.data == "back_to_tariffs")
async def on_back_to_tariffs(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    """Navigates back to tariff list."""
    await callback.answer()
    data = await state.get_data()
    tariffs = await get_active_tariffs(session)
    selected_tariff = data.get("selected_tariff", "economy")
    await state.set_state(OrderForm.choosing_tariff)

    summary_text = (
        f"🚖 <b>Маршрут поездки:</b>\n"
        f"📍 <b>Откуда:</b> {data.get('pickup_address')}\n"
        f"🏁 <b>Куда:</b> {data.get('dropoff_address')}\n"
        f"📏 <b>Расстояние:</b> ~{data.get('distance_km')} км\n\n"
        f"👉 <b>Выберите тариф:</b>"
    )
    await callback.message.edit_text(
        text=summary_text,
        reply_markup=get_tariffs_keyboard(tariffs, selected_tariff),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "goto_payment_selection")
async def on_goto_payment(callback: CallbackQuery, state: FSMContext):
    """Proceeds to payment method selection."""
    await callback.answer()
    data = await state.get_data()
    payment_method = data.get("payment_method", "cash")
    await state.set_state(OrderForm.choosing_payment)

    await callback.message.edit_text(
        text="💳 <b>Шаг 4 из 4: Выберите способ оплаты:</b>",
        reply_markup=get_payment_methods_keyboard(payment_method),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("select_payment:"))
async def on_select_payment(callback: CallbackQuery, state: FSMContext):
    """Updates selected payment method."""
    method = callback.data.split(":")[1]
    await state.update_data(payment_method=method)
    await callback.message.edit_reply_markup(reply_markup=get_payment_methods_keyboard(method))
    await callback.answer()


@router.callback_query(F.data == "back_to_options")
async def on_back_to_options(callback: CallbackQuery, state: FSMContext):
    """Goes back to options list."""
    await callback.answer()
    data = await state.get_data()
    options = data.get("selected_options", [])
    await state.set_state(OrderForm.choosing_options)
    await callback.message.edit_text(
        text="✨ <b>Дополнительные пожелания к поездке:</b>",
        reply_markup=get_options_keyboard(options),
        parse_mode="HTML",
    )


# --- ORDER SUMMARY & EXECUTION ---
@router.callback_query(F.data == "goto_order_summary")
async def render_order_summary(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    """Renders final calculation and order confirmation card."""
    await callback.answer()
    data = await state.get_data()
    await state.set_state(OrderForm.confirming_order)

    tariff_code = data.get("selected_tariff", "economy")
    tariff = await get_tariff_by_code(session, tariff_code)
    distance_km = data.get("distance_km", 5.0)
    duration_min = data.get("duration_min", 15)
    selected_options = data.get("selected_options", [])
    promo_code_str = data.get("promo_code")
    comment = data.get("comment")

    promo = None
    if promo_code_str:
        promo = await get_promo_code(session, promo_code_str)

    pricing = calculate_order_price(
        tariff=tariff,
        distance_km=distance_km,
        duration_min=duration_min,
        selected_options=selected_options,
        promo=promo,
    )

    payment_names = {
        "cash": "💵 Наличными",
        "card": "💳 Банковской картой",
        "sbp": "📱 СБП / QR",
        "stars": "⭐️ Telegram Stars",
    }

    options_names = [OPTIONS_PRICING[k]["name"] for k in selected_options if k in OPTIONS_PRICING]
    options_str = ", ".join(options_names) if options_names else "Нет"

    summary = (
        f"📋 <b>ИТОГОВЫЙ РАСЧЕТ ПОЕЗДКИ</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📍 <b>Откуда:</b> {data.get('pickup_address')}\n"
        f"🏁 <b>Куда:</b> {data.get('dropoff_address')}\n"
        f"🚖 <b>Тариф:</b> {tariff.icon} {tariff.name}\n"
        f"📏 <b>Дистанция:</b> ~{distance_km} км (~{duration_min} мин)\n"
        f"✨ <b>Пожелания:</b> {options_str}\n"
        f"💳 <b>Оплата:</b> {payment_names.get(data.get('payment_method'), 'Наличными')}\n"
    )

    if comment:
        summary += f"📝 <b>Комментарий:</b> {comment}\n"

    if pricing["discount"] > 0:
        summary += f"🎟 <b>Скидка по промокоду:</b> -{int(pricing['discount'])} ₽\n"

    summary += (
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>ИТОГО К ОПЛАТЕ: {int(pricing['final_price'])} ₽</b>\n"
    )

    await callback.message.edit_text(
        text=summary,
        reply_markup=get_order_confirmation_keyboard(has_promo=bool(promo_code_str)),
        parse_mode="HTML",
    )


# --- PROMO & COMMENT IN ORDER ---
@router.callback_query(F.data == "enter_promo_for_order")
async def prompt_promo_code(callback: CallbackQuery, state: FSMContext):
    """Prompts user to enter promo code in order state."""
    await callback.answer()
    await state.set_state(OrderForm.entering_promo)
    await callback.message.answer(
        "🎟 Введите промокод (например: <code>START10</code>, <code>TAXI2026</code>, <code>BONUS150</code>, <code>VIP50</code>):",
        parse_mode="HTML",
    )


@router.message(OrderForm.entering_promo, F.text)
async def process_order_promo(message: Message, state: FSMContext, session: AsyncSession):
    """Validates and applies promo code."""
    code = message.text.strip().upper()
    promo = await get_promo_code(session, code)

    if not promo:
        await message.answer(f"❌ Промокод «{code}» не найден или не активен.")
    else:
        await state.update_data(promo_code=code)
        discount_desc = f"{promo.discount_percent}%" if promo.discount_percent > 0 else f"{int(promo.discount_fixed)} ₽"
        await message.answer(f"✅ Промокод «{code}» успешно применен! Скидка: <b>{discount_desc}</b>", parse_mode="HTML")

    # Return to order summary
    data = await state.get_data()
    tariff = await get_tariff_by_code(session, data.get("selected_tariff", "economy"))
    pricing = calculate_order_price(
        tariff=tariff,
        distance_km=data.get("distance_km", 5.0),
        duration_min=data.get("duration_min", 15),
        selected_options=data.get("selected_options", []),
        promo=promo,
    )
    await state.set_state(OrderForm.confirming_order)
    
    await message.answer(
        f"💰 Новая стоимость с учетом скидки: <b>{int(pricing['final_price'])} ₽</b>",
        reply_markup=get_order_confirmation_keyboard(has_promo=bool(promo)),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "add_order_comment")
async def prompt_order_comment(callback: CallbackQuery, state: FSMContext):
    """Prompts for driver comment."""
    await callback.answer()
    await callback.message.answer("📝 Напишите комментарий для водителя (например: <i>«Подъезд 3, шлагбаум открыт»</i>):")


@router.callback_query(F.data == "cancel_order_flow")
async def cancel_order_flow(callback: CallbackQuery, state: FSMContext):
    """Cancels current order draft."""
    await state.clear()
    await callback.answer("Оформление отменено.")
    await callback.message.edit_text("❌ Оформление заказа отменено.")


# --- ORDER EXECUTION ---
@router.callback_query(F.data == "execute_order")
async def on_execute_order(callback: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    """Finalizes and creates the order in database, launching driver search."""
    await callback.answer()
    data = await state.get_data()
    await state.clear()

    order = await create_new_order(
        session=session,
        user=db_user,
        pickup_address=data.get("pickup_address", "Точка А"),
        dropoff_address=data.get("dropoff_address", "Точка Б"),
        tariff_code=data.get("selected_tariff", "economy"),
        pickup_coords=(data.get("pickup_lat"), data.get("pickup_lon")),
        dropoff_coords=(data.get("dropoff_lat"), data.get("dropoff_lon")),
        options=data.get("selected_options", []),
        comment=data.get("comment"),
        payment_method=data.get("payment_method", "cash"),
        promo_code_str=data.get("promo_code"),
    )

    created_card = (
        f"🚀 <b>Заказ #{order.order_number} создан!</b>\n\n"
        f"📍 <b>Откуда:</b> {order.pickup_address}\n"
        f"🏁 <b>Куда:</b> {order.dropoff_address}\n"
        f"🚖 <b>Тариф:</b> {order.tariff_code.capitalize()}\n"
        f"💰 <b>Стоимость:</b> {int(order.final_price)} ₽\n\n"
        f"🔍 <i>Ищем ближайшего водителя рядом с вами...</i>"
    )

    await callback.message.edit_text(
        text=created_card,
        reply_markup=get_active_order_keyboard(order.id, order.status),
        parse_mode="HTML",
    )


# --- ACTIVE ORDER CONTROLS ---
@router.callback_query(F.data.startswith("refresh_order:"))
async def on_refresh_order(callback: CallbackQuery, session: AsyncSession):
    """Refreshes active order card."""
    order_id = int(callback.data.split(":")[1])
    stmt = select(Order).where(Order.id == order_id)
    res = await session.execute(stmt)
    order = res.scalar_one_or_none()

    if not order:
        await callback.answer("Заказ не найден.")
        return

    status_labels = {
        OrderStatus.CREATED.value: "🔍 Поиск водителя",
        OrderStatus.ACCEPTED.value: "🚘 Водитель назначен и едет к вам",
        OrderStatus.ARRIVED.value: "📍 Водитель на месте встречи",
        OrderStatus.IN_PROGRESS.value: "🛣 Поездка выполняется",
        OrderStatus.COMPLETED.value: "🏁 Завершена",
        OrderStatus.CANCELLED.value: "❌ Отменена",
    }

    card = (
        f"🚖 <b>Заказ #{order.order_number}</b>\n"
        f"<b>Статус:</b> {status_labels.get(order.status, order.status)}\n\n"
        f"📍 <b>Маршрут:</b> {order.pickup_address} ➡️ {order.dropoff_address}\n"
        f"💰 <b>Стоимость:</b> {int(order.final_price)} ₽\n"
    )

    if order.driver_name:
        card += (
            f"\n👤 <b>Водитель:</b> {order.driver_name} (⭐️ {order.driver_rating})\n"
            f"🚘 <b>Автомобиль:</b> {order.driver_car}\n"
            f"🔢 <b>Госномер:</b> <code>{order.driver_plate}</code>\n"
            f"📞 <b>Телефон:</b> {order.driver_phone}\n"
        )

    await callback.message.edit_text(
        text=card,
        reply_markup=get_active_order_keyboard(order.id, order.status),
        parse_mode="HTML",
    )
    await callback.answer("Статус обновлен!")


@router.callback_query(F.data.startswith("call_driver:"))
async def on_call_driver(callback: CallbackQuery, session: AsyncSession):
    """Shows driver phone contact."""
    order_id = int(callback.data.split(":")[1])
    stmt = select(Order).where(Order.id == order_id)
    res = await session.execute(stmt)
    order = res.scalar_one_or_none()

    if order and order.driver_phone:
        await callback.answer(f"Телефон водителя: {order.driver_phone}", show_alert=True)
    else:
        await callback.answer("Водитель еще не назначен.", show_alert=True)


@router.callback_query(F.data.startswith("cancel_trip:"))
async def on_cancel_trip(callback: CallbackQuery, session: AsyncSession):
    """Cancels active order."""
    order_id = int(callback.data.split(":")[1])
    order = await update_order_status(session, order_id, OrderStatus.CANCELLED)

    await callback.answer("Поездка отменена.")
    await callback.message.edit_text(
        f"❌ <b>Поездка #{order.order_number if order else ''} отменена.</b>\n"
        f"Будем рады видеть вас снова!",
        parse_mode="HTML",
    )


# --- RATING & FEEDBACK ---
@router.callback_query(F.data.startswith("rate_order:"))
async def on_rate_order(callback: CallbackQuery, session: AsyncSession):
    """Processes passenger rating."""
    parts = callback.data.split(":")
    order_id = int(parts[1])
    stars = int(parts[2])

    stmt = select(Order).where(Order.id == order_id)
    res = await session.execute(stmt)
    order = res.scalar_one_or_none()

    if order:
        order.passenger_rating = stars
        await session.commit()

    if stars > 0:
        await callback.answer(f"Спасибо за оценку {stars} ⭐️!", show_alert=True)
        await callback.message.edit_text(f"🌟 Спасибо за вашу оценку ({stars} ⭐️)! Мы делаем наш сервис лучше для вас.")
    else:
        await callback.answer("Оценка пропущена.")
        await callback.message.edit_text("Спасибо за поездку! Удачного дня!")
