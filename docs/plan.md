# План работ

Статус на 2026-08-06. Исходная реализация — по `Тестовое задание PL.pdf`;
дальнейшие этапы — по результатам внешнего аудита репозитория (2026-08-04).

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

- [ ] Усилить e2e: проверять содержимое доставленного payload (clid, payout,
      spend, валюты), а не только счётчик; убрать фиксированные sleep.
- [ ] Инжектируемые часы в reconciler вместо прямого `datetime.now`.
- [ ] Решить судьбу `DeliveryMessage.payment_id` (не читается consumer'ом) и
      `Outbox.attempts`-порога: алерт есть, автоостановки ретраев нет.
- [ ] Branch protection: сделать джобы CI обязательными для merge в `master`.

## За рамками (осознанно)

- Продакшен-деплой, окружения, откаты — репозиторий не деплоится.
- Ретеншн/партиционирование таблиц, rate limiting, мультитенантность.
