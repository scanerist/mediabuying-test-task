import datetime as dt

from sqlalchemy import BigInteger, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.constants import OutboxStatus
from app.db.base import Base


def _now_col() -> Mapped[dt.datetime]:
    return mapped_column(TIMESTAMP(timezone=True), server_default=func.now())


class Click(Base):
    __tablename__ = "clicks"

    clid: Mapped[str] = mapped_column(String, primary_key=True)
    ad_id: Mapped[int] = mapped_column(BigInteger)
    click_spend: Mapped[float] = mapped_column(Numeric(18, 6))
    click_ts: Mapped[dt.datetime] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[dt.datetime] = _now_col()


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("clid", "ts", name="uq_payment_clid_ts"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    clid: Mapped[str] = mapped_column(String, index=True)
    ts: Mapped[dt.datetime] = mapped_column(TIMESTAMP(timezone=True))
    payout: Mapped[float] = mapped_column(Numeric(18, 6))
    created_at: Mapped[dt.datetime] = _now_col()


class Outbox(Base):
    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("payments.id"), unique=True
    )
    payload: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String, default=OutboxStatus.PENDING, index=True)
    attempts: Mapped[int] = mapped_column(BigInteger, default=0)
    published_at: Mapped[dt.datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[dt.datetime] = _now_col()
    sent_at: Mapped[dt.datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
