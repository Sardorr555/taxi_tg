from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.database.models.user import User


class UsersRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> Optional[User]:
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: int) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user(
        self,
        telegram_id: int,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        username: Optional[str] = None,
        phone: Optional[str] = None,
        language: str = "ru",
        role: str = "client",
        referred_by: Optional[int] = None
    ) -> User:
        user = User(
            telegram_id=telegram_id,
            first_name=first_name,
            last_name=last_name,
            username=username,
            phone=phone,
            language=language,
            role=role,
            referred_by=referred_by
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def update_language(self, telegram_id: int, language: str) -> Optional[User]:
        user = await self.get_by_telegram_id(telegram_id)
        if user:
            user.language = language
            await self.session.flush()
        return user

    async def update_phone(self, telegram_id: int, phone: str) -> Optional[User]:
        user = await self.get_by_telegram_id(telegram_id)
        if user:
            user.phone = phone
            await self.session.flush()
        return user
