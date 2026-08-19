from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models.user import User
from app.database.repositories.users import UsersRepository


class UsersService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UsersRepository(session)

    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[User]:
        return await self.repo.get_by_telegram_id(telegram_id)

    async def get_or_create_user(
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
        user = await self.repo.get_by_telegram_id(telegram_id)
        if not user:
            user = await self.repo.create_user(
                telegram_id=telegram_id,
                first_name=first_name,
                last_name=last_name,
                username=username,
                phone=phone,
                language=language,
                role=role,
                referred_by=referred_by
            )
            await self.session.commit()
        else:
            # Update info if provided
            updated = False
            if first_name and user.first_name != first_name:
                user.first_name = first_name
                updated = True
            if last_name and user.last_name != last_name:
                user.last_name = last_name
                updated = True
            if username and user.username != username:
                user.username = username
                updated = True
            if phone and user.phone != phone:
                user.phone = phone
                updated = True
            if updated:
                await self.session.commit()
        return user

    async def update_language(self, telegram_id: int, language: str) -> Optional[User]:
        user = await self.repo.update_language(telegram_id, language)
        if user:
            await self.session.commit()
        return user
