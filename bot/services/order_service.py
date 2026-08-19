import random
import uuid
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, desc

from bot.database.models import Order, User, Tariff, PromoCode, OrderStatus, PaymentMethod
from bot.services.pricing import calculate_haversine_distance, estimate_duration_minutes, calculate_order_price
from bot.database.db import get_tariff_by_code, get_promo_code

logger = logging.getLogger(__name__)

# Mock Driver pool for simulation / real dispatch
CARS_BY_TARIFF = {
    "economy": [
        ("Hyundai Solaris", "Белый", "а182ву777"),
        ("Kia Rio", "Серый металлик", "м492ок799"),
        ("Lada Vesta", "Серебристый", "р301тх777"),
        ("Volkswagen Polo", "Белый", "с819вк799"),
    ],
    "comfort": [
        ("Skoda Octavia", "Черный", "е910хв777"),
        ("Toyota Camry", "Темно-серый", "к720от799"),
        ("Kia K5", "Белый перламутр", "х330мн777"),
        ("Chery Arrizo 8", "Серебристый", "т551вр799"),
    ],
    "business": [
        ("Mercedes-Benz E-Class", "Черный", "о001оо777"),
        ("BMW 5 Series", "Темно-синий", "в777вв799"),
        ("Genesis G80", "Черный", "м100мм777"),
        ("Hongqi H9", "Черный лак", "а888аа799"),
    ],
    "minivan": [
        ("Hyundai Staria", "Серебристый", "у921кт799"),
        ("Volkswagen Caravelle", "Черный", "н410но777"),
        ("Mercedes-Benz V-Class", "Черный", "в500вв799"),
    ],
    "delivery": [
        ("Лада Ларгус", "Белый", "с204ук777"),
        ("Renault Logan", "Синий", "к312ам799"),
        ("Hyundai Solaris", "Белый", "е451рх799"),
    ],
}

DRIVER_NAMES = [
    ("Александр В.", "+7 (926) 555-01-23", 4.95),
    ("Даниил М.", "+7 (916) 777-44-11", 4.98),
    ("Сергей К.", "+7 (903) 123-88-99", 4.91),
    ("Руслан Б.", "+7 (999) 345-67-89", 4.96),
    ("Михаил П.", "+7 (985) 678-90-12", 4.99),
]


def generate_order_number() -> str:
    """Generates a short human-readable order number like #TX-4821."""
    num = random.randint(1000, 9999)
    return f"TX-{num}"


async def create_new_order(
    session: AsyncSession,
    user: User,
    pickup_address: str,
    dropoff_address: str,
    tariff_code: str = "economy",
    pickup_coords: Optional[tuple[float, float]] = None,
    dropoff_coords: Optional[tuple[float, float]] = None,
    options: Optional[List[str]] = None,
    comment: Optional[str] = None,
    payment_method: str = PaymentMethod.CASH.value,
    promo_code_str: Optional[str] = None,
) -> Order:
    """Creates and calculates a new Taxi order."""
    tariff = await get_tariff_by_code(session, tariff_code)
    if not tariff:
        tariff = await get_tariff_by_code(session, "economy")

    # Coords calculation
    p_lat, p_lon = pickup_coords if pickup_coords else (None, None)
    d_lat, d_lon = dropoff_coords if dropoff_coords else (None, None)

    # Distance calculation
    if p_lat and p_lon and d_lat and d_lon:
        distance_km = calculate_haversine_distance(p_lat, p_lon, d_lat, d_lon)
    else:
        # Default mock distance for chat text input without coordinates
        distance_km = round(random.uniform(3.5, 8.5), 1)

    duration_min = estimate_duration_minutes(distance_km)

    promo = None
    if promo_code_str:
        promo = await get_promo_code(session, promo_code_str)

    pricing = calculate_order_price(
        tariff=tariff,
        distance_km=distance_km,
        duration_min=duration_min,
        selected_options=options,
        promo=promo,
    )

    options_json = json.dumps(options or [], ensure_ascii=False)

    order = Order(
        order_number=generate_order_number(),
        user_id=user.id,
        tariff_code=tariff.code,
        pickup_address=pickup_address,
        pickup_lat=p_lat,
        pickup_lon=p_lon,
        dropoff_address=dropoff_address,
        dropoff_lat=d_lat,
        dropoff_lon=d_lon,
        distance_km=distance_km,
        duration_min=duration_min,
        price=pricing["subtotal"],
        discount_amount=pricing["discount"],
        final_price=pricing["final_price"],
        promo_code=promo.code if promo else None,
        payment_method=payment_method,
        options=options_json,
        comment=comment,
        status=OrderStatus.CREATED.value,
        created_at=datetime.utcnow(),
    )

    if promo:
        promo.used_count += 1

    session.add(order)
    await session.commit()
    await session.refresh(order)
    return order


async def assign_simulated_driver(session: AsyncSession, order_id: int) -> Optional[Order]:
    """Simulates finding and assigning a driver to the order."""
    stmt = select(Order).where(Order.id == order_id)
    res = await session.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        return None

    tariff_code = order.tariff_code or "economy"
    cars = CARS_BY_TARIFF.get(tariff_code, CARS_BY_TARIFF["economy"])
    car_model, car_color, car_plate = random.choice(cars)
    driver_name, driver_phone, driver_rating = random.choice(DRIVER_NAMES)

    order.driver_name = driver_name
    order.driver_phone = driver_phone
    order.driver_car = f"{car_model} ({car_color})"
    order.driver_plate = car_plate
    order.driver_rating = driver_rating
    order.status = OrderStatus.ACCEPTED.value

    # Offset mock driver location slightly from pickup point
    if order.pickup_lat and order.pickup_lon:
        order.driver_lat = order.pickup_lat + random.uniform(-0.005, 0.005)
        order.driver_lon = order.pickup_lon + random.uniform(-0.005, 0.005)

    await session.commit()
    await session.refresh(order)
    return order


async def update_order_status(session: AsyncSession, order_id: int, status: OrderStatus) -> Optional[Order]:
    """Updates order status."""
    stmt = select(Order).where(Order.id == order_id)
    res = await session.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        return None

    order.status = status.value
    if status == OrderStatus.COMPLETED:
        order.completed_at = datetime.utcnow()
        # Increment user total rides
        stmt_user = select(User).where(User.id == order.user_id)
        user_res = await session.execute(stmt_user)
        user = user_res.scalar_one_or_none()
        if user:
            user.total_rides += 1
            # Add 3% cashback to bonus balance
            cashback = round(order.final_price * 0.03, 1)
            user.bonus_balance = round(user.bonus_balance + cashback, 1)

    await session.commit()
    await session.refresh(order)
    return order


async def get_active_order_for_user(session: AsyncSession, user_id: int) -> Optional[Order]:
    """Returns currently active order (created, accepted, arrived, in_progress) for user."""
    active_statuses = [
        OrderStatus.CREATED.value,
        OrderStatus.ACCEPTED.value,
        OrderStatus.ARRIVED.value,
        OrderStatus.IN_PROGRESS.value,
    ]
    stmt = (
        select(Order)
        .where(Order.user_id == user_id, Order.status.in_(active_statuses))
        .order_by(desc(Order.id))
    )
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


async def get_user_order_history(session: AsyncSession, user_id: int, limit: int = 10) -> List[Order]:
    """Returns past orders of user."""
    stmt = (
        select(Order)
        .where(Order.user_id == user_id)
        .order_by(desc(Order.id))
        .limit(limit)
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())
