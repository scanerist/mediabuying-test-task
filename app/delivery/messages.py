from pydantic import BaseModel


class DeliveryMessage(BaseModel):
    outbox_id: int
    payload: dict
