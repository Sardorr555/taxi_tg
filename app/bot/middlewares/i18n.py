from typing import Any, Awaitable, Callable, Dict, Optional
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database.repositories.users import UsersRepository


class I18nMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        session: Optional[AsyncSession] = data.get("session")
        tg_user: Optional[TgUser] = data.get("event_from_user")

        lang = settings.DEFAULT_LANGUAGE
        db_user = None

        if session and tg_user:
            users_repo = UsersRepository(session)
            db_user = await users_repo.get_by_telegram_id(tg_user.id)
            if db_user and db_user.language:
                lang = db_user.language

        data["user"] = db_user
        data["lang"] = lang

        return await handler(event, data)
