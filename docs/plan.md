# План работ

Статус на 2026-08-06. Исходная реализация — по постановке тестового задания
(не публикуется); дальнейшие этапы — по результатам внешнего аудита
репозитория (2026-08-04).

## Сделано

- [x] Ядро: приём кликов/покупок, join+дедупликация, transactional outbox,
      relay → RabbitMQ → consumer → AdVantage, reconciler, метрики.
- [x] Тесты: unit / integration (testcontainers) / e2e (compose).
- [x] CI (GitHub Actions): lint + typecheck, unit, integration, e2e со сборкой
      образа; единый интерфейс команд — `Makefile`; coverage-отчёты.
- [x] Безопасность ingestion: HMAC-подпись, строгая валидация событий
      (Decimal, границы), CHECK-констрейнты в БД, порты compose на `127.0.0.1`.
- [x] Зависимости: обновлены starlette / pydantic-settings по advisories,
      базовые образы закреплены по digest.
- [x] Конфигурация: ранняя валидация, детект неизвестных `EP_*`, обязательные
      секреты при старте, подключён `EP_LOG_LEVEL`, полный `.env.example`.
- [x] Документация: design, ADR, AGENTS.md, LICENSE, SECURITY.md.

## Дальше

- [x] Усилить e2e: проверяется содержимое доставленного payload (clid, payout,
      spend, валюты, timestamps); фиксированные sleep заменены поллингом.
- [x] Инжектируемые часы в reconciler вместо прямого `datetime.now`.
- [x] `DeliveryMessage.payment_id` удалён из контракта очереди (consumer его
      не читал; внешних потребителей у очереди нет).
- [x] Порог покрытия в CI (`--cov-fail-under=80` на объединённом наборе),
      CONTRIBUTING, CODE_OF_CONDUCT, `.editorconfig`.
- [x] Branch protection: ruleset на `master` — merge только через PR с зелёными
      джобами CI (lint+typecheck, unit, integration, e2e).
- [x] Остатки аудита безопасности и тестов: stub в compose-профиле `local`,
      секреты генерируются локально (`scripts/gen-env.sh`), CI проверяет
      compose-конфигурацию и digest-пиннинг, полный локальный e2e-цикл
      (`make test-e2e-local`) с reset stub'а, worker собирается фабрикой
      `build_worker(settings)` без глобального состояния.
- [ ] `Outbox.attempts`: алерт есть, автоостановки ретраев нет — осознанно
      отложено до появления требований к DLQ.

## За рамками (осознанно)

- Продакшен-деплой, окружения, откаты — репозиторий не деплоится.
- Ретеншн/партиционирование таблиц, rate limiting, мультитенантность.
