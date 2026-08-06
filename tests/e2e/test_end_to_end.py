import asyncio
import json
import os
import time

import httpx
import pytest

from app.api.auth import SIGNATURE_HEADER, TIMESTAMP_HEADER, compute_signature

pytestmark = pytest.mark.e2e

API = "http://localhost:8000"
STUB = "http://localhost:9000"
SECRET = os.environ.get("EP_API__SIGNING_SECRET", "local-dev-secret")


async def _post_signed(client: httpx.AsyncClient, path: str, payload: dict) -> httpx.Response:
    body = json.dumps(payload).encode()
    ts = str(int(time.time()))
    headers = {
        TIMESTAMP_HEADER: ts,
        SIGNATURE_HEADER: compute_signature(SECRET, ts, body),
        "Content-Type": "application/json",
    }
    return await client.post(f"{API}{path}", content=body, headers=headers)


async def _wait_seen(client, target: int, timeout: float = 15.0) -> int:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        r = await client.get(f"{STUB}/__seen")
        if r.json()["count"] >= target:
            return r.json()["count"]
        await asyncio.sleep(0.5)
    return (await client.get(f"{STUB}/__seen")).json()["count"]


async def test_payment_before_click_delivers_after_click():
    ts = "2026-03-01T00:00:00Z"
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await _post_signed(c, "/payments", {"clid": "e2e1", "payout": 5.0, "ts": ts})
        assert r.status_code == 200
        await asyncio.sleep(2)
        assert (await c.get(f"{STUB}/__seen")).json()["count"] == 0

        r = await _post_signed(
            c, "/clicks", {"clid": "e2e1", "ad_id": 1, "click_spend": 2.0, "ts": ts}
        )
        assert r.status_code == 200
        count = await _wait_seen(c, target=1)
        assert count >= 1


async def test_unsigned_request_rejected():
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.post(
            f"{API}/payments",
            json={"clid": "e2e-unsigned", "payout": 5.0, "ts": "2026-03-01T00:00:00Z"},
        )
        assert r.status_code == 401
