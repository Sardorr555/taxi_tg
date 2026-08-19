import logging
from typing import Optional
from aiogram import Router, F, types
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.user import User
from app.services.orders import OrdersService
from app.services.localization import i18n
from app.bot.keyboards.taxi import (
    get_location_keyboard,
    get_cancel_order_inline_keyboard,
)
from app.bot.keyboards.registration import get_contact_keyboard
from app.bot.keyboards.menu import get_main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="taxi")


@router.message(Command("taxi"))
@router.message(F.text.in_([
    "🚕 Вызвать такси",
    "🚕 Такси чақириш",
    "Вызвать такси",
    "Такси чақириш"
]))
async def handle_order_taxi_request(
    message: types.Message,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang

    # Ensure user has completed phone registration
    if not user or not user.phone:
        prompt_text = i18n.get("request_contact_prompt", lang=current_lang)
        keyboard = get_contact_keyboard(lang=current_lang)
        await message.answer(prompt_text, reply_markup=keyboard)
        return

    orders_service = OrdersService(session)
    active_order = await orders_service.get_active_order_for_telegram_id(message.from_user.id)

    if active_order:
        status_text = i18n.get_status_text(active_order.status, lang=current_lang)
        addr_text = active_order.pickup_address or f"{active_order.latitude:.5f}, {active_order.longitude:.5f}"
        msg_text = i18n.get("active_order_exists", lang=current_lang, status_text=status_text, pickup_address=addr_text)
        keyboard = get_cancel_order_inline_keyboard(lang=current_lang)
        await message.answer(msg_text, reply_markup=keyboard)
        return

    # Prompt user for geolocation
    loc_prompt = i18n.get("request_location_prompt", lang=current_lang)
    loc_keyboard = get_location_keyboard(lang=current_lang)
    await message.answer(loc_prompt, reply_markup=loc_keyboard)


@router.callback_query(F.data == "order_taxi_now")
async def handle_order_taxi_now_callback(
    callback: types.CallbackQuery,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    await callback.answer()

    orders_service = OrdersService(session)
    active_order = await orders_service.get_active_order_for_telegram_id(callback.from_user.id)

    if active_order:
        status_text = i18n.get_status_text(active_order.status, lang=current_lang)
        addr_text = active_order.pickup_address or f"{active_order.latitude:.5f}, {active_order.longitude:.5f}"
        msg_text = i18n.get("active_order_exists", lang=current_lang, status_text=status_text, pickup_address=addr_text)
        keyboard = get_cancel_order_inline_keyboard(lang=current_lang)
        await callback.message.answer(msg_text, reply_markup=keyboard)
        return

    loc_prompt = i18n.get("request_location_prompt", lang=current_lang)
    loc_keyboard = get_location_keyboard(lang=current_lang)
    await callback.message.answer(loc_prompt, reply_markup=loc_keyboard)


@router.message(F.location)
async def handle_client_location(
    message: types.Message,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    location = message.location

    if not location:
        return

    latitude = location.latitude
    longitude = location.longitude

    orders_service = OrdersService(session)
    success, code, order = await orders_service.create_order(
        telegram_id=message.from_user.id,
        latitude=latitude,
        longitude=longitude
    )

    if not success:
        if code == "ACTIVE_ORDER_EXISTS":
            status_text = i18n.get_status_text(order.status, lang=current_lang)
            addr_text = order.pickup_address or f"{order.latitude:.5f}, {order.longitude:.5f}"
            msg_text = i18n.get("active_order_exists", lang=current_lang, status_text=status_text, pickup_address=addr_text)
            keyboard = get_cancel_order_inline_keyboard(lang=current_lang)
            await message.answer(msg_text, reply_markup=keyboard)
        elif code == "INVALID_COORDINATES":
            err_text = i18n.get("invalid_location_error", lang=current_lang)
            await message.answer(err_text)
        elif code == "USER_NOT_FOUND":
            prompt_text = i18n.get("request_contact_prompt", lang=current_lang)
            keyboard = get_contact_keyboard(lang=current_lang)
            await message.answer(prompt_text, reply_markup=keyboard)
        else:
            err_text = i18n.get("general_error", lang=current_lang)
            await message.answer(err_text)
        return

    # Order successfully created -> show searching message + cancel button + reset reply keyboard to menu
    addr_str = order.pickup_address or f"{latitude:.5f}, {longitude:.5f}"
    search_msg = i18n.get("order_searching", lang=current_lang, pickup_address=addr_str)
    cancel_inline = get_cancel_order_inline_keyboard(lang=current_lang)
    menu_keyboard = get_main_menu_keyboard(lang=current_lang)

    # First send searching prompt with inline cancel button
    await message.answer(
        search_msg,
        reply_markup=cancel_inline
    )
    # Then ensure main menu reply buttons are restored
    await message.answer(
        i18n.get("main_menu_title", lang=current_lang),
        reply_markup=menu_keyboard
    )


@router.callback_query(F.data == "cancel_active_order")
async def handle_cancel_order_callback(
    callback: types.CallbackQuery,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    orders_service = OrdersService(session)

    success, code, order = await orders_service.cancel_client_order(callback.from_user.id)
    await callback.answer()

    if success:
        success_text = i18n.get("order_cancel_success", lang=current_lang)
        menu_keyboard = get_main_menu_keyboard(lang=current_lang)
        try:
            await callback.message.edit_text(success_text)
        except Exception:
            await callback.message.answer(success_text, reply_markup=menu_keyboard)
    else:
        if code == "NO_ACTIVE_ORDER":
            msg_text = i18n.get("no_active_order", lang=current_lang)
        else:
            status_text = i18n.get_status_text(order.status if order else "unknown", lang=current_lang)
            msg_text = i18n.get("order_cancel_failed", lang=current_lang, status_text=status_text)
        await callback.message.answer(msg_text)


@router.message(F.text.in_([
    "❌ Отменить заказ",
    "❌ Буюртмани бекор қилиш",
    "Отменить заказ",
    "Буюртмани бекор қилиш"
]))
async def handle_cancel_order_message(
    message: types.Message,
    session: AsyncSession,
    user: Optional[User],
    lang: str
) -> None:
    current_lang = user.language if user else lang
    orders_service = OrdersService(session)

    success, code, order = await orders_service.cancel_client_order(message.from_user.id)
    if success:
        success_text = i18n.get("order_cancel_success", lang=current_lang)
        menu_keyboard = get_main_menu_keyboard(lang=current_lang)
        await message.answer(success_text, reply_markup=menu_keyboard)
    else:
        if code == "NO_ACTIVE_ORDER":
            msg_text = i18n.get("no_active_order", lang=current_lang)
        else:
            status_text = i18n.get_status_text(order.status if order else "unknown", lang=current_lang)
            msg_text = i18n.get("order_cancel_failed", lang=current_lang, status_text=status_text)
        await message.answer(msg_text)
