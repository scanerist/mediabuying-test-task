import httpx
import pytest
import respx
from pydantic import SecretStr

from app.config import AdVantageSettings
from app.delivery.advantage_client import AdVantageClient, AdVantageError

CFG = AdVantageSettings(base_url="https://adv.test/api/v3/click/", token=SecretStr("tok"))
PAYLOAD = {"clid": "c1", "payout": 5.0}


@respx.mock
async def test_send_success_sets_bearer():
    route = respx.post("https://adv.test/api/v3/click/").mock(
        return_value=httpx.Response(200)
    )
    async with AdVantageClient(CFG) as client:
        await client.send(PAYLOAD)
    assert route.called
    assert route.calls.last.request.headers["Authorization"] == "Bearer tok"


@respx.mock
async def test_send_non_200_raises():
    respx.post("https://adv.test/api/v3/click/").mock(
        return_value=httpx.Response(500)
    )
    async with AdVantageClient(CFG) as client:
        with pytest.raises(AdVantageError):
            await client.send(PAYLOAD)
