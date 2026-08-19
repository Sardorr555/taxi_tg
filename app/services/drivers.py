import uuid
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.driver import Driver
from app.database.repositories.drivers import DriversRepository
from app.utils.geo import validate_coordinates


class DriversService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DriversRepository(session)

    async def get_driver(self, driver_id: uuid.UUID) -> Optional[Driver]:
        return await self.repo.get_by_id(driver_id)

    async def create_driver(
        self,
        name: str,
        phone: str,
        user_id: Optional[int] = None,
        status: str = "offline",
        is_online: bool = False
    ) -> Driver:
        driver = await self.repo.create_driver(
            name=name,
            phone=phone,
            user_id=user_id,
            status=status,
            is_online=is_online
        )
        await self.session.commit()
        return driver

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
