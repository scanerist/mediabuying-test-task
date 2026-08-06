import asyncio
import contextlib
import logging

from faststream import FastStream
from faststream.middlewares.acknowledgement.config import AckPolicy
from faststream.rabbit import RabbitBroker, RabbitQueue

from app.config import get_settings, setup_logging
from app.db.base import get_sessionmaker
from app.delivery.advantage_client import AdVantageClient
from app.delivery.consumer import handle_delivery
from app.delivery.messages import DeliveryMessage
from app.delivery.metrics import log_failing_deliveries, log_held_payments
from app.delivery.reconciler import reconcile_once
from app.delivery.relay import relay_once
from app.domain.processor import enqueue_joinable

logger = logging.getLogger("event_processor.worker")

settings = get_settings()
broker = RabbitBroker(settings.rabbit.url.get_secret_value())
app = FastStream(broker)

delivery_queue = RabbitQueue(settings.rabbit.delivery_queue, durable=True)
publisher = broker.publisher(delivery_queue)

_background_tasks: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


class BrokerPublisher:
    async def publish(self, message: DeliveryMessage) -> None:
        await publisher.publish(message)


@broker.subscriber(delivery_queue, ack_policy=AckPolicy.REJECT_ON_ERROR)
async def deliver(message: DeliveryMessage) -> None:
    async with get_sessionmaker()() as session, AdVantageClient(settings.advantage) as client:
        await handle_delivery(message, session, client)
        await session.commit()


async def relay_loop() -> None:
    pub = BrokerPublisher()
    while True:
        try:
            async with get_sessionmaker()() as session:
                n = await relay_once(session, pub, settings.worker.relay_batch_size)
                await session.commit()
            if n == 0:
                await asyncio.sleep(settings.worker.relay_poll_interval_seconds)
        except Exception:
            logger.exception("relay_loop iteration failed")
            await asyncio.sleep(settings.worker.relay_poll_interval_seconds)


async def reconciler_loop() -> None:
    while True:
        try:
            async with get_sessionmaker()() as session:
                await reconcile_once(session, settings.worker.reconciler_stuck_after_seconds)
                await enqueue_joinable(
                    session, settings.currency, limit=settings.worker.joinable_batch_size
                )
                await session.commit()
        except Exception:
            logger.exception("reconciler_loop iteration failed")
        await asyncio.sleep(settings.worker.reconciler_interval_seconds)


async def metrics_loop() -> None:
    while True:
        try:
            async with get_sessionmaker()() as session:
                await log_held_payments(session)
                await log_failing_deliveries(session, settings.worker.alert_after_attempts)
        except Exception:
            logger.exception("metrics_loop iteration failed")
        await asyncio.sleep(settings.worker.metrics_interval_seconds)


@app.after_startup
async def _start_background() -> None:
    _spawn(relay_loop())
    _spawn(reconciler_loop())
    _spawn(metrics_loop())


if __name__ == "__main__":
    setup_logging()
    settings.require_secrets("db.password", "advantage.token")
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(app.run())
