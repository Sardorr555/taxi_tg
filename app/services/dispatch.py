import logging
import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database.repositories.orders import OrdersRepository
from app.database.repositories.drivers import DriversRepository

logger = logging.getLogger(__name__)


class DispatchService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.orders_repo = OrdersRepository(session)
        self.drivers_repo = DriversRepository(session)

    async def dispatch_order(self, order_id: uuid.UUID) -> List[Dict[str, Any]]:
        """
        1. Retrieve order coordinates.
        2. Find suitable online drivers within radius in PostgreSQL.
        3. Prepare candidates for dispatching.
        """
        order = await self.orders_repo.get_by_id(order_id)
        if not order:
            logger.warning(f"Dispatch: Order {order_id} not found.")
            return []

        if order.status != "searching" or order.active != 1:
            logger.info(f"Dispatch: Order {order_id} is no longer searching (status={order.status}).")
            return []

        # Query nearby online drivers
        nearby_drivers = await self.drivers_repo.find_nearby_available_drivers(
            latitude=order.latitude,
            longitude=order.longitude,
            radius_meters=settings.driver_search_radius_meters,
            location_timeout_seconds=settings.DRIVER_LOCATION_TIMEOUT
        )

        candidates = []
        for driver, distance in nearby_drivers:
            candidates.append({
                "driver_id": str(driver.id),
                "name": driver.name,
                "phone": driver.phone,
                "distance_meters": round(distance, 1)
            })

        logger.info(
            f"Dispatch: Order {order_id} found {len(candidates)} nearby drivers within "
            f"{settings.DRIVER_SEARCH_RADIUS_KM}km."
        )

        return candidates
