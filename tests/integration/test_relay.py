import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.constants import OutboxStatus
from app.db.models import Outbox, Payment
from app.delivery.messages import DeliveryMessage
from app.delivery.relay import relay_once


class FakePublisher:
    def __init__(self) -> None:
        self.sent: list[DeliveryMessage] = []

    async def publish(self, message: DeliveryMessage) -> None:
        self.sent.append(message)


async def _seed_pending(session) -> int:
    pid = (await session.execute(
        insert(Payment).values(clid="c1", ts=dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc),
                               payout=5.0).returning(Payment.id)
    )).scalar_one()
    await session.execute(
        insert(Outbox).values(payment_id=pid, payload={"clid": "c1"},
                              status=OutboxStatus.PENDING)
    )
    await session.commit()
    return pid


async def test_relay_publishes_and_marks_published(session):
    await _seed_pending(session)
    pub = FakePublisher()

    n = await relay_once(session, pub, batch_size=10)
    await session.commit()

    assert n == 1
    assert len(pub.sent) == 1
    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.PUBLISHED
    assert row.published_at is not None


async def test_relay_skips_already_published(session):
    await _seed_pending(session)
    pub = FakePublisher()
    await relay_once(session, pub, batch_size=10)
    await session.commit()

    n = await relay_once(session, pub, batch_size=10)
    await session.commit()
    assert n == 0
    assert len(pub.sent) == 1
