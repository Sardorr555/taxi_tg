import logging
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser

from bot.database.db import async_session, get_or_create_user

logger = logging.getLogger(__name__)


class DatabaseUserMiddleware(BaseMiddleware):
    """Middleware that injects an async DB session and registered User model into handler data."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        tg_user: TgUser = data.get("event_from_user")
        
        async with async_session() as session:
            data["session"] = session
            if tg_user and not tg_user.is_bot:
                user = await get_or_create_user(
                    session=session,
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    full_name=tg_user.full_name or "Пассажир",
                )
                data["db_user"] = user
                
            return await handler(event, data)
