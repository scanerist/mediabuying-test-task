FROM python:3.13-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_PROJECT_ENVIRONMENT=/opt/.venv

WORKDIR /app

RUN --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev


FROM python:3.13-slim-bookworm
WORKDIR /app
COPY --from=builder /opt/.venv /opt/.venv
COPY --from=builder /app /app

COPY ./scripts/start.sh /start
RUN sed -i 's/\r$//g' /start
RUN chmod +x /start

COPY ./scripts/migration.sh /migration
RUN sed -i 's/\r$//g' /migration
RUN chmod +x /migration

COPY ./scripts/start-worker.sh /start-worker
RUN sed -i 's/\r$//g' /start-worker
RUN chmod +x /start-worker

ENV PATH="/opt/.venv/bin:$PATH"
CMD ["/start"]
