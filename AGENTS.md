# Вход для coding-агентов

## Что это

Event Processor: приём S2S-кликов и покупок, join по `clid`, доставка
объединённой записи в AdVantage через transactional outbox. Маршрут по смыслу:
`README.md` (запуск, команды) → `docs/design.md` (архитектура, инварианты и
какие тесты их защищают) → `docs/decisions/` (почему так) → `docs/plan.md`
(что дальше).

## Карта кода

- `app/api/` — HTTP-приём и HMAC-аутентификация (`auth.py`)
- `app/domain/` — join, дедупликация, схемы входа (`processor.py`, `schemas.py`)
- `app/delivery/` — relay / consumer / reconciler / HTTP-клиент AdVantage
- `app/config.py` — все настройки (`EP_*`), валидация, обязательные секреты
- `worker/__main__.py` — entrypoint фоновых циклов
- `alembic/versions/` — миграции; `tests/{unit,integration,e2e}` — тесты

## Обязательные проверки

Перед сдачей изменения — `make check` (ruff + ty + unit). Затем по зоне
изменения: `make test-integration` (нужен Docker; на Windows —
`TESTCONTAINERS_RYUK_DISABLED=true`), для изменений доставки/compose —
пересобрать образ и `make test-e2e` при поднятом стеке. CI гоняет всё то же.

## Критичные правила

- Инварианты из `docs/design.md` (таблица «Инварианты и тесты») не ослаблять;
  изменение любого из них — через изменение соответствующего теста осознанно.
- Ключи дедупликации и статусы outbox — см. ADR; менять только с новым ADR.
- Money — только `Decimal`/`Numeric`, не float; валидация входа на границе API
  дублируется CHECK-констрейнтами БД (менять синхронно + миграция).
- Секреты не логировать и не коммитить; конфиг — только через `EP_*`-переменные
  (новую настройку добавить в `Settings`, `.env.example` и README-таблицу).
- Каждое изменение поведения сопровождается тестом на своём слое.

## Известные грабли

- Порядок баз в тестах: integration создаёт схему через `create_all`, реальная
  БД — через alembic; констрейнты добавлять и в модели, и в миграцию.
- `get_settings()` кэширован (`lru_cache`) — в тестах после смены env вызывать
  `get_settings.cache_clear()`.
- E2E требует пересобранного образа: `docker build -t event-processor:latest .`.
