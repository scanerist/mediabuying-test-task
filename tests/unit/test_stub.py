from httpx import ASGITransport, AsyncClient

from advantage_stub.main import app


async def test_stub_returns_200_and_records():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        await c.post("/__reset")
        r = await c.post(
            "/api/v3/click/", json={"clid": "c1"}, headers={"Authorization": "Bearer x"}
        )
        assert r.status_code == 200
        seen = await c.get("/__seen")
        assert seen.json()["count"] == 1


async def test_stub_reset_clears_seen():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        await c.post("/api/v3/click/", json={"clid": "c2"})
        r = await c.post("/__reset")
        assert r.status_code == 200
        seen = await c.get("/__seen")
        assert seen.json() == {"count": 0, "items": []}
