import json
import time

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.auth import SIGNATURE_HEADER, TIMESTAMP_HEADER, compute_signature
from app.config import get_settings
from app.main import app

SECRET = "test-secret"
BODY = json.dumps({"clid": "c1", "ad_id": 1, "click_spend": 2.0, "ts": "2026-01-01T00:00:00Z"})


def _headers(body: str, secret: str = SECRET, ts: str | None = None) -> dict[str, str]:
    ts = ts if ts is not None else str(int(time.time()))
    return {
        TIMESTAMP_HEADER: ts,
        SIGNATURE_HEADER: compute_signature(secret, ts, body.encode()),
        "Content-Type": "application/json",
    }


@pytest.fixture
def signing_secret(monkeypatch):
    monkeypatch.setenv("EP_API__SIGNING_SECRET", SECRET)
    get_settings.cache_clear()
    yield SECRET
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def client(signing_secret):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


def test_compute_signature_is_deterministic():
    sig = compute_signature("s", "123", b"body")
    assert sig == compute_signature("s", "123", b"body")
    assert sig != compute_signature("s", "124", b"body")
    assert sig != compute_signature("other", "123", b"body")


async def test_missing_headers_rejected(client):
    r = await client.post("/clicks", content=BODY, headers={"Content-Type": "application/json"})
    assert r.status_code == 401


async def test_wrong_signature_rejected(client):
    headers = _headers(BODY, secret="wrong-secret")
    r = await client.post("/clicks", content=BODY, headers=headers)
    assert r.status_code == 401


async def test_tampered_body_rejected(client):
    headers = _headers(BODY)
    tampered = BODY.replace('"clid": "c1"', '"clid": "c2"')
    r = await client.post("/clicks", content=tampered, headers=headers)
    assert r.status_code == 401


async def test_stale_timestamp_rejected(client):
    stale = str(int(time.time()) - 3600)
    r = await client.post("/clicks", content=BODY, headers=_headers(BODY, ts=stale))
    assert r.status_code == 401


async def test_garbage_timestamp_rejected(client):
    r = await client.post("/clicks", content=BODY, headers=_headers(BODY, ts="not-a-number"))
    assert r.status_code == 401


async def test_unconfigured_secret_rejects_with_503(monkeypatch):
    monkeypatch.setenv("EP_API__SIGNING_SECRET", "")
    get_settings.cache_clear()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://t") as c:
            r = await c.post("/clicks", content=BODY, headers=_headers(BODY))
        assert r.status_code == 503
    finally:
        get_settings.cache_clear()
