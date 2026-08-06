# Event Processor

Приём S2S-кликов и покупок, объединение по `clid` и доставка объединённой
записи в AdVantage через transactional outbox. Выполнено как тестовое задание
(исходная постановка — `Тестовое задание PL.pdf`); архитектура и инварианты —
в [docs/design.md](docs/design.md), ключевые решения — в
[docs/decisions/](docs/decisions/), план — в [docs/plan.md](docs/plan.md).
Вход для coding-агентов — [AGENTS.md](AGENTS.md).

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
# 1) создать .env: секреты генерируются локально (готовых значений в шаблоне нет)
sh scripts/gen-env.sh

# 2) собрать образ (один раз)
docker build -t event-processor:latest .

# 3) поднять стек
docker compose up -d
```

Порядок поднятия: `postgres` + `rabbitmq` (по healthcheck) → `migrate`
(`alembic upgrade head`, разово) → `api`, `worker`, `advantage-stub`.
`advantage-stub` — отладочная замена AdVantage: входит в compose-профиль
`local`, который включён в `.env`-шаблоне (`COMPOSE_PROFILES=local`);
в окружении с реальным AdVantage просто уберите эту строку из `.env`.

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
| postgres       | localhost:5432                 | event_processor / пароль из `.env`  |

Все порты привязаны к `127.0.0.1` — наружу локальный стек ничего не публикует.

## Аутентификация ingestion API

`POST /clicks` и `POST /payments` принимают только подписанные запросы:

- `X-Timestamp` — unix-время отправки (секунды); допустимое отклонение —
  `EP_API__SIGNATURE_TOLERANCE_SECONDS` (по умолчанию 300);
- `X-Signature` — `HMAC-SHA256(secret, "{timestamp}.{raw_body}")` в hex,
  секрет — `EP_API__SIGNING_SECRET`.

Запросы без подписи, с неверной подписью или устаревшим timestamp получают `401`
и не записываются. `/health` и `/docs` открыты.

## Конфигурация

Все настройки читаются из переменных окружения с префиксом `EP_` (вложенность —
через `__`); шаблон со значениями для локального стека — `.env.example`.
Значения валидируются при создании настроек: диапазоны, формат валют и уровень
логирования проверяются сразу, неизвестная `EP_*`-переменная (опечатка) — ошибка
старта. Обязательные секреты проверяются при запуске сервиса: API требует
`EP_DB__PASSWORD` и `EP_API__SIGNING_SECRET`, worker — `EP_DB__PASSWORD` и
`EP_ADVANTAGE__TOKEN`.

| Группа | Ключи | Когда менять |
|---|---|---|
| `EP_DB__*` | host, port, user, password, name | параметры PostgreSQL окружения |
| `EP_API__*` | signing_secret, signature_tolerance_seconds | секрет HMAC-подписи; допуск времени — при рассинхроне часов у отправителей |
| `EP_RABBIT__*` | url, delivery_queue | адрес брокера; имя очереди — при совместном брокере |
| `EP_ADVANTAGE__*` | base_url, token, timeout_seconds | реальный AdVantage вместо stub; таймаут — при медленной сети |
| `EP_CURRENCY__*` | click_spend_currency, payout_currency | валюты исходящего payload (ISO 4217) |
| `EP_WORKER__*` | интервалы relay/reconciler/metrics, размеры батчей, порог алерта | тюнинг пропускной способности и восстановления; дефолты подходят для локального стека |
| `EP_LOG_LEVEL` | — | детализация логов (`DEBUG` при отладке) |

## Демо-сценарий

```bash
SECRET=$(grep '^EP_API__SIGNING_SECRET=' .env | cut -d= -f2-)

sign() {  # sign <json-body> -> печатает заголовки для curl
  TS=$(date +%s)
  SIG=$(printf '%s.%s' "$TS" "$1" | openssl dgst -sha256 -hmac "$SECRET" -r | cut -d' ' -f1)
  echo "-H X-Timestamp:$TS -H X-Signature:$SIG"
}

# 1) покупка приходит раньше клика — держится, в AdVantage пока ничего
BODY='{"clid":"u1","payout":5.0,"ts":"2026-06-03T10:00:00Z"}'
curl -s -X POST localhost:8000/payments -H 'Content-Type: application/json' $(sign "$BODY") -d "$BODY"
curl -s localhost:9000/__seen     # count: 0

# 2) приходит клик — покупка доливается и уезжает в AdVantage(stub)
BODY='{"clid":"u1","ad_id":1,"click_spend":2.0,"ts":"2026-06-03T10:00:00Z"}'
curl -s -X POST localhost:8000/clicks -H 'Content-Type: application/json' $(sign "$BODY") -d "$BODY"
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

## Проверки и тесты

Все команды обслуживания собраны в `Makefile` (`make help` — полный список):

```bash
make install           # зависимости из lockfile (uv sync --frozen)
make lint              # ruff check + проверка форматирования
make typecheck         # ty
make test              # unit — без Docker
make test-integration  # integration — testcontainers поднимет Postgres (нужен Docker)
make test-all          # unit + integration с coverage-отчётом
make test-e2e          # e2e — при поднятом `docker compose up -d`
make test-e2e-local    # полный e2e-цикл: сборка образа, up, тесты, down -v
make check             # lint + typecheck + unit: быстрый гейт перед push
```

Без `make` те же команды доступны напрямую через `uv run ruff|ty|pytest ...`.

### CI

GitHub Actions (`.github/workflows/ci.yml`) запускается на каждый push в `master`
и pull request: lint + typecheck, unit- и integration-тесты с coverage-артефактами,
затем e2e — сборка Docker-образа и прогон против полного compose-стека.

## Обновление базовых образов

Базовые образы в `Dockerfile` и `docker-compose.yml` закреплены по immutable
digest; человекочитаемый тег указан в комментарии рядом с каждой ссылкой.
Порядок обновления:

```bash
# 1) получить digest нужного тега
docker buildx imagetools inspect python:3.13-slim-bookworm

# 2) заменить sha256-ссылку и комментарий с тегом в Dockerfile / docker-compose.yml

# 3) проверить сборку и стек
docker build -t event-processor:latest .
docker compose up -d && make test-e2e
```

Обновление digest — обычное изменение через pull request и ревью, вместе
с зелёным CI.


## Структура

```
app/        API, доменный джойн+дедуп, БД-модели, доставка (relay/consumer/reconciler), конфиг
worker/     entrypoint воркера (relay + FastStream consumer + reconciler + метрика)
advantage_stub/  stub AdVantage для локального прогона/e2e
alembic/    миграции
tests/      unit / integration / e2e
docs/       design.md (архитектура и инварианты), plan.md (план), decisions/ (ADR)
```

## Лицензия и контакты

Код — под [MIT](LICENSE). Вопросы — aliyevm28@gmail.com; об уязвимостях —
приватно, см. [SECURITY.md](SECURITY.md).
