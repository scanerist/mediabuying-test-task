import datetime as dt
from decimal import Decimal
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field

CLID_MAX_LENGTH = 64

Clid = Annotated[str, Field(min_length=1, max_length=CLID_MAX_LENGTH)]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=6)]


class ClickIn(BaseModel):
    clid: Clid
    ad_id: Annotated[int, Field(ge=1)]
    click_spend: Money
    ts: AwareDatetime


class PaymentIn(BaseModel):
    clid: Clid
    payout: Money
    ts: AwareDatetime


class AdVantagePayload(BaseModel):
    clid: str
    payout: float
    click_spend: float
    click_ts: dt.datetime
    payment_ts: dt.datetime
    payout_currency: str
    click_spend_currency: str
