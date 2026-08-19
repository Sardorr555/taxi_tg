import uuid
from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, text
from app.database.models.driver import Driver


class DriversRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, driver_id: uuid.UUID) -> Optional[Driver]:
        stmt = select(Driver).where(Driver.id == driver_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_phone(self, phone: str) -> Optional[Driver]:
        clean_phone = phone.strip()
        stmt = select(Driver).where(Driver.phone == clean_phone)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_telegram(self, telegram_username: str) -> Optional[Driver]:
        clean_user = telegram_username.replace("@", "").strip()
        stmt = select(Driver).where(Driver.telegram_username.ilike(clean_user))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: int) -> Optional[Driver]:
        stmt = select(Driver).where(Driver.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_or_register_driver(
        self,
        name: str,
        phone: str,
        car_model: Optional[str] = None,
        car_number: Optional[str] = None,
        car_color: Optional[str] = None,
        telegram_username: Optional[str] = None,
        user_id: Optional[int] = None,
        status: str = "offline",
        is_online: bool = False
    ) -> Driver:
        clean_phone = phone.strip()
        clean_user = telegram_username.replace("@", "").strip() if telegram_username else None

        existing = await self.get_by_phone(clean_phone)
        if existing:
            existing.name = name
            existing.car_model = car_model or existing.car_model
            existing.car_number = car_number or existing.car_number
            existing.car_color = car_color or existing.car_color
            existing.telegram_username = clean_user or existing.telegram_username
            await self.session.flush()
            return existing

        driver = Driver(
            name=name,
            phone=clean_phone,
            car_model=car_model,
            car_number=car_number,
            car_color=car_color,
            telegram_username=clean_user,
            user_id=user_id,
            status=status,
            is_online=is_online
        )
        self.session.add(driver)
        await self.session.flush()
        return driver

    async def update_location(
        self,
        driver_id: uuid.UUID,
        latitude: float,
        longitude: float
    ) -> Optional[Driver]:
        driver = await self.get_by_id(driver_id)
        if driver:
            driver.current_latitude = latitude
            driver.current_longitude = longitude
            driver.location_updated_at = func.now()
            await self.session.flush()
        return driver

    async def update_status(
        self,
        driver_id: uuid.UUID,
        status: str,
        is_online: bool
    ) -> Optional[Driver]:
        driver = await self.get_by_id(driver_id)
        if driver:
            driver.status = status
            driver.is_online = is_online
            await self.session.flush()
        return driver

    async def find_nearby_available_drivers(
        self,
        latitude: float,
        longitude: float,
        radius_meters: float = 5000.0,
        location_timeout_seconds: int = 60
    ) -> List[Tuple[Driver, float]]:
        """
        Find online drivers within radius_meters using Great-Circle distance formula in PostgreSQL.
        Location must have been updated within location_timeout_seconds.
        Orders by distance in meters ascending.
        """
        distance_expr = (
            6371000.0 * func.acos(
                func.least(1.0, func.greatest(-1.0,
                    func.cos(func.radians(latitude)) * func.cos(func.radians(Driver.current_latitude)) *
                    func.cos(func.radians(Driver.current_longitude) - func.radians(longitude)) +
                    func.sin(func.radians(latitude)) * func.sin(func.radians(Driver.current_latitude))
                ))
            )
        ).label("distance_meters")

        timeout_interval = text(f"NOW() - INTERVAL '{int(location_timeout_seconds)} seconds'")

        stmt = (
            select(Driver, distance_expr)
            .where(
                Driver.is_online.is_(True),
                Driver.status == "online",
                Driver.current_latitude.is_not(None),
                Driver.current_longitude.is_not(None),
                Driver.location_updated_at >= timeout_interval,
                distance_expr <= radius_meters
            )
            .order_by(distance_expr.asc())
        )

        result = await self.session.execute(stmt)
        rows = result.all()
        return [(row[0], float(row[1])) for row in rows]
