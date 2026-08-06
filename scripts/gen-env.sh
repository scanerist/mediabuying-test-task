#!/bin/sh
set -eu

if [ -f .env ]; then
  echo ".env уже существует — удалите его, если нужен новый набор секретов" >&2
  exit 1
fi

DB_PASSWORD=$(openssl rand -hex 16)
SIGNING_SECRET=$(openssl rand -hex 32)
ADVANTAGE_TOKEN=$(openssl rand -hex 16)

sed \
  -e "s|^POSTGRES_PASSWORD=$|POSTGRES_PASSWORD=${DB_PASSWORD}|" \
  -e "s|^EP_DB__PASSWORD=$|EP_DB__PASSWORD=${DB_PASSWORD}|" \
  -e "s|^EP_API__SIGNING_SECRET=$|EP_API__SIGNING_SECRET=${SIGNING_SECRET}|" \
  -e "s|^EP_ADVANTAGE__TOKEN=$|EP_ADVANTAGE__TOKEN=${ADVANTAGE_TOKEN}|" \
  .env.example > .env

echo ".env создан, секреты сгенерированы локально"
