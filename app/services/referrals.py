import logging
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database.models.user import User
from app.database.models.referral import Referral
from app.database.repositories.users import UsersRepository

logger = logging.getLogger(__name__)


class ReferralsService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users_repo = UsersRepository(session)

    @staticmethod
    def generate_referral_link(bot_username: str, telegram_id: int) -> str:
        clean_bot = bot_username.replace("@", "").strip()
        return f"https://t.me/{clean_bot}?start=ref_{telegram_id}"

    async def record_referral(
        self,
        referrer_telegram_id: int,
        referred_user_id: int
    ) -> Optional[Referral]:
        """Record referral relationship when a new user signs up via deep link."""
        referrer = await self.users_repo.get_by_telegram_id(referrer_telegram_id)
        if not referrer:
            logger.info(f"Referrer with telegram_id {referrer_telegram_id} not found.")
            return None

        # Check if already recorded
        stmt = select(Referral).where(Referral.referred_id == referred_user_id)
        res = await self.session.execute(stmt)
        if res.scalar_one_or_none():
            return None

        referral = Referral(
            referrer_id=referrer.id,
            referred_id=referred_user_id
        )
        self.session.add(referral)
        await self.session.commit()
        logger.info(f"Recorded referral: user {referred_user_id} invited by {referrer.id}.")
        return referral
