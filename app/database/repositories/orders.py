import uuid
from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from app.database.models.order import Order
from app.database.models.order_status import OrderStatusHistory


class OrdersRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, order_id: uuid.UUID) -> Optional[Order]:
        stmt = select(Order).where(Order.id == order_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, order_id: uuid.UUID) -> Optional[Order]:
        stmt = select(Order).where(Order.id == order_id).with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_order_for_client(self, client_id: int) -> Optional[Order]:
        stmt = select(Order).where(
            Order.client_id == client_id,
            Order.active == 1
        ).limit(1)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_order_for_driver(self, driver_id: uuid.UUID) -> Optional[Order]:
        stmt = select(Order).where(
            Order.driver_id == driver_id,
            Order.active == 1
        ).limit(1)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_order(
        self,
        client_id: int,
        latitude: float,
        longitude: float,
        client_name: Optional[str] = None,
        client_phone: Optional[str] = None,
        city: Optional[str] = None,
        pickup_address: Optional[str] = None
    ) -> Order:
        order = Order(
            client_id=client_id,
            latitude=latitude,
            longitude=longitude,
            status="searching",
            active=1,
            client_name=client_name,
            client_phone=client_phone,
            city=city,
            pickup_address=pickup_address
        )
        self.session.add(order)
        await self.session.flush()

        # Add initial history
        history = OrderStatusHistory(
            order_id=order.id,
            old_status=None,
            new_status="searching",
            changed_by="client"
        )
        self.session.add(history)
        await self.session.flush()

        return order

    async def add_status_history(
        self,
        order_id: uuid.UUID,
        old_status: Optional[str],
        new_status: str,
        changed_by: str
    ) -> OrderStatusHistory:
        history = OrderStatusHistory(
            order_id=order_id,
            old_status=old_status,
            new_status=new_status,
            changed_by=changed_by
        )
        self.session.add(history)
        await self.session.flush()
        return history

    async def cancel_order(
        self,
        order_id: uuid.UUID,
        changed_by: str = "client",
        reason: str = "Cancelled by user"
    ) -> Tuple[bool, str, Optional[Order]]:
        """
        Atomically cancel order with FOR UPDATE row locking.
        Only orders in 'searching' or 'accepted' state can be cancelled.
        """
        order = await self.get_by_id_for_update(order_id)
        if not order:
            return False, "ORDER_NOT_FOUND", None

        if order.active == 0 or order.status in ("completed", "cancelled"):
            return False, f"ORDER_ALREADY_{order.status.upper()}", order

        old_status = order.status
        order.status = "cancelled"
        order.active = 0
        order.cancelled_at = func.now()
        order.cancel_reason = reason

        await self.add_status_history(
            order_id=order.id,
            old_status=old_status,
            new_status="cancelled",
            changed_by=changed_by
        )
        await self.session.flush()
        return True, "SUCCESS", order

    async def accept_order(
        self,
        order_id: uuid.UUID,
        driver_id: uuid.UUID,
        driver_name: str,
        driver_phone: str,
        car_model: Optional[str] = None,
        car_number: Optional[str] = None,
        car_color: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Order]]:
        """
        Atomically accept order with FOR UPDATE row locking to prevent race condition.
        """
        order = await self.get_by_id_for_update(order_id)
        if not order:
            return False, "ORDER_NOT_FOUND", None

        if order.status != "searching" or order.active != 1:
            return False, "ORDER_ALREADY_TAKEN", order

        old_status = order.status
        order.driver_id = driver_id
        order.driver_name = driver_name
        order.driver_phone = driver_phone
        order.car_model = car_model
        order.car_number = car_number
        order.car_color = car_color
        order.status = "accepted"
        order.active = 1
        order.accepted_at = func.now()

        await self.add_status_history(
            order_id=order.id,
            old_status=old_status,
            new_status="accepted",
            changed_by="driver"
        )
        await self.session.flush()
        return True, "SUCCESS", order

    async def update_status(
        self,
        order_id: uuid.UUID,
        new_status: str,
        changed_by: str = "driver"
    ) -> Tuple[bool, str, Optional[Order]]:
        """
        Update order status (e.g. driver_arrived, completed) with row locking.
        """
        order = await self.get_by_id_for_update(order_id)
        if not order:
            return False, "ORDER_NOT_FOUND", None

        if order.active == 0 and new_status not in ("completed", "cancelled"):
            return False, "ORDER_INACTIVE", order

        old_status = order.status
        order.status = new_status
        if new_status == "driver_arrived":
            order.arrived_at = func.now()
        elif new_status == "completed":
            order.completed_at = func.now()
            order.active = 0
        elif new_status == "cancelled":
            order.cancelled_at = func.now()
            order.active = 0

        await self.add_status_history(
            order_id=order.id,
            old_status=old_status,
            new_status=new_status,
            changed_by=changed_by
        )
        await self.session.flush()
        return True, "SUCCESS", order
