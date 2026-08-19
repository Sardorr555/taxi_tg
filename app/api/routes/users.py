from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.dependencies import get_db
from app.services.users import UsersService

router = APIRouter(prefix="/users", tags=["Users"])


class UserResponse(BaseModel):
    id: int
    telegram_id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    username: Optional[str] = None
    phone: Optional[str] = None
    language: str
    role: str

    class Config:
        from_attributes = True


class UpdateLanguageRequest(BaseModel):
    language: str


@router.get("/{telegram_id}", response_model=UserResponse)
async def get_user_profile(
    telegram_id: int,
    session: AsyncSession = Depends(get_db)
):
    users_service = UsersService(session)
    user = await users_service.get_user_by_telegram_id(telegram_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.put("/{telegram_id}/language", response_model=UserResponse)
async def update_user_language(
    telegram_id: int,
    req: UpdateLanguageRequest,
    session: AsyncSession = Depends(get_db)
):
    if req.language not in ("ru", "uz"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported language. Use 'ru' or 'uz'."
        )
    users_service = UsersService(session)
    user = await users_service.update_language(telegram_id, req.language)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user
