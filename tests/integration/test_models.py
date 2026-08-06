import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Click, Payment


async def test_click_dedup_by_clid(session):
    ts = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    stmt = (
        insert(Click)
        .values(clid="c1", ad_id=1, click_spend=2.0, click_ts=ts)
        .on_conflict_do_nothing(index_elements=["clid"])
    )
    await session.execute(stmt)
    await session.execute(stmt)
    await session.commit()

    rows = (await session.execute(select(Click))).scalars().all()
    assert len(rows) == 1


async def test_payment_dedup_by_clid_ts(session):
    ts = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    stmt = (
        insert(Payment)
        .values(clid="c1", ts=ts, payout=5.0)
        .on_conflict_do_nothing(index_elements=["clid", "ts"])
    )
    await session.execute(stmt)
    await session.execute(stmt)
    await session.commit()

    rows = (await session.execute(select(Payment))).scalars().all()
    assert len(rows) == 1
