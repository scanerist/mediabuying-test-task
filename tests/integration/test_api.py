import json
import time

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.auth import SIGNATURE_HEADER, TIMESTAMP_HEADER, compute_signature
from app.api.routes import get_session
from app.config import get_settings
from app.db.models import Click, Outbox
from app.main import app

SECRET = "test-secret"


@pytest.fixture
def signing_secret(monkeypatch):
    monkeypatch.setenv("EP_API__SIGNING_SECRET", SECRET)
    get_settings.cache_clear()
    yield SECRET
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def client(session, signing_secret):
    maker = async_sessionmaker(session.bind, expire_on_commit=False)

    async def _override():
        async with maker() as s:
            yield s

    app.dependency_overrides[get_session] = _override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        yield c
    app.dependency_overrides.clear()


async def _post_signed(client: AsyncClient, path: str, payload: dict):
    body = json.dumps(payload).encode()
    ts = str(int(time.time()))
    headers = {
        TIMESTAMP_HEADER: ts,
        SIGNATURE_HEADER: compute_signature(SECRET, ts, body),
        "Content-Type": "application/json",
    }
    return await client.post(path, content=body, headers=headers)


async def test_post_click_then_payment_flow(client, session):
    ts = "2026-01-01T00:00:00Z"
    r1 = await _post_signed(
        client, "/clicks", {"clid": "c1", "ad_id": 1, "click_spend": 2.0, "ts": ts}
    )
    assert r1.status_code == 200
    r2 = await _post_signed(client, "/payments", {"clid": "c1", "payout": 5.0, "ts": ts})
    assert r2.status_code == 200

    assert len((await session.execute(select(Click))).scalars().all()) == 1
    assert len((await session.execute(select(Outbox))).scalars().all()) == 1


async def test_post_click_invalid_returns_422(client):
    r = await _post_signed(client, "/clicks", {"clid": "c1"})
    assert r.status_code == 422


async def test_post_click_negative_spend_returns_422(client, session):
    r = await _post_signed(
        client,
        "/clicks",
        {"clid": "c1", "ad_id": 1, "click_spend": -2.0, "ts": "2026-01-01T00:00:00Z"},
    )
    assert r.status_code == 422
    assert len((await session.execute(select(Click))).scalars().all()) == 0


async def test_unsigned_request_rejected_and_not_persisted(client, session):
    r = await client.post(
        "/clicks", json={"clid": "c1", "ad_id": 1, "click_spend": 2.0, "ts": "2026-01-01T00:00:00Z"}
    )
    assert r.status_code == 401
    assert len((await session.execute(select(Click))).scalars().all()) == 0
