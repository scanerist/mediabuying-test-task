import hashlib
import hmac
import logging
import time

from fastapi import HTTPException, Request, status

from app.config import get_settings

logger = logging.getLogger("event_processor.auth")

TIMESTAMP_HEADER = "X-Timestamp"
SIGNATURE_HEADER = "X-Signature"


def compute_signature(secret: str, timestamp: str, body: bytes) -> str:
    return hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()


async def require_signature(request: Request) -> None:
    cfg = get_settings().api
    secret = cfg.signing_secret.get_secret_value()
    if not secret:
        logger.error("EP_API__SIGNING_SECRET is not configured; rejecting request")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "signature verification is not configured"
        )

    timestamp = request.headers.get(TIMESTAMP_HEADER)
    signature = request.headers.get(SIGNATURE_HEADER)
    if not timestamp or not signature:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing signature headers")

    try:
        ts_value = float(timestamp)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid timestamp") from None
    if abs(time.time() - ts_value) > cfg.signature_tolerance_seconds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "timestamp outside tolerance")

    body = await request.body()
    expected = compute_signature(secret, timestamp, body)
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid signature")
