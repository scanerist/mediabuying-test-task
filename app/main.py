from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.config import get_settings, setup_logging


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    get_settings().require_secrets("db.password", "api.signing_secret")
    yield


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(title="Event Processor", lifespan=_lifespan)
    app.include_router(router)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
