import asyncio
import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass

from faststream import FastStream
from faststream.middlewares.acknowledgement.config import AckPolicy
from faststream.rabbit import RabbitBroker, RabbitQueue

from app.config import Settings, get_settings, setup_logging
from app.db.base import get_sessionmaker
from app.delivery.advantage_client import AdVantageClient
from app.delivery.consumer import handle_delivery
from app.delivery.messages import DeliveryMessage
from app.delivery.metrics import log_failing_deliveries, log_held_payments
from app.delivery.reconciler import reconcile_once
from app.delivery.relay import relay_once
from app.domain.processor import enqueue_joinable

logger = logging.getLogger("event_processor.worker")

_background_tasks: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


class BrokerPublisher:
    def __init__(self, publisher) -> None:
        self._publisher = publisher

    async def publish(self, message: DeliveryMessage) -> None:
        await self._publisher.publish(message)


async def relay_loop(settings: Settings, publisher: BrokerPublisher) -> None:
    while True:
        try:
            async with get_sessionmaker()() as session:
                n = await relay_once(session, publisher, settings.worker.relay_batch_size)
                await session.commit()
            if n == 0:
                await asyncio.sleep(settings.worker.relay_poll_interval_seconds)
        except Exception:
            logger.exception("relay_loop iteration failed")
            await asyncio.sleep(settings.worker.relay_poll_interval_seconds)


async def reconciler_loop(settings: Settings) -> None:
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


async def metrics_loop(settings: Settings) -> None:
    while True:
        try:
            async with get_sessionmaker()() as session:
                await log_held_payments(session)
                await log_failing_deliveries(session, settings.worker.alert_after_attempts)
        except Exception:
            logger.exception("metrics_loop iteration failed")
        await asyncio.sleep(settings.worker.metrics_interval_seconds)


@dataclass(frozen=True)
class WorkerRuntime:
    """Собранный worker: всё создаётся фабрикой, без глобального состояния."""

    app: FastStream
    broker: RabbitBroker
    queue: RabbitQueue
    deliver: Callable


def build_worker(settings: Settings) -> WorkerRuntime:
    broker = RabbitBroker(settings.rabbit.url.get_secret_value())
    app = FastStream(broker)
    queue = RabbitQueue(settings.rabbit.delivery_queue, durable=True)
    publisher = broker.publisher(queue)

    @broker.subscriber(queue, ack_policy=AckPolicy.REJECT_ON_ERROR)
    async def deliver(message: DeliveryMessage) -> None:
        async with get_sessionmaker()() as session, AdVantageClient(settings.advantage) as client:
            await handle_delivery(message, session, client)
            await session.commit()

    @app.after_startup
    async def _start_background() -> None:
        _spawn(relay_loop(settings, BrokerPublisher(publisher)))
        _spawn(reconciler_loop(settings))
        _spawn(metrics_loop(settings))

    return WorkerRuntime(app=app, broker=broker, queue=queue, deliver=deliver)


def main() -> None:
    setup_logging()
    settings = get_settings()
    settings.require_secrets("db.password", "advantage.token")
    runtime = build_worker(settings)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(runtime.app.run())


if __name__ == "__main__":
    main()
