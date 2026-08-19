import logging
import uuid
from typing import Optional
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.repositories.orders import OrdersRepository
from app.database.repositories.users import UsersRepository
from app.database.repositories.notifications import NotificationsRepository
from app.services.localization import i18n
from app.bot.keyboards.taxi import get_driver_accepted_inline_keyboard

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, session: AsyncSession, bot: Optional[Bot] = None):
        self.session = session
        self.bot = bot
        self.orders_repo = OrdersRepository(session)
        self.users_repo = UsersRepository(session)
        self.notifications_repo = NotificationsRepository(session)

    async def notify_order_status(
        self,
        order_id: uuid.UUID,
        status: str,
        bot: Optional[Bot] = None
    ) -> bool:
        """
        Send localized status change notification to client via Telegram.
        Guarantees deduplication using order_notifications table.
        """
        tg_bot = bot or self.bot
        if not tg_bot:
            logger.warning("NotificationService: Bot instance is not provided.")
            return False

        # 1. Deduplication check in DB
        if await self.notifications_repo.is_notification_sent(order_id, status):
            logger.info(f"Notification for order {order_id} with status '{status}' already sent.")
            return False

        # 2. Retrieve order
        order = await self.orders_repo.get_by_id(order_id)
        if not order:
            logger.warning(f"Notification: Order {order_id} not found.")
            return False

        # 3. Retrieve client
        client = await self.users_repo.get_by_id(order.client_id)
        if not client:
            logger.warning(f"Notification: Client {order.client_id} not found.")
            return False

        # 4. Determine language and format text
        lang = client.language or "ru"
        text_msg = ""
        reply_markup = None

        driver_name = order.driver_name or "Водитель"
        driver_phone = order.driver_phone or "Не указан"
        car_model = order.car_model or "Автомобиль"
        car_color = order.car_color or ""
        car_number = order.car_number or "—"
        pickup_address = order.pickup_address or "Указанная точка"

        if status == "accepted":
            text_msg = i18n.get(
                "notification_order_accepted",
                lang=lang,
                driver_name=driver_name,
                driver_phone=driver_phone,
                car_model=car_model,
                car_color=car_color,
                car_number=car_number,
                pickup_address=pickup_address
            )
            reply_markup = get_driver_accepted_inline_keyboard(
                driver_phone=driver_phone,
                lang=lang
            )
        elif status == "driver_arrived":
            text_msg = i18n.get(
                "notification_driver_arrived",
                lang=lang,
                pickup_address=pickup_address
            )
            reply_markup = get_driver_accepted_inline_keyboard(
                driver_phone=driver_phone,
                lang=lang
            )
        elif status == "completed":
            text_msg = i18n.get("notification_order_completed", lang=lang)
        elif status == "cancelled":
            text_msg = i18n.get("notification_order_cancelled", lang=lang)
        else:
            logger.info(f"No specific notification template for status: {status}")
            return False

        # 5. Send message via Telegram Bot API
        try:
            await tg_bot.send_message(
                chat_id=client.telegram_id,
                text=text_msg,
                reply_markup=reply_markup
            )
            logger.info(f"Telegram notification '{status}' sent to user {client.telegram_id} for order {order_id}.")
        except Exception as e:
            logger.error(f"Failed to send Telegram notification to {client.telegram_id}: {e}")
            return False

        # 6. Record notification in database
        await self.notifications_repo.record_notification(
            order_id=order_id,
            client_id=client.id,
            status=status
        )
        await self.session.commit()
        return True
