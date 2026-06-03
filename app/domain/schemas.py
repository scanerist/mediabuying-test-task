import datetime as dt

from pydantic import BaseModel


class ClickIn(BaseModel):
    clid: str
    ad_id: int
    click_spend: float
    ts: dt.datetime


class PaymentIn(BaseModel):
    clid: str
    payout: float
    ts: dt.datetime


class AdVantagePayload(BaseModel):
    clid: str
    payout: float
    click_spend: float
    click_ts: dt.datetime
    payment_ts: dt.datetime
    payout_currency: str
    click_spend_currency: str
