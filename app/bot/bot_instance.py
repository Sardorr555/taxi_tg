import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from app.config import settings
from app.bot.handlers import get_main_router
from app.bot.middlewares.db import DbSessionMiddleware
from app.bot.middlewares.i18n import I18nMiddleware

logger = logging.getLogger(__name__)


def create_bot(token: str | None = None) -> Bot:
    bot_token = token or settings.BOT_TOKEN
    return Bot(
        token=bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )


def create_dispatcher(bot: Bot) -> Dispatcher:
    dp = Dispatcher()
    
    # Register outer middlewares
    dp.update.outer_middleware(DbSessionMiddleware())
    dp.message.middleware(I18nMiddleware())
    dp.callback_query.middleware(I18nMiddleware())

    # Include main router
    dp.include_router(get_main_router())

    return dp
