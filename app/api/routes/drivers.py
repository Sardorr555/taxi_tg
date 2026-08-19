import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.api.dependencies import get_db
from app.services.drivers import DriversService
from app.database.models.order import Order
from app.utils.geo import validate_coordinates

router = APIRouter(prefix="/drivers", tags=["Drivers"])


class DriverRegisterRequest(BaseModel):
    name: str = Field(..., description="Driver full name")
    phone: str = Field(..., description="Phone number")
    car_model: Optional[str] = Field(None, description="Car model (e.g. Cobalt, Lacetti)")
    car_number: Optional[str] = Field(None, description="License plate number (e.g. 01 A 777 AA)")
    car_color: Optional[str] = Field(None, description="Car color (e.g. White, Black)")
    telegram_username: Optional[str] = Field(None, description="Telegram username or ID")
    user_id: Optional[int] = None


class DriverLoginRequest(BaseModel):
    phone_or_telegram: str = Field(..., description="Driver phone number or Telegram @username")


class DriverLocationUpdate(BaseModel):
    driver_id: uuid.UUID
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class DriverStatusUpdate(BaseModel):
    driver_id: uuid.UUID
    status: str = Field(..., pattern="^(offline|online|busy)$")
    is_online: bool


class DriverResponse(BaseModel):
    id: uuid.UUID
    name: str
    phone: str
    car_model: Optional[str] = None
    car_number: Optional[str] = None
    car_color: Optional[str] = None
    telegram_username: Optional[str] = None
    status: str
    is_online: bool
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    user_id: Optional[int] = None

    class Config:
        from_attributes = True


class AvailableOrderResponse(BaseModel):
    order_id: uuid.UUID
    client_name: Optional[str] = None
    client_phone: Optional[str] = None
    city: Optional[str] = None
    pickup_address: Optional[str] = None
    status: str
    distance_meters: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class ActiveOrderResponse(BaseModel):
    order_id: uuid.UUID
    client_name: Optional[str] = None
    client_phone: Optional[str] = None
    city: Optional[str] = None
    pickup_address: Optional[str] = None
    status: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    created_at: Optional[str] = None
    accepted_at: Optional[str] = None
    arrived_at: Optional[str] = None


# 1. Register & Auth
@router.post("/register", response_model=DriverResponse, status_code=status.HTTP_201_CREATED)
async def register_driver(
    req: DriverRegisterRequest,
    session: AsyncSession = Depends(get_db)
):
    """Register or update driver profile including vehicle information."""
    service = DriversService(session)
    driver = await service.register_driver(
        name=req.name,
        phone=req.phone,
        car_model=req.car_model,
        car_number=req.car_number,
        car_color=req.car_color,
        telegram_username=req.telegram_username,
        user_id=req.user_id
    )
    return driver


@router.post("/login", response_model=DriverResponse)
async def login_driver(
    req: DriverLoginRequest,
    session: AsyncSession = Depends(get_db)
):
    """Login driver by phone number or Telegram @username."""
    service = DriversService(session)
    driver = await service.login_driver(req.phone_or_telegram)
    if not driver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Водитель с таким номером телефона или Telegram не найден. Пожалуйста, зарегистрируйтесь."
        )
    return driver


# 2. Location & Status
@router.post("/location")
async def update_driver_location(
    req: DriverLocationUpdate,
    session: AsyncSession = Depends(get_db)
):
    service = DriversService(session)
    try:
        driver = await service.update_location(
            driver_id=req.driver_id,
            latitude=req.latitude,
            longitude=req.longitude
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not driver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

    return {
        "status": "success",
        "driver_id": str(driver.id),
        "latitude": req.latitude,
        "longitude": req.longitude
    }


@router.post("/status")
async def update_driver_status(
    req: DriverStatusUpdate,
    session: AsyncSession = Depends(get_db)
):
    service = DriversService(session)
    try:
        driver = await service.update_status(
            driver_id=req.driver_id,
            status=req.status,
            is_online=req.is_online
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not driver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

    return {
        "status": "success",
        "driver_id": str(driver.id),
        "driver_status": driver.status,
        "is_online": driver.is_online
    }


# 3. Available Orders
@router.get("/orders", response_model=List[AvailableOrderResponse])
async def get_available_orders_for_driver(
    latitude: float,
    longitude: float,
    radius_km: float = 5.0,
    session: AsyncSession = Depends(get_db)
):
    if not validate_coordinates(latitude, longitude):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid coordinates")

    radius_meters = radius_km * 1000.0
    distance_expr = (
        6371000.0 * func.acos(
            func.least(1.0, func.greatest(-1.0,
                func.cos(func.radians(latitude)) * func.cos(func.radians(Order.latitude)) *
                func.cos(func.radians(Order.longitude) - func.radians(longitude)) +
                func.sin(func.radians(latitude)) * func.sin(func.radians(Order.latitude))
            ))
        )
    ).label("distance_meters")

    stmt = (
        select(Order, distance_expr)
        .where(
            Order.status == "searching",
            Order.active == 1,
            distance_expr <= radius_meters
        )
        .order_by(distance_expr.asc())
    )

    result = await session.execute(stmt)
    rows = result.all()

    orders_list = []
    for order, distance in rows:
        orders_list.append(
            AvailableOrderResponse(
                order_id=order.id,
                client_name=order.client_name,
                client_phone=order.client_phone,
                city=order.city,
                pickup_address=order.pickup_address,
                status=order.status,
                distance_meters=round(float(distance), 1),
                latitude=order.latitude,
                longitude=order.longitude
            )
        )

    return orders_list


# 4. Parameterized routes
@router.get("/{driver_id}", response_model=DriverResponse)
async def get_driver(
    driver_id: uuid.UUID,
    session: AsyncSession = Depends(get_db)
):
    service = DriversService(session)
    driver = await service.get_driver(driver_id)
    if not driver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found"
        )
    return driver


@router.get("/{driver_id}/active-order", response_model=Optional[ActiveOrderResponse])
async def get_driver_active_order(
    driver_id: uuid.UUID,
    session: AsyncSession = Depends(get_db)
):
    """Get active order assigned to this driver."""
    service = DriversService(session)
    order = await service.get_active_order_for_driver(driver_id)
    if not order:
        return None

    return ActiveOrderResponse(
        order_id=order.id,
        client_name=order.client_name,
        client_phone=order.client_phone,
        city=order.city,
        pickup_address=order.pickup_address,
        status=order.status,
        latitude=order.latitude,
        longitude=order.longitude,
        created_at=order.created_at.isoformat() if order.created_at else None,
        accepted_at=order.accepted_at.isoformat() if order.accepted_at else None,
        arrived_at=order.arrived_at.isoformat() if order.arrived_at else None
    )
