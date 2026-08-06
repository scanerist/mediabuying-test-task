# Event Processor — дизайн

Исходное задание — `Тестовое задание PL.pdf` в корне репозитория; этот документ —
его инженерная интерпретация и описание фактически реализованной системы.

## Задача

Принимать S2S-события двух типов — клики и покупки (payments) — связывать их по
`clid` и доставлять объединённую запись во внешнюю систему AdVantage. События
приходят в произвольном порядке: покупка может прийти раньше своего клика.
Потерять покупку нельзя; дубли на входе — норма (S2S-ретраи), дублировать
доставку одной покупки нельзя.

## Архитектура

```
клиент ──POST /clicks, /payments (HMAC)──▶ api (FastAPI)
                                            │ INSERT + join в одной транзакции
                                            ▼
                                        PostgreSQL
                                 clicks / payments / outbox
                                            ▲
        worker ── relay: PENDING→PUBLISHED ─┘
          │            │
          │            └──▶ RabbitMQ (advantage.delivery)
          │                     │
          ├── consumer: HTTP POST ──▶ AdVantage (stub локально)
          │        └── успех: PUBLISHED→SENT; ошибка: attempts+1, requeue
          ├── reconciler: зависшие PUBLISHED → PENDING; доливка пропущенных join
          └── metrics: лог held payments / failing deliveries
```

Компоненты: `app/api` — приём и аутентификация; `app/domain` — join и дедупликация;
`app/delivery` — relay, consumer, reconciler, HTTP-клиент; `worker/` — entrypoint
фоновых циклов; `advantage_stub/` — локальная замена AdVantage.

## Модель данных

- `clicks` — PK `clid`: один клик на идентификатор, повтор игнорируется.
- `payments` — суррогатный `id`, уникальность `(clid, ts)`: у одного клика может
  быть несколько покупок в разные моменты времени, точный повтор — дубль.
- `outbox` — уникальный `payment_id`: не более одной доставки на покупку;
  `status` ∈ `pending | published | sent`, `attempts`, `last_error`,
  `published_at`, `sent_at`.

Денежные значения — `Numeric(18,6)`; CHECK-констрейнты дублируют валидацию API
(неотрицательные суммы, положительный `ad_id`, непустой `clid` ≤ 64). Обоснование
ключей — [ADR-0002](decisions/0002-dedup-keys.md).

## Поток доставки

Запись в `outbox` создаётся в той же транзакции, что и доменные строки
(transactional outbox, [ADR-0001](decisions/0001-transactional-outbox.md)).
Relay забирает `PENDING` батчами под `FOR UPDATE SKIP LOCKED`, публикует в
RabbitMQ и помечает `PUBLISHED`. Consumer шлёт payload в AdVantage: успех —
`SENT`; ошибка — инкремент `attempts`, `last_error`, reject → requeue.
Reconciler возвращает зависшие `PUBLISHED` (старше порога) в `PENDING` и
доливает пропущенные join'ы (`enqueue_joinable`) — страховка от гонки
click/payment между транзакциями.

Семантика доставки — **at-least-once**: AdVantage может получить повтор
(например, если consumer упал между отправкой и коммитом статуса); дедупликация
на принимающей стороне за пределами системы.

## Инварианты и защищающие их тесты

| Инвариант | Тест |
|---|---|
| Повторный клик по `clid` игнорируется, первый выигрывает | `tests/integration/test_processor.py::test_repeated_click_ignored` |
| Покупка-дубль `(clid, ts)` не создаёт второй доставки | `test_processor.py::test_duplicate_payment_ignored`, `test_models.py::test_payment_dedup_by_clid_ts` |
| Покупка раньше клика — держится и доливается при клике | `test_processor.py::test_late_click_backfills_multiple_payments`, `tests/e2e/test_end_to_end.py` |
| Не более одного outbox на покупку (idempotent enqueue) | `test_processor.py::test_enqueue_joinable_idempotent` |
| Пропущенный join восстанавливается reconciler'ом | `test_processor.py::test_enqueue_joinable_recovers_unmatched_payment` |
| Зависшие `PUBLISHED` возвращаются в `PENDING`, свежие — нет | `tests/integration/test_reconciler.py` |
| Relay публикует только `PENDING` и не трогает `PUBLISHED` | `tests/integration/test_relay.py` |
| Ошибка AdVantage: `attempts`+1, статус не `SENT`, исключение проброшено | `tests/integration/test_consumer.py` |
| Неподписанный/просроченный запрос отклоняется и не пишется | `tests/unit/test_auth.py`, `tests/integration/test_api.py` |
| Некорректные суммы/`clid`/`ts` отклоняются на границе | `tests/unit/test_schemas.py` |

## Границы системы

- Аутентификация ingestion — HMAC-подпись тела с timestamp (см. README).
- Валюты payload задаются конфигурацией, не событием.
- Ретеншн, партиционирование и rate limiting за рамками задания.
