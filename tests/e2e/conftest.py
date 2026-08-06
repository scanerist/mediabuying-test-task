import httpx
import pytest

STUB = "http://localhost:9000"


@pytest.fixture(autouse=True)
async def reset_stub() -> None:
    async with httpx.AsyncClient(timeout=5.0) as c:
        await c.post(f"{STUB}/__reset")
