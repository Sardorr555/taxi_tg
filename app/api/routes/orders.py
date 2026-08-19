import uuid
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.dependencies import get_db
from app.services.orders import OrdersService
from app.utils.geo import extract_coordinates

router = APIRouter(prefix="/orders", tags=["Orders"])


class CreateOrderRequest(BaseModel):
    telegram_id: int
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class AcceptOrderRequest(BaseModel):
    driver_id: uuid.UUID
    driver_name: str
    driver_phone: str
    car_model: Optional[str] = None
    car_number: Optional[str] = None
    car_color: Optional[str] = None


class OrderStatusUpdateRequest(BaseModel):
    driver_id: Optional[uuid.UUID] = None


class CancelOrderRequest(BaseModel):
    telegram_id: Optional[int] = None
    reason: str = "Cancelled by user"


class OrderDetailResponse(BaseModel):
    id: uuid.UUID
    client_id: int
    driver_id: Optional[uuid.UUID] = None
    status: str
    active: int
    client_name: Optional[str] = None
    client_phone: Optional[str] = None
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None
    car_model: Optional[str] = None
    car_number: Optional[str] = None
    car_color: Optional[str] = None
    city: Optional[str] = None
    pickup_address: Optional[str] = None
    created_at: datetime
    accepted_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    class Config:
        from_attributes = True


def _format_order_response(order) -> OrderDetailResponse:
    return OrderDetailResponse(
        id=order.id,
        client_id=order.client_id,
        driver_id=order.driver_id,
        status=order.status,
        active=order.active,
        client_name=order.client_name,
        client_phone=order.client_phone,
        driver_name=order.driver_name,
        driver_phone=order.driver_phone,
        car_model=order.car_model,
        car_number=order.car_number,
        car_color=order.car_color,
        city=order.city,
        pickup_address=order.pickup_address,
        created_at=order.created_at,
        accepted_at=order.accepted_at,
        arrived_at=order.arrived_at,
        completed_at=order.completed_at,
        cancelled_at=order.cancelled_at,
        latitude=order.latitude,
        longitude=order.longitude,
    )


@router.post("", response_model=OrderDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    req: CreateOrderRequest,
    request: Request,
    session: AsyncSession = Depends(get_db)
):
    bot = getattr(request.app.state, "bot", None)
    service = OrdersService(session, bot=bot)

    success, code, order = await service.create_order(
        telegram_id=req.telegram_id,
        latitude=req.latitude,
        longitude=req.longitude
    )

    if not success:
        if code == "ACTIVE_ORDER_EXISTS":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Active order already exists for this client"
            )
        elif code == "USER_NOT_FOUND":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Order creation failed: {code}"
            )

    return _format_order_response(order)


@router.get("/{order_id}", response_model=OrderDetailResponse)
async def get_order_by_id(
    order_id: uuid.UUID,
    session: AsyncSession = Depends(get_db)
):
    service = OrdersService(session)
    order = await service.orders_repo.get_by_id(order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )
    return _format_order_response(order)


@router.post("/{order_id}/accept", response_model=OrderDetailResponse)
async def accept_order(
    order_id: uuid.UUID,
    req: AcceptOrderRequest,
    request: Request,
    session: AsyncSession = Depends(get_db)
):
    """
    Driver accepts order. Protected against race conditions using row locking (FOR UPDATE).
    """
    bot = getattr(request.app.state, "bot", None)
    service = OrdersService(session, bot=bot)

    success, code, order = await service.accept_order_by_driver(
        order_id=order_id,
        driver_id=req.driver_id,
        driver_name=req.driver_name,
        driver_phone=req.driver_phone,
        car_model=req.car_model,
        car_number=req.car_number,
        car_color=req.car_color,
        bot=bot
    )

    if not success:
        if code == "ORDER_ALREADY_TAKEN":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="ORDER_ALREADY_TAKEN: Order has already been accepted by another driver or is inactive."
            )
        elif code == "ORDER_NOT_FOUND":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot accept order: {code}"
            )

    return _format_order_response(order)


@router.post("/{order_id}/arrived", response_model=OrderDetailResponse)
async def mark_driver_arrived(
    order_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db)
):
    bot = getattr(request.app.state, "bot", None)
    service = OrdersService(session, bot=bot)

    success, code, order = await service.set_driver_arrived(order_id, bot=bot)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot mark arrived: {code}"
        )
    return _format_order_response(order)


@router.post("/{order_id}/complete", response_model=OrderDetailResponse)
async def complete_order(
    order_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db)
):
    bot = getattr(request.app.state, "bot", None)
    service = OrdersService(session, bot=bot)

    success, code, order = await service.complete_order(order_id, bot=bot)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot complete order: {code}"
        )
    return _format_order_response(order)


@router.post("/{order_id}/cancel", response_model=OrderDetailResponse)
async def cancel_order(
    order_id: uuid.UUID,
    req: CancelOrderRequest,
    request: Request,
    session: AsyncSession = Depends(get_db)
):
    bot = getattr(request.app.state, "bot", None)
    service = OrdersService(session, bot=bot)

    success, code, order = await service.orders_repo.cancel_order(
        order_id=order_id,
        changed_by="api",
        reason=req.reason
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel order: {code}"
        )

    await session.commit()
    if bot:
        await service.notification_service.notify_order_status(
            order_id=order_id,
            status="cancelled",
            bot=bot
        )

    return _format_order_response(order)
