import logging
import uuid
from typing import Optional, Tuple
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.order import Order
from app.database.repositories.orders import OrdersRepository
from app.database.repositories.users import UsersRepository
from app.services.dispatch import DispatchService
from app.services.notifications import NotificationService
from app.services.geocoding import GeocodingService
from app.utils.geo import validate_coordinates, make_geography_point

logger = logging.getLogger(__name__)


class OrdersService:
    def __init__(self, session: AsyncSession, bot: Optional[Bot] = None):
        self.session = session
        self.bot = bot
        self.orders_repo = OrdersRepository(session)
        self.users_repo = UsersRepository(session)
        self.dispatch_service = DispatchService(session)
        self.notification_service = NotificationService(session, bot=bot)

    async def get_active_order_for_telegram_id(self, telegram_id: int) -> Optional[Order]:
        user = await self.users_repo.get_by_telegram_id(telegram_id)
        if not user:
            return None
        return await self.orders_repo.get_active_order_for_client(user.id)

    async def create_order(
        self,
        telegram_id: int,
        latitude: float,
        longitude: float
    ) -> Tuple[bool, str, Optional[Order]]:
        """
        1. Validate coordinates.
        2. Check if user exists and already has active order.
        3. Reverse geocode coordinates to get address and user's current city.
        4. Create order with PostGIS Point and address snapshot.
        5. Commit transaction.
        6. Invoke dispatch_order.
        """
        if not validate_coordinates(latitude, longitude):
            return False, "INVALID_COORDINATES", None

        user = await self.users_repo.get_by_telegram_id(telegram_id)
        if not user:
            return False, "USER_NOT_FOUND", None

        # Check existing active order
        active_order = await self.orders_repo.get_active_order_for_client(user.id)
        if active_order:
            return False, "ACTIVE_ORDER_EXISTS", active_order

        # Reverse geocode to resolve address and city dynamically based on user location
        user_lang = user.language or "ru"
        pickup_address, city = await GeocodingService.reverse_geocode(
            latitude=latitude,
            longitude=longitude,
            lang=user_lang
        )

        client_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or "Клиент"
        client_phone = user.phone or "Не указан"

        order = await self.orders_repo.create_order(
            client_id=user.id,
            latitude=latitude,
            longitude=longitude,
            client_name=client_name,
            client_phone=client_phone,
            city=city,
            pickup_address=pickup_address
        )
        await self.session.commit()

        # Trigger dispatch
        try:
            await self.dispatch_service.dispatch_order(order.id)
        except Exception as e:
            logger.error(f"Error during order dispatch: {e}")

        return True, "CREATED", order

    async def cancel_client_order(
        self,
        telegram_id: int,
        reason: str = "Cancelled by client"
    ) -> Tuple[bool, str, Optional[Order]]:
        """
        Cancel active order for client with row locking.
        """
        user = await self.users_repo.get_by_telegram_id(telegram_id)
        if not user:
            return False, "USER_NOT_FOUND", None

        active_order = await self.orders_repo.get_active_order_for_client(user.id)
        if not active_order:
            return False, "NO_ACTIVE_ORDER", None

        success, code, order = await self.orders_repo.cancel_order(
            order_id=active_order.id,
            changed_by="client",
            reason=reason
        )
        if success:
            await self.session.commit()
        return success, code, order

    async def accept_order_by_driver(
        self,
        order_id: uuid.UUID,
        driver_id: uuid.UUID,
        driver_name: str,
        driver_phone: str,
        car_model: Optional[str] = None,
        car_number: Optional[str] = None,
        car_color: Optional[str] = None,
        bot: Optional[Bot] = None
    ) -> Tuple[bool, str, Optional[Order]]:
        """
        Driver accepts order atomically with FOR UPDATE row locking.
        """
        success, code, order = await self.orders_repo.accept_order(
            order_id=order_id,
            driver_id=driver_id,
            driver_name=driver_name,
            driver_phone=driver_phone,
            car_model=car_model,
            car_number=car_number,
            car_color=car_color
        )
        if not success:
            return False, code, order

        await self.session.commit()

        # Send notification to client
        tg_bot = bot or self.bot
        if tg_bot:
            await self.notification_service.notify_order_status(
                order_id=order_id,
                status="accepted",
                bot=tg_bot
            )

        return True, "ACCEPTED", order

    async def set_driver_arrived(
        self,
        order_id: uuid.UUID,
        bot: Optional[Bot] = None
    ) -> Tuple[bool, str, Optional[Order]]:
        """Update order status to driver_arrived."""
        success, code, order = await self.orders_repo.update_status(
            order_id=order_id,
            new_status="driver_arrived",
            changed_by="driver"
        )
        if not success:
            return False, code, order

        await self.session.commit()

        # Send notification to client
        tg_bot = bot or self.bot
        if tg_bot:
            await self.notification_service.notify_order_status(
                order_id=order_id,
                status="driver_arrived",
                bot=tg_bot
            )

        return True, "DRIVER_ARRIVED", order

    async def complete_order(
        self,
        order_id: uuid.UUID,
        bot: Optional[Bot] = None
    ) -> Tuple[bool, str, Optional[Order]]:
        """Update order status to completed."""
        success, code, order = await self.orders_repo.update_status(
            order_id=order_id,
            new_status="completed",
            changed_by="driver"
        )
        if not success:
            return False, code, order

        await self.session.commit()

        # Send notification to client
        tg_bot = bot or self.bot
        if tg_bot:
            await self.notification_service.notify_order_status(
                order_id=order_id,
                status="completed",
                bot=tg_bot
            )

        return True, "COMPLETED", order
