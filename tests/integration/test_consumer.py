import datetime as dt

import httpx
import pytest
import respx
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.config import AdVantageSettings
from app.constants import OutboxStatus
from app.db.models import Outbox, Payment
from app.delivery.advantage_client import AdVantageClient, AdVantageError
from app.delivery.consumer import handle_delivery
from app.delivery.messages import DeliveryMessage

CFG = AdVantageSettings(base_url="https://adv.test/api/v3/click/", token=SecretStr("tok"))


async def _seed_published(session) -> int:
    pid = (
        await session.execute(
            insert(Payment)
            .values(clid="c1", ts=dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), payout=5.0)
            .returning(Payment.id)
        )
    ).scalar_one()
    oid = (
        await session.execute(
            insert(Outbox)
            .values(
                payment_id=pid, payload={"clid": "c1", "payout": 5.0}, status=OutboxStatus.PUBLISHED
            )
            .returning(Outbox.id)
        )
    ).scalar_one()
    await session.commit()
    return oid


@respx.mock
async def test_handle_delivery_success_marks_sent(session):
    oid = await _seed_published(session)
    respx.post("https://adv.test/api/v3/click/").mock(return_value=httpx.Response(200))
    msg = DeliveryMessage(outbox_id=oid, payment_id=1, payload={"clid": "c1"})

    async with AdVantageClient(CFG) as client:
        await handle_delivery(msg, session, client)
    await session.commit()

    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.SENT
    assert row.sent_at is not None


@respx.mock
async def test_handle_delivery_failure_raises_and_counts(session):
    oid = await _seed_published(session)
    respx.post("https://adv.test/api/v3/click/").mock(return_value=httpx.Response(500))
    msg = DeliveryMessage(outbox_id=oid, payment_id=1, payload={"clid": "c1"})

    with pytest.raises(AdVantageError):
        async with AdVantageClient(CFG) as client:
            await handle_delivery(msg, session, client)
    await session.commit()

    row = (await session.execute(select(Outbox))).scalar_one()
    assert row.status == OutboxStatus.PUBLISHED
    assert row.attempts == 1
    assert row.last_error is not None
