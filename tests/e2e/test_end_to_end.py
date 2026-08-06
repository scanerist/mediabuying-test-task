import asyncio

import httpx
import pytest

pytestmark = pytest.mark.e2e

API = "http://localhost:8000"
STUB = "http://localhost:9000"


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
        await c.post(f"{API}/payments", json={"clid": "e2e1", "payout": 5.0, "ts": ts})
        await asyncio.sleep(2)
        assert (await c.get(f"{STUB}/__seen")).json()["count"] == 0

        await c.post(
            f"{API}/clicks", json={"clid": "e2e1", "ad_id": 1, "click_spend": 2.0, "ts": ts}
        )
        count = await _wait_seen(c, target=1)
        assert count >= 1
