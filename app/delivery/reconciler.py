import datetime as dt

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import OutboxStatus
from app.db.models import Outbox


async def reconcile_once(
    session: AsyncSession,
    stuck_after_seconds: int,
    *,
    now: dt.datetime | None = None,
) -> int:
    """Вернуть зависшие PUBLISHED-записи в PENDING.

    `now` инжектируется в тестах для детерминированной проверки порога;
    в рантайме используется текущее время UTC.
    """
    now = now if now is not None else dt.datetime.now(dt.timezone.utc)
    cutoff = now - dt.timedelta(seconds=stuck_after_seconds)
    res = await session.execute(
        update(Outbox)
        .where(Outbox.status == OutboxStatus.PUBLISHED)
        .where(Outbox.published_at < cutoff)
        .values(status=OutboxStatus.PENDING, published_at=None)
        .returning(Outbox.id)
    )
    return len(res.scalars().all())
