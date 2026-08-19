import logging
from typing import AsyncGenerator, Optional
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy import select, update
from bot.config import settings
from bot.database.models import Base, Tariff, PromoCode, User, Order, FavoriteAddress

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session


async def init_db():
    """Initializes the database schema and seeds initial tariffs and promo codes."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    async with async_session() as session:
        # Seed tariffs if empty
        stmt = select(Tariff)
        result = await session.execute(stmt)
        existing_tariffs = result.scalars().all()
        
        if not existing_tariffs:
            for t_data in settings.TARIFFS:
                tariff = Tariff(
                    code=t_data["code"],
                    name=t_data["name"],
                    icon=t_data["icon"],
                    description=t_data["description"],
                    base_price=t_data["base_price"],
                    per_km_price=t_data["per_km_price"],
                    per_minute_price=t_data["per_minute_price"],
                    min_price=t_data["min_price"],
                    multiplier=t_data["multiplier"],
                    is_active=True,
                )
                session.add(tariff)
            logger.info("Default tariffs seeded successfully.")
            
        # Seed initial promo codes
        stmt_promo = select(PromoCode)
        promo_res = await session.execute(stmt_promo)
        existing_promos = promo_res.scalars().all()
        if not existing_promos:
            default_promos = [
                PromoCode(code="START10", discount_percent=10, discount_fixed=0, min_order_amount=200),
                PromoCode(code="TAXI2026", discount_percent=15, discount_fixed=0, min_order_amount=300),
                PromoCode(code="BONUS150", discount_percent=0, discount_fixed=150, min_order_amount=400),
                PromoCode(code="VIP50", discount_percent=50, discount_fixed=0, min_order_amount=500),
            ]
            session.add_all(default_promos)
            logger.info("Default promo codes seeded successfully.")
            
        await session.commit()


# Database helper methods
async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    username: Optional[str] = None,
    full_name: str = "Пассажир"
) -> User:
    stmt = select(User).where(User.telegram_id == telegram_id)
    res = await session.execute(stmt)
    user = res.scalar_one_or_none()
    
    if not user:
        user = User(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name or "Пассажир",
            bonus_balance=100.0,
            rating=5.0,
            total_rides=0,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
    else:
        # Update username/name if changed
        if (username and user.username != username) or (full_name and user.full_name != full_name):
            user.username = username or user.username
            user.full_name = full_name or user.full_name
            await session.commit()
            await session.refresh(user)
            
    return user


async def get_active_tariffs(session: AsyncSession) -> list[Tariff]:
    stmt = select(Tariff).where(Tariff.is_active == True)
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def get_tariff_by_code(session: AsyncSession, code: str) -> Optional[Tariff]:
    stmt = select(Tariff).where(Tariff.code == code, Tariff.is_active == True)
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


async def get_promo_code(session: AsyncSession, code: str) -> Optional[PromoCode]:
    stmt = select(PromoCode).where(PromoCode.code == code.strip().upper(), PromoCode.is_active == True)
    res = await session.execute(stmt)
    return res.scalar_one_or_none()
