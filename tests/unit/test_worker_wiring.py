import worker.__main__ as w
from pydantic import SecretStr

from app.config import RabbitSettings, Settings


def _settings(queue_name: str = "advantage.delivery") -> Settings:
    return Settings(
        rabbit=RabbitSettings(
            url=SecretStr("amqp://guest:guest@localhost:5672/"), delivery_queue=queue_name
        )
    )


def test_import_creates_no_global_state():
    # импорт модуля не должен читать окружение и создавать broker
    assert not hasattr(w, "broker")
    assert not hasattr(w, "app")
    assert not hasattr(w, "settings")


def test_build_worker_wires_queue_from_settings():
    runtime = w.build_worker(_settings(queue_name="custom.queue"))
    assert runtime.queue.name == "custom.queue"
    assert runtime.queue.durable is True
    assert callable(runtime.deliver)


def test_build_worker_instances_are_independent():
    a = w.build_worker(_settings())
    b = w.build_worker(_settings())
    assert a.broker is not b.broker
    assert a.app is not b.app
    assert a.deliver is not b.deliver
