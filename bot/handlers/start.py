import json
import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ContentType
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database.models import User, OrderStatus
from bot.keyboards.reply import get_main_reply_keyboard
from bot.keyboards.inline import get_welcome_inline_keyboard, get_active_order_keyboard
from bot.services.order_service import create_new_order, get_active_order_for_user

logger = logging.getLogger(__name__)

router = Router(name="start_router")


@router.message(CommandStart())
async def cmd_start(message: Message, db_user: User, session: AsyncSession, state: FSMContext):
    """Handles /start command, registers/greets the user, and presents the main menu."""
    await state.clear()

    active_order = await get_active_order_for_user(session, db_user.id)
    
    welcome_text = (
        f"👋 <b>Добро пожаловать в службу такси, {db_user.full_name}!</b>\n\n"
        f"🚖 Быстрый и удобный заказ поездок по городу и пригороду.\n"
        f"🎁 На ваш бонусный счет начислено <b>{int(db_user.bonus_balance)} ₽</b> приветственных бонусов!\n\n"
        f"<b>Выберите удобный способ заказа:</b>\n"
        f"• Нажмите <b>«🚖 Открыть карту заказа»</b> для выбора маршрута на интерактивной карте.\n"
        f"• Или выберите <b>«⚡️ Быстрый заказ в чате»</b> для оформления прямо в диалоге."
    )

    await message.answer(
        text=welcome_text,
        reply_markup=get_main_reply_keyboard(),
        parse_mode="HTML",
    )
    
    await message.answer(
        text="👇 Нажмите кнопку ниже, чтобы открыть интерактивную карту:",
        reply_markup=get_welcome_inline_keyboard(),
    )

    if active_order:
        status_names = {
            OrderStatus.CREATED.value: "🔍 Поиск водителя",
            OrderStatus.ACCEPTED.value: "🚘 Водитель назначен и едет к вам",
            OrderStatus.ARRIVED.value: "📍 Водитель ожидает вас",
            OrderStatus.IN_PROGRESS.value: "🛣 В пути",
        }
        await message.answer(
            text=(
                f"⚠️ <b>У вас есть активная поездка #{active_order.order_number}!</b>\n\n"
                f"<b>Статус:</b> {status_names.get(active_order.status, active_order.status)}\n"
                f"<b>Маршрут:</b> {active_order.pickup_address} ➡️ {active_order.dropoff_address}\n"
                f"<b>Стоимость:</b> {int(active_order.final_price)} ₽"
            ),
            reply_markup=get_active_order_keyboard(active_order.id, active_order.status),
            parse_mode="HTML",
        )


@router.message(F.text == "🔙 Главное меню")
async def back_to_main_menu(message: Message, state: FSMContext):
    """Returns user to main menu."""
    await state.clear()
    await message.answer(
        "🚕 Главное меню. Чем можем помочь?",
        reply_markup=get_main_reply_keyboard(),
    )


@router.message(F.web_app_data)
async def handle_webapp_data(message: Message, db_user: User, session: AsyncSession, state: FSMContext):
    """Processes order submitted from Telegram Mini App (Leaflet Map WebApp)."""
    try:
        raw_data = message.web_app_data.data
        data = json.loads(raw_data)
        logger.info(f"Received WebApp order from user {db_user.telegram_id}: {data}")

        pickup_addr = data.get("pickup_address", "Точка посадки")
        dropoff_addr = data.get("dropoff_address", "Точка высадки")
        tariff_code = data.get("tariff", "economy")
        options = data.get("options", [])
        comment = data.get("comment", "")
        payment = data.get("payment_method", "cash")
        promo_code = data.get("promo_code", None)

        p_lat = data.get("pickup_lat")
        p_lon = data.get("pickup_lon")
        d_lat = data.get("dropoff_lat")
        d_lon = data.get("dropoff_lon")

        pickup_coords = (p_lat, p_lon) if p_lat and p_lon else None
        dropoff_coords = (d_lat, d_lon) if d_lat and d_lon else None

        # Create Order in DB
        order = await create_new_order(
            session=session,
            user=db_user,
            pickup_address=pickup_addr,
            dropoff_address=dropoff_addr,
            tariff_code=tariff_code,
            pickup_coords=pickup_coords,
            dropoff_coords=dropoff_coords,
            options=options,
            comment=comment,
            payment_method=payment,
            promo_code_str=promo_code,
        )

        payment_names = {
            "cash": "💵 Наличными",
            "card": "💳 Картой",
            "sbp": "📱 СБП / QR",
            "stars": "⭐️ Telegram Stars",
        }

        order_card = (
            f"✅ <b>Заказ #{order.order_number} успешно оформлен!</b>\n\n"
            f"📍 <b>Откуда:</b> {order.pickup_address}\n"
            f"🏁 <b>Куда:</b> {order.dropoff_address}\n"
            f"📏 <b>Расстояние:</b> ~{order.distance_km} км (~{order.duration_min} мин)\n"
            f"🚖 <b>Тариф:</b> {order.tariff_code.capitalize()}\n"
            f"💳 <b>Оплата:</b> {payment_names.get(order.payment_method, order.payment_method)}\n"
        )
        if order.discount_amount > 0:
            order_card += f"🎟 <b>Скидка:</b> -{int(order.discount_amount)} ₽\n"
        if order.comment:
            order_card += f"📝 <b>Комментарий:</b> {order.comment}\n"

        order_card += (
            f"\n💰 <b>Итого к оплате: {int(order.final_price)} ₽</b>\n\n"
            f"🔍 <i>Ищем ближайшего свободного водителя...</i>"
        )

        await message.answer(
            text=order_card,
            reply_markup=get_active_order_keyboard(order.id, order.status),
            parse_mode="HTML",
        )

    except Exception as e:
        logger.exception("Error handling WebApp data")
        await message.answer(
            f"❌ Произошла ошибка при обработке заказа: {e}. Попробуйте еще раз или оформите заказ в чате.",
            reply_markup=get_main_reply_keyboard(),
        )


@router.callback_query(F.data == "faq_help")
async def callback_faq(callback: CallbackQuery):
    """Shows How it Works guide."""
    await callback.answer()
    faq_text = (
        "📖 <b>Как пользоваться ботом:</b>\n\n"
        "1️⃣ <b>Карта (Web App):</b> Откройте карту, укажите точку А и Б, выберите тариф и нажмите «Заказать».\n"
        "2️⃣ <b>Заказ в чате:</b> Отправьте адрес или геолокацию текстом/кнопкой прямо в бота.\n"
        "3️⃣ <b>Поиск машины:</b> Бот подберет ближайшего водителя и пришлет марку, госномер и время подачи.\n"
        "4️⃣ <b>Бонусы:</b> Получайте 3% кешбэк бонусами за каждую поездку и применяйте промокоды!"
    )
    await callback.message.answer(faq_text, parse_mode="HTML")
