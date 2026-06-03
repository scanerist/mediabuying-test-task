from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import CurrencySettings
from app.db.models import Click, Outbox, Payment
from app.domain.schemas import AdVantagePayload, ClickIn, PaymentIn


def build_payload(click: Click, payment: Payment, cur: CurrencySettings) -> dict:
    return AdVantagePayload(
        clid=click.clid,
        payout=float(payment.payout),
        click_spend=float(click.click_spend),
        click_ts=click.click_ts,
        payment_ts=payment.ts,
        payout_currency=cur.payout_currency,
        click_spend_currency=cur.click_spend_currency,
    ).model_dump(mode="json")


async def _enqueue(session: AsyncSession, click: Click, payment: Payment,
                   cur: CurrencySettings) -> None:
    stmt = (
        insert(Outbox)
        .values(payment_id=payment.id, payload=build_payload(click, payment, cur))
        .on_conflict_do_nothing(index_elements=["payment_id"])
    )
    await session.execute(stmt)


async def process_click(session: AsyncSession, data: ClickIn,
                        cur: CurrencySettings) -> None:
    res = await session.execute(
        insert(Click)
        .values(
            clid=data.clid, ad_id=data.ad_id,
            click_spend=data.click_spend, click_ts=data.ts,
        )
        .on_conflict_do_nothing(index_elements=["clid"])
        .returning(Click.clid)
    )
    inserted = res.scalar_one_or_none()
    if inserted is None:
        return

    click = (await session.execute(
        select(Click).where(Click.clid == data.clid)
    )).scalar_one()

    payments = (await session.execute(
        select(Payment).where(Payment.clid == data.clid)
    )).scalars().all()
    for p in payments:
        await _enqueue(session, click, p, cur)


async def process_payment(session: AsyncSession, data: PaymentIn,
                          cur: CurrencySettings) -> None:
    res = await session.execute(
        insert(Payment)
        .values(clid=data.clid, ts=data.ts, payout=data.payout)
        .on_conflict_do_nothing(index_elements=["clid", "ts"])
        .returning(Payment.id)
    )
    payment_id = res.scalar_one_or_none()
    if payment_id is None:
        return

    click = (await session.execute(
        select(Click).where(Click.clid == data.clid)
    )).scalar_one_or_none()
    if click is None:
        return

    payment = (await session.execute(
        select(Payment).where(Payment.id == payment_id)
    )).scalar_one()
    await _enqueue(session, click, payment, cur)


async def enqueue_joinable(
    session: AsyncSession, cur: CurrencySettings, limit: int = 500
) -> int:
    rows = (
        await session.execute(
            select(Payment, Click)
            .join(Click, Click.clid == Payment.clid)
            .outerjoin(Outbox, Outbox.payment_id == Payment.id)
            .where(Outbox.id.is_(None))
            .order_by(Payment.id)
            .limit(limit)
        )
    ).all()
    for payment, click in rows:
        await _enqueue(session, click, payment, cur)
    return len(rows)
