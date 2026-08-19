import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy import BigInteger, String, Float, Integer, DateTime, ForeignKey, Index, Text, text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    client_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    driver_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("drivers.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    
    # Coordinates (SRID 4326 standard: lat/lon)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Statuses: searching, accepted, driver_arrived, completed, cancelled
    status: Mapped[str] = mapped_column(
        String(32),
        default="searching",
        nullable=False,
        index=True
    )
    # active: 1 for active order, 0 for finished/cancelled
    active: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        index=True
    )

    # Snapshots to preserve history if user/driver profile changes
    client_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    client_phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    driver_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    driver_phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    car_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    car_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    car_color: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pickup_address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    client = relationship("User", back_populates="orders")
    driver = relationship("Driver", back_populates="orders")
    status_history = relationship("OrderStatusHistory", back_populates="order", cascade="all, delete-orphan")
    notifications = relationship("OrderNotification", back_populates="order", cascade="all, delete-orphan")

    __table_args__ = (
        Index(
            "one_active_order_per_client",
            "client_id",
            unique=True,
            postgresql_where=text("active = 1")
        ),
        Index(
            "one_active_order_per_driver",
            "driver_id",
            unique=True,
            postgresql_where=text("active = 1 AND driver_id IS NOT NULL")
        ),
    )

    def __repr__(self) -> str:
        return f"<Order id={self.id} client_id={self.client_id} status={self.status} active={self.active}>"
