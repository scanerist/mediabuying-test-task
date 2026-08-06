from typing import Protocol

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from app.constants import OutboxStatus
from app.db.models import Outbox
from app.delivery.messages import DeliveryMessage


class Publisher(Protocol):
    async def publish(self, message: DeliveryMessage) -> None: ...


async def relay_once(session: AsyncSession, publisher: Publisher, batch_size: int) -> int:
    rows = (
        (
            await session.execute(
                select(Outbox)
                .where(Outbox.status == OutboxStatus.PENDING)
                .order_by(Outbox.id)
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            )
        )
        .scalars()
        .all()
    )

    for row in rows:
        await publisher.publish(
            DeliveryMessage(outbox_id=row.id, payment_id=row.payment_id, payload=row.payload)
        )
        await session.execute(
            update(Outbox)
            .where(Outbox.id == row.id)
            .values(status=OutboxStatus.PUBLISHED, published_at=func.now())
        )
    return len(rows)
