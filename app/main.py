import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.config import settings
from app.database.database import engine, init_db, async_session_factory
from app.bot.bot_instance import create_bot, create_dispatcher
from app.api.routes import users_router, drivers_router, orders_router

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("Initializing Taxi Service Application...")
    
    # Initialize DB schema & PostGIS extension
    try:
        await init_db()
    except Exception as e:
        logger.warning(f"Database initialization notice: {e}")

    bot = None
    dp = None
    polling_task = None

    if settings.BOT_TOKEN and settings.BOT_TOKEN != "YOUR_BOT_TOKEN_HERE":
        try:
            bot = create_bot()
            dp = create_dispatcher(bot)
            app.state.bot = bot
            app.state.dp = dp

            # Start aiogram polling as background task
            logger.info("Starting Telegram Bot long polling...")
            polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
        except Exception as e:
            logger.error(f"Failed to start Telegram bot: {e}")
    else:
        logger.warning("BOT_TOKEN is not configured or is default placeholder. Telegram Bot polling skipped.")

    yield

    # --- Shutdown ---
    logger.info("Shutting down Taxi Service Application...")
    if polling_task and not polling_task.done():
        polling_task.cancel()
        try:
            await polling_task
        except (asyncio.CancelledError, Exception):
            pass

    if bot:
        try:
            await bot.session.close()
        except Exception:
            pass

    await engine.dispose()
    logger.info("Application shutdown complete.")


app = FastAPI(
    title="Telegram Taxi Service API",
    version="1.0.0",
    description="Backend API and Dispatch Engine for Telegram Taxi Service",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(users_router)
app.include_router(drivers_router)
app.include_router(orders_router)


@app.get("/health", tags=["System"])
async def health_check():
    db_status = "unknown"
    postgis_status = "unknown"
    try:
        async with async_session_factory() as session:
            # Check basic connection
            res = await session.execute(text("SELECT 1"))
            if res.scalar() == 1:
                db_status = "connected"

            # Check PostGIS
            try:
                res_gis = await session.execute(text("SELECT PostGIS_Version()"))
                gis_ver = res_gis.scalar()
                postgis_status = f"active ({gis_ver})"
            except Exception:
                postgis_status = "extension not found"
    except Exception as e:
        db_status = f"error: {e}"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "database": db_status,
        "postgis": postgis_status,
        "search_radius_km": settings.DRIVER_SEARCH_RADIUS_KM,
        "location_timeout_sec": settings.DRIVER_LOCATION_TIMEOUT
    }
