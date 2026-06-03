from pydantic import BaseModel


class DeliveryMessage(BaseModel):
    outbox_id: int
    payment_id: int
    payload: dict
