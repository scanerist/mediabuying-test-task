from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import require_signature
from app.config import get_settings
from app.db.base import get_sessionmaker
from app.domain.processor import process_click, process_payment
from app.domain.schemas import ClickIn, PaymentIn

router = APIRouter(dependencies=[Depends(require_signature)])


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session


@router.post("/clicks")
async def post_click(data: ClickIn, session: AsyncSession = Depends(get_session)) -> dict:
    await process_click(session, data, get_settings().currency)
    await session.commit()
    return {"status": "ok"}


@router.post("/payments")
async def post_payment(data: PaymentIn, session: AsyncSession = Depends(get_session)) -> dict:
    await process_payment(session, data, get_settings().currency)
    await session.commit()
    return {"status": "ok"}
