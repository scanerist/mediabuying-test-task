from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from app.constants import OutboxStatus
from app.db.models import Outbox
from app.delivery.advantage_client import AdVantageClient, AdVantageError
from app.delivery.messages import DeliveryMessage


async def handle_delivery(
    msg: DeliveryMessage, session: AsyncSession, client: AdVantageClient
) -> None:
    try:
        await client.send(msg.payload)
    except AdVantageError as e:
        await session.execute(
            update(Outbox)
            .where(Outbox.id == msg.outbox_id)
            .values(attempts=Outbox.attempts + 1, last_error=str(e))
        )
        await session.commit()
        raise
    await session.execute(
        update(Outbox)
        .where(Outbox.id == msg.outbox_id)
        .values(status=OutboxStatus.SENT, sent_at=func.now())
    )
