import asyncio
import datetime as dt
import json
import os
import time
import uuid

import httpx
import pytest

from app.api.auth import SIGNATURE_HEADER, TIMESTAMP_HEADER, compute_signature

pytestmark = pytest.mark.e2e

API = "http://localhost:8000"
STUB = "http://localhost:9000"
SECRET = os.environ.get("EP_API__SIGNING_SECRET", "local-dev-secret")

EVENT_TS = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


async def _post_signed(client: httpx.AsyncClient, path: str, payload: dict) -> httpx.Response:
    body = json.dumps(payload).encode()
    ts = str(int(time.time()))
    headers = {
        TIMESTAMP_HEADER: ts,
        SIGNATURE_HEADER: compute_signature(SECRET, ts, body),
        "Content-Type": "application/json",
    }
    return await client.post(f"{API}{path}", content=body, headers=headers)


async def _seen(client: httpx.AsyncClient) -> dict:
    return (await client.get(f"{STUB}/__seen")).json()


async def _wait_for_count(client, target: int, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = await _seen(client)
        if data["count"] >= target:
            return data
        await asyncio.sleep(0.2)
    return await _seen(client)


async def _assert_count_stays(client, count: int, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        assert (await _seen(client))["count"] == count
        await asyncio.sleep(0.2)


async def test_payment_before_click_delivers_joined_payload():
    ts = EVENT_TS.isoformat()
    # уникальный clid на каждый прогон: тест повторяем без пересоздания БД
    clid = f"e2e-{uuid.uuid4().hex[:12]}"
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await _post_signed(c, "/payments", {"clid": clid, "payout": 5.0, "ts": ts})
        assert r.status_code == 200
        # платёж без клика держится: за окно нескольких relay-циклов доставки нет
        await _assert_count_stays(c, count=0, seconds=2.0)

        r = await _post_signed(
            c, "/clicks", {"clid": clid, "ad_id": 1, "click_spend": 2.0, "ts": ts}
        )
        assert r.status_code == 200

        data = await _wait_for_count(c, target=1)
        assert data["count"] == 1

        item = data["items"][0]
        assert item["clid"] == clid
        assert item["payout"] == 5.0
        assert item["click_spend"] == 2.0
        assert item["payout_currency"] == "USD"
        assert item["click_spend_currency"] == "USD"
        assert dt.datetime.fromisoformat(item["click_ts"]) == EVENT_TS
        assert dt.datetime.fromisoformat(item["payment_ts"]) == EVENT_TS


async def test_unsigned_request_rejected():
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.post(
            f"{API}/payments",
            json={"clid": "e2e-unsigned", "payout": 5.0, "ts": EVENT_TS.isoformat()},
        )
        assert r.status_code == 401
