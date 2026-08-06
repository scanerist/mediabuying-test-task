import datetime as dt
from decimal import Decimal

from sqlalchemy import select

from app.config import CurrencySettings
from app.db.models import Outbox
from app.domain.processor import enqueue_joinable, process_click, process_payment
from app.domain.schemas import ClickIn, PaymentIn

CUR = CurrencySettings(click_spend_currency="EUR", payout_currency="USD")
T0 = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
T1 = dt.datetime(2026, 1, 2, tzinfo=dt.timezone.utc)


async def _outbox(session):
    return (await session.execute(select(Outbox))).scalars().all()


async def test_payment_then_click_creates_one_outbox(session):
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await session.commit()
    assert await _outbox(session) == []

    await process_click(
        session, ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0), CUR
    )
    await session.commit()

    rows = await _outbox(session)
    assert len(rows) == 1
    assert rows[0].payload["payout_currency"] == "USD"
    assert rows[0].payload["click_spend_currency"] == "EUR"
    assert rows[0].payload["click_spend"] == 2.0
    assert rows[0].payload["payout"] == 5.0


async def test_click_then_payment_creates_one_outbox(session):
    await process_click(
        session, ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0), CUR
    )
    await session.commit()
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await session.commit()
    assert len(await _outbox(session)) == 1


async def test_repeated_click_ignored(session):
    c = ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0)
    await process_click(session, c, CUR)
    await process_click(
        session, ClickIn(clid="c1", ad_id=9, click_spend=Decimal("99.0"), ts=T1), CUR
    )
    await session.commit()
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await session.commit()
    rows = await _outbox(session)
    assert len(rows) == 1
    assert rows[0].payload["click_spend"] == 2.0


async def test_two_payments_same_clid_two_outbox(session):
    await process_click(
        session, ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0), CUR
    )
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("7.0"), ts=T1), CUR)
    await session.commit()
    rows = await _outbox(session)
    assert len(rows) == 2
    assert {r.payload["payout"] for r in rows} == {5.0, 7.0}


async def test_duplicate_payment_ignored(session):
    await process_click(
        session, ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0), CUR
    )
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await session.commit()
    assert len(await _outbox(session)) == 1


async def test_late_click_backfills_multiple_payments(session):
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("7.0"), ts=T1), CUR)
    await session.commit()
    assert await _outbox(session) == []

    await process_click(
        session, ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0), CUR
    )
    await session.commit()

    rows = await _outbox(session)
    assert len(rows) == 2
    assert {r.payload["payout"] for r in rows} == {5.0, 7.0}


async def test_enqueue_joinable_recovers_unmatched_payment(session):
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from app.db.models import Click, Payment

    await session.execute(
        pg_insert(Click).values(clid="race", ad_id=1, click_spend=Decimal("2.0"), click_ts=T0)
    )
    await session.execute(pg_insert(Payment).values(clid="race", ts=T0, payout=Decimal("5.0")))
    await session.commit()
    assert await _outbox(session) == []

    n = await enqueue_joinable(session, CUR)
    await session.commit()

    assert n == 1
    rows = await _outbox(session)
    assert len(rows) == 1
    assert rows[0].payload["payout"] == 5.0
    assert rows[0].payload["click_spend"] == 2.0


async def test_enqueue_joinable_idempotent(session):
    await process_click(
        session, ClickIn(clid="c1", ad_id=1, click_spend=Decimal("2.0"), ts=T0), CUR
    )
    await process_payment(session, PaymentIn(clid="c1", payout=Decimal("5.0"), ts=T0), CUR)
    await session.commit()

    n = await enqueue_joinable(session, CUR)
    await session.commit()
    assert n == 0
    assert len(await _outbox(session)) == 1
