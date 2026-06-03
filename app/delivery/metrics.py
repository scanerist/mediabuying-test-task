import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import OutboxStatus
from app.db.models import Outbox, Payment

logger = logging.getLogger("event_processor.metrics")


async def count_held_payments(session: AsyncSession) -> int:
    stmt = (
        select(func.count())
        .select_from(Payment)
        .outerjoin(Outbox, Outbox.payment_id == Payment.id)
        .where(Outbox.id.is_(None))
    )
    return (await session.execute(stmt)).scalar_one()


async def count_failing_deliveries(session: AsyncSession, min_attempts: int) -> int:
    stmt = (
        select(func.count())
        .select_from(Outbox)
        .where(Outbox.status != OutboxStatus.SENT)
        .where(Outbox.attempts >= min_attempts)
    )
    return (await session.execute(stmt)).scalar_one()


async def log_held_payments(session: AsyncSession) -> int:
    held = await count_held_payments(session)
    logger.info("held_payments=%d", held)
    return held


async def log_failing_deliveries(session: AsyncSession, min_attempts: int) -> int:
    failing = await count_failing_deliveries(session, min_attempts)
    if failing:
        logger.warning("failing_deliveries=%d (attempts>=%d)", failing, min_attempts)
    return failing
