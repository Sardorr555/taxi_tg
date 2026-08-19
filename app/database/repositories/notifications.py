import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.database.models.notification import OrderNotification


class NotificationsRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def is_notification_sent(self, order_id: uuid.UUID, status: str) -> bool:
        stmt = select(OrderNotification).where(
            OrderNotification.order_id == order_id,
            OrderNotification.status == status
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def record_notification(
        self,
        order_id: uuid.UUID,
        client_id: int,
        status: str
    ) -> Optional[OrderNotification]:
        notification = OrderNotification(
            order_id=order_id,
            client_id=client_id,
            status=status
        )
        try:
            self.session.add(notification)
            await self.session.flush()
            return notification
        except IntegrityError:
            # Already exists due to UNIQUE(order_id, status)
            await self.session.rollback()
            return None
