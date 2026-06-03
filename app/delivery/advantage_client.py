from __future__ import annotations

import httpx

from app.config import AdVantageSettings


class AdVantageError(RuntimeError):
    pass


class AdVantageClient:
    def __init__(self, cfg: AdVantageSettings) -> None:
        self._cfg = cfg
        self._client = httpx.AsyncClient(
            timeout=cfg.timeout_seconds,
            headers={"Authorization": f"Bearer {cfg.token.get_secret_value()}"},
        )

    async def __aenter__(self) -> AdVantageClient:
        return self

    async def __aexit__(self, *exc) -> None:
        await self._client.aclose()

    async def send(self, payload: dict) -> None:
        try:
            resp = await self._client.post(self._cfg.base_url, json=payload)
        except httpx.HTTPError as e:
            raise AdVantageError(f"network error: {e}") from e
        if resp.status_code != 200:
            raise AdVantageError(f"status {resp.status_code}")
