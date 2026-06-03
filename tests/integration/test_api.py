import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.routes import get_session
from app.db.models import Click, Outbox
from app.main import app


@pytest_asyncio.fixture
async def client(session):
    maker = async_sessionmaker(session.bind, expire_on_commit=False)

    async def _override():
        async with maker() as s:
            yield s

    app.dependency_overrides[get_session] = _override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        yield c
    app.dependency_overrides.clear()


async def test_post_click_then_payment_flow(client, session):
    ts = "2026-01-01T00:00:00Z"
    r1 = await client.post(
        "/clicks", json={"clid": "c1", "ad_id": 1, "click_spend": 2.0, "ts": ts}
    )
    assert r1.status_code == 200
    r2 = await client.post("/payments", json={"clid": "c1", "payout": 5.0, "ts": ts})
    assert r2.status_code == 200

    assert len((await session.execute(select(Click))).scalars().all()) == 1
    assert len((await session.execute(select(Outbox))).scalars().all()) == 1


async def test_post_click_invalid_returns_422(client):
    r = await client.post("/clicks", json={"clid": "c1"})
    assert r.status_code == 422
