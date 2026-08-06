import datetime as dt
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.constants import OutboxStatus
from app.db.models import Outbox, Payment
from app.delivery.reconciler import reconcile_once

T0 = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)


async def _seed_published(session, published_at: dt.datetime) -> None:
    pid = (
        await session.execute(
            insert(Payment).values(clid="c1", ts=T0, payout=Decimal("5.0")).returning(Payment.id)
        )
    ).scalar_one()
    await session.execute(
        insert(Outbox).values(
            payment_id=pid,
            payload={"clid": "c1"},
            status=OutboxStatus.PUBLISHED,
            published_at=published_at,
        )
    )
    await session.commit()


async def test_stuck_published_returned_to_pending(session):
    await _seed_published(session, T0)

    n = await reconcile_once(session, stuck_after_seconds=300, now=T0 + dt.timedelta(seconds=301))
    await session.commit()

    assert n == 1
    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.PENDING
    assert row.published_at is None


async def test_fresh_published_not_touched(session):
    await _seed_published(session, T0)

    n = await reconcile_once(session, stuck_after_seconds=300, now=T0 + dt.timedelta(seconds=299))
    await session.commit()
    assert n == 0
    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.PUBLISHED
