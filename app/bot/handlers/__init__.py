from aiogram import Router
from app.bot.handlers.start import router as start_router
from app.bot.handlers.registration import router as registration_router
from app.bot.handlers.language import router as language_router
from app.bot.handlers.menu import router as menu_router
from app.bot.handlers.taxi import router as taxi_router
from app.bot.handlers.referral import router as referral_router
from app.bot.handlers.driver import router as driver_router


def get_main_router() -> Router:
    main_router = Router(name="main_router")
    main_router.include_router(start_router)
    main_router.include_router(registration_router)
    main_router.include_router(language_router)
    main_router.include_router(menu_router)
    main_router.include_router(taxi_router)
    main_router.include_router(referral_router)
    main_router.include_router(driver_router)
    return main_router


__all__ = ["get_main_router"]
