# Как предложить изменение

Проект — тестовое задание, но процесс — настоящий.

## Порядок

1. Форк / ветка от `master` с говорящим именем (`feat/...`, `fix/...`, `docs/...`).
2. Изменение + тест на своём слое (unit / integration / e2e); инварианты из
   `docs/design.md` не ослабляются без осознанного изменения их тестов.
3. Перед push — `make check` (ruff + ty + unit); для изменений в доставке или
   compose — `make test-integration` и `make test-e2e` (см. README).
4. Pull request в `master`; merge — только с зелёным CI.

Сообщения коммитов — в стиле conventional commits (`feat:`, `fix:`, `docs:`,
`chore:`, `refactor:`, `test:`); одна логическая тема — один коммит.

## Баг-репорты и вопросы

Пишите на aliyevm28@gmail.com (Issues на репозитории отключены). Об уязвимостях —
приватно, см. [SECURITY.md](SECURITY.md). Для агентов вход — [AGENTS.md](AGENTS.md).
