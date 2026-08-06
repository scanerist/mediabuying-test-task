import datetime as dt

from sqlalchemy.dialects.postgresql import insert

from app.db.models import Outbox, Payment
from app.delivery.metrics import count_held_payments

T0 = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)


async def test_count_held_payments(session):
    await session.execute(insert(Payment).values(clid="held", ts=T0, payout=5.0))
    pid = (
        await session.execute(
            insert(Payment).values(clid="done", ts=T0, payout=7.0).returning(Payment.id)
        )
    ).scalar_one()
    await session.execute(insert(Outbox).values(payment_id=pid, payload={}))
    await session.commit()

    held = await count_held_payments(session)
    assert held == 1
