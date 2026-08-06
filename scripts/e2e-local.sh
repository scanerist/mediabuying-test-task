#!/usr/bin/env bash

set -euo pipefail

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    docker compose logs --tail 100
  fi
  docker compose down -v
  exit "$status"
}

docker build -t event-processor:latest .
[ -f .env ] || sh scripts/gen-env.sh

trap cleanup EXIT
docker compose up -d

timeout 90 bash -c 'until curl -sf http://localhost:8000/health >/dev/null; do sleep 1; done'
timeout 30 bash -c 'until curl -sf http://localhost:9000/__seen >/dev/null; do sleep 1; done'

EP_API__SIGNING_SECRET="$(grep '^EP_API__SIGNING_SECRET=' .env | cut -d= -f2-)" \
  uv run pytest -m e2e -q
