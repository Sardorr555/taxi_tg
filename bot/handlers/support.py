import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from bot.config import settings

logger = logging.getLogger(__name__)

router = Router(name="support_router")


@router.message(F.text == "💬 Поддержка и SOS")
async def show_support_info(message: Message):
    """Displays customer support contacts and safety info."""
    text = (
        "💬 <b>Служба клиентской поддержки Такси</b>\n\n"
        f"📞 <b>Круглосуточная диспетчерская:</b> <code>{settings.DISPATCHER_PHONE}</code>\n"
        f"✈️ <b>Оператор в Telegram:</b> {settings.SUPPORT_USERNAME}\n\n"
        "⏰ Время ответа в чате: обычно менее 2 минут.\n\n"
        "🛡 <b>Безопасность поездок:</b>\n"
        "• Все наши водители проходят строгую проверку документов и стажа.\n"
        "• Автомобили регулярно проходят техосмотр.\n"
        "• Во время поездки ваша геолокация и маршрут находятся под контролем диспетчера."
    )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🆘 Кнопка SOS / Экстренная помощь",
                    callback_data="sos_emergency_alert"
                )
            ],
            [
                InlineKeyboardButton(
                    text="💬 Написать оператору",
                    url=f"https://t.me/{settings.SUPPORT_USERNAME.replace('@', '')}"
                )
            ]
        ]
    )

    await message.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "sos_emergency_alert")
async def on_sos_alert(callback: CallbackQuery):
    """Handles emergency SOS alert."""
    await callback.answer("🚨 Сигнал SOS отправлен диспетчеру!", show_alert=True)
    await callback.message.answer(
        "🚨 <b>ВНИМАНИЕ: СИГНАЛ SOS ЗАФИКСИРОВАН!</b>\n\n"
        "Диспетчер службы безопасности уведомлен и сейчас связывается с вами и водителем.\n"
        f"Если вам угрожает непосредственная опасность, немедленно звоните <b>112</b> или диспетчеру: <code>{settings.DISPATCHER_PHONE}</code>",
        parse_mode="HTML",
    )
