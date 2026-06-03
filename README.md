## Стек

Python 3.13 · FastAPI · SQLAlchemy 2.0 (async) + asyncpg · Alembic · PostgreSQL ·
FastStream + RabbitMQ · httpx · pydantic-settings · uv · pytest + testcontainers ·
ruff + ty.

## Требования

- Docker + docker compose v2
- (для тестов вне Docker) [uv](https://docs.astral.sh/uv/)

## Запуск

Образ собирается отдельно, compose использует готовый образ (без `build:`).

```bash
# 1) собрать образ (один раз)
docker build -t event-processor:latest .                       

# 2) поднять стек
docker compose up -d
```

Порядок поднятия: `postgres` + `rabbitmq` (по healthcheck) → `migrate`
(`alembic upgrade head`, разово) → `api`, `worker`, `advantage-stub`.

Проверка:

```bash
docker compose ps                 # все running/healthy, migrate — exited (0)
curl -s localhost:8000/health     # {"status":"ok"}
```

### Сервисы и адреса

| Сервис         | Адрес                          | Назначение                          |
|----------------|--------------------------------|-------------------------------------|
| api            | http://localhost:8000          | приём кликов/покупок (`/docs` — Swagger) |
| advantage-stub | http://localhost:9000/__seen   | что реально «доставлено» в AdVantage |
| RabbitMQ UI    | http://localhost:15672         | guest / guest                       |
| postgres       | localhost:5432                 | event_processor / secret            |

## Демо-сценарий )

```bash
# 1) покупка приходит раньше клика — держится, в AdVantage пока ничего
curl -s -X POST localhost:8000/payments -H 'Content-Type: application/json' \
  -d '{"clid":"u1","payout":5.0,"ts":"2026-06-03T10:00:00Z"}'
curl -s localhost:9000/__seen     # count: 0

# 2) приходит клик — покупка доливается и уезжает в AdVantage(stub)
curl -s -X POST localhost:8000/clicks -H 'Content-Type: application/json' \
  -d '{"clid":"u1","ad_id":1,"click_spend":2.0,"ts":"2026-06-03T10:00:00Z"}'
sleep 2
curl -s localhost:9000/__seen     # count: 1 — объединённая запись с валютами
```

Логи доставки:

```bash
docker compose logs -f worker
```

## Остановка

```bash
docker compose down               # остановить
docker compose down -v            # + стереть данные Postgres
```

## Тесты

```bash
uv run pytest tests/unit -q          # unit — без Docker
uv run pytest tests/integration -q   # integration — testcontainers поднимет Postgres (нужен Docker)
uv run pytest -m e2e                 # e2e — при поднятом `docker compose up -d`
```


## Структура

```
app/        API, доменный джойн+дедуп, БД-модели, доставка (relay/consumer/reconciler), конфиг
worker/     entrypoint воркера (relay + FastStream consumer + reconciler + метрика)
advantage_stub/  stub AdVantage для локального прогона/e2e
alembic/    миграции
tests/      unit / integration / e2e
docs/       design.md (спека) + plan.md (план реализации)
```
