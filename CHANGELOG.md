# Changelog

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/),
версионирование — [SemVer](https://semver.org/lang/ru/).

## [0.1.0] — 2026-08-06

Первый версионированный срез: исходная реализация тестового задания
(июнь 2026) плюс укрепление по результатам внешнего аудита (2026-08-04).

### Добавлено

- Ядро: приём S2S-кликов и покупок, join+дедупликация по `clid`,
  transactional outbox, relay → RabbitMQ → consumer → AdVantage,
  reconciler отставших записей, Prometheus-метрики.
- HMAC-подпись ingestion-эндпоинтов; строгая валидация входа
  (`Decimal`, границы значений) с дублирующими CHECK-констрейнтами в БД.
- CI (GitHub Actions): lint + typecheck, unit, integration, e2e
  с полным compose-стеком; порог покрытия 80 %; branch protection на `master`.
- Ранняя валидация конфигурации: детект неизвестных `EP_*`,
  обязательные секреты при старте, `EP_LOG_LEVEL`.
- Документация: `docs/design.md` (инварианты → тесты), ADR,
  `AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, лицензия MIT.

### Безопасность

- Обновлены `starlette` и `pydantic-settings` по опубликованным advisories.
- Базовые образы (python, uv, postgres, rabbitmq) закреплены по digest.
- Порты compose привязаны к `127.0.0.1`.

### Изменено

- Из контракта очереди удалено нечитаемое поле `payment_id`;
  reconciler переведён на инжектируемые часы.

[0.1.0]: https://github.com/scanerist/mediabuying-test-task/releases/tag/v0.1.0
