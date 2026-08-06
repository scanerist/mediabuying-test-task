import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.constants import OutboxStatus
from app.db.models import Outbox, Payment
from app.delivery.reconciler import reconcile_once


async def _seed_published(session, published_at: dt.datetime) -> None:
    pid = (
        await session.execute(
            insert(Payment)
            .values(clid="c1", ts=dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), payout=5.0)
            .returning(Payment.id)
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
    old = dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)
    await _seed_published(session, old)

    n = await reconcile_once(session, stuck_after_seconds=300)
    await session.commit()

    assert n == 1
    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.PENDING


async def test_fresh_published_not_touched(session):
    fresh = dt.datetime.now(dt.timezone.utc)
    await _seed_published(session, fresh)

    n = await reconcile_once(session, stuck_after_seconds=300)
    await session.commit()
    assert n == 0
    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.PUBLISHED
