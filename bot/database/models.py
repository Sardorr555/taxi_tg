import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class OrderStatus(str, enum.Enum):
    CREATED = "created"          # Поиск водителя
    ACCEPTED = "accepted"        # Водитель назначен и едет
    ARRIVED = "arrived"          # Водитель на месте
    IN_PROGRESS = "in_progress"  # Поездка началась
    COMPLETED = "completed"      # Завершена
    CANCELLED = "cancelled"      # Отменена


class PaymentMethod(str, enum.Enum):
    CASH = "cash"
    CARD = "card"
    SBP = "sbp"
    TELEGRAM_STARS = "stars"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    full_name: Mapped[str] = mapped_column(String(128), default="Пассажир")
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    bonus_balance: Mapped[float] = mapped_column(Float, default=100.0)  # Приветственный бонус 100₽
    rating: Mapped[float] = mapped_column(Float, default=5.0)
    total_rides: Mapped[int] = mapped_column(Integer, default=0)
    language: Mapped[str] = mapped_column(String(8), default="ru")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    favorites: Mapped[list["FavoriteAddress"]] = relationship("FavoriteAddress", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<User id={self.id} telegram_id={self.telegram_id} name={self.full_name}>"


class Tariff(Base):
    __tablename__ = "tariffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    icon: Mapped[str] = mapped_column(String(16), default="🚗")
    description: Mapped[str] = mapped_column(String(255), default="")
    base_price: Mapped[float] = mapped_column(Float, default=120.0)
    per_km_price: Mapped[float] = mapped_column(Float, default=25.0)
    per_minute_price: Mapped[float] = mapped_column(Float, default=5.0)
    min_price: Mapped[float] = mapped_column(Float, default=150.0)
    multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class PromoCode(Base):
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    discount_percent: Mapped[int] = mapped_column(Integer, default=0) # 0-100%
    discount_fixed: Mapped[float] = mapped_column(Float, default=0.0) # фиксированная скидка в рублях
    min_order_amount: Mapped[float] = mapped_column(Float, default=0.0)
    max_uses: Mapped[int] = mapped_column(Integer, default=1000)
    used_count: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FavoriteAddress(Base):
    __tablename__ = "favorite_addresses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(64), nullable=False) # "Дом", "Работа", "Любимый спортзал"
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    icon: Mapped[str] = mapped_column(String(16), default="📍")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship("User", back_populates="favorites")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    
    tariff_code: Mapped[str] = mapped_column(String(32), default="economy")
    
    # Route info
    pickup_address: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pickup_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    dropoff_address: Mapped[str] = mapped_column(String(255), nullable=False)
    dropoff_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dropoff_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    duration_min: Mapped[int] = mapped_column(Integer, default=0)
    
    # Pricing
    price: Mapped[float] = mapped_column(Float, default=0.0)
    discount_amount: Mapped[float] = mapped_column(Float, default=0.0)
    final_price: Mapped[float] = mapped_column(Float, default=0.0)
    promo_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    
    payment_method: Mapped[str] = mapped_column(String(32), default=PaymentMethod.CASH.value)
    options: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # JSON or comma-separated preferences
    comment: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    status: Mapped[str] = mapped_column(String(32), default=OrderStatus.CREATED.value, index=True)
    
    # Assigned Driver Details (Mock/Real)
    driver_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    driver_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    driver_car: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    driver_plate: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    driver_rating: Mapped[Optional[float]] = mapped_column(Float, default=4.9)
    driver_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    driver_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # Passenger review
    passenger_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    passenger_feedback: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="orders")
