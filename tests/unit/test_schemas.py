import datetime as dt

import pytest
from pydantic import ValidationError

from app.domain.schemas import AdVantagePayload, ClickIn, PaymentIn


def test_click_in_parses():
    c = ClickIn.model_validate(
        {"clid": "c1", "ad_id": 7, "click_spend": 1.5, "ts": "2026-01-01T00:00:00Z"}
    )
    assert c.ad_id == 7
    assert c.ts.tzinfo is not None


def test_payment_in_rejects_missing_field():
    with pytest.raises(ValidationError):
        PaymentIn.model_validate({"clid": "c1", "ts": "2026-01-01T00:00:00Z"})


def test_advantage_payload_json_roundtrip():
    p = AdVantagePayload(
        clid="c1",
        payout=5.0,
        click_spend=2.0,
        click_ts=dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc),
        payment_ts=dt.datetime(2026, 1, 2, tzinfo=dt.timezone.utc),
        payout_currency="USD",
        click_spend_currency="EUR",
    )
    d = p.model_dump(mode="json")
    assert d["payout_currency"] == "USD"
    assert isinstance(d["click_ts"], str)
