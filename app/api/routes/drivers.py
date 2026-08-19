import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from geoalchemy2.functions import ST_Distance, ST_DWithin
from app.api.dependencies import get_db
from app.services.drivers import DriversService
from app.database.models.order import Order
from app.utils.geo import validate_coordinates, make_geography_point, extract_coordinates

router = APIRouter(prefix="/drivers", tags=["Drivers"])


class CreateDriverRequest(BaseModel):
    name: str
    phone: str
    user_id: Optional[int] = None
    status: str = "offline"
    is_online: bool = False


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
    status: str
    is_online: bool
    user_id: Optional[int] = None

    class Config:
        from_attributes = True


class AvailableOrderResponse(BaseModel):
    order_id: uuid.UUID
    client_name: Optional[str]
    client_phone: Optional[str]
    status: str
    distance_meters: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@router.post("", response_model=DriverResponse, status_code=status.HTTP_201_CREATED)
async def create_driver(
    req: CreateDriverRequest,
    session: AsyncSession = Depends(get_db)
):
    service = DriversService(session)
    driver = await service.create_driver(
        name=req.name,
        phone=req.phone,
        user_id=req.user_id,
        status=req.status,
        is_online=req.is_online
    )
    return driver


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
                status=order.status,
                distance_meters=round(float(distance), 1),
                latitude=order.latitude,
                longitude=order.longitude
            )
        )

    return orders_list
