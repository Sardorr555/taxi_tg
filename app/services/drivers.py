import uuid
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.driver import Driver
from app.database.models.order import Order
from app.database.repositories.drivers import DriversRepository
from app.database.repositories.orders import OrdersRepository
from app.utils.geo import validate_coordinates


class DriversService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DriversRepository(session)
        self.orders_repo = OrdersRepository(session)

    async def get_driver(self, driver_id: uuid.UUID) -> Optional[Driver]:
        return await self.repo.get_by_id(driver_id)

    async def get_driver_by_phone(self, phone: str) -> Optional[Driver]:
        return await self.repo.get_by_phone(phone)

    async def get_driver_by_telegram(self, telegram_username: str) -> Optional[Driver]:
        return await self.repo.get_by_telegram(telegram_username)

    async def register_driver(
        self,
        name: str,
        phone: str,
        car_model: Optional[str] = None,
        car_number: Optional[str] = None,
        car_color: Optional[str] = None,
        telegram_username: Optional[str] = None,
        user_id: Optional[int] = None
    ) -> Driver:
        driver = await self.repo.create_or_register_driver(
            name=name,
            phone=phone,
            car_model=car_model,
            car_number=car_number,
            car_color=car_color,
            telegram_username=telegram_username,
            user_id=user_id,
            status="offline",
            is_online=False
        )
        await self.session.commit()
        return driver

    async def login_driver(self, query: str) -> Optional[Driver]:
        """Login driver by phone number or telegram username."""
        clean = query.strip()
        # 1. Direct phone lookup
        driver = await self.repo.get_by_phone(clean)
        # 2. Normalized phone lookup
        if not driver:
            digits_only = "".join(c for c in clean if c.isdigit())
            if digits_only:
                driver = await self.repo.get_by_phone(digits_only)
                if not driver:
                    driver = await self.repo.get_by_phone(f"+{digits_only}")
        # 3. Telegram username lookup
        if not driver:
            driver = await self.repo.get_by_telegram(clean)
        return driver

    async def get_active_order_for_driver(self, driver_id: uuid.UUID) -> Optional[Order]:
        return await self.orders_repo.get_active_order_for_driver(driver_id)

    async def update_location(
        self,
        driver_id: uuid.UUID,
        latitude: float,
        longitude: float
    ) -> Optional[Driver]:
        if not validate_coordinates(latitude, longitude):
            raise ValueError(f"Invalid coordinates: lat={latitude}, lon={longitude}")

        driver = await self.repo.update_location(
            driver_id=driver_id,
            latitude=latitude,
            longitude=longitude
        )
        if driver:
            await self.session.commit()
        return driver

    async def update_status(
        self,
        driver_id: uuid.UUID,
        status: str,
        is_online: bool
    ) -> Optional[Driver]:
        if status not in ("offline", "online", "busy"):
            raise ValueError(f"Invalid driver status: {status}")

        driver = await self.repo.update_status(
            driver_id=driver_id,
            status=status,
            is_online=is_online
        )
        if driver:
            await self.session.commit()
        return driver
