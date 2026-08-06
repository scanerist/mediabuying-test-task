# python:3.13-slim-bookworm; обновление digest — см. README «Обновление базовых образов»
FROM python@sha256:67a1e1f215ccda113cfc024e8639049257e88f273898f595b61476d128d387e8 AS builder

# ghcr.io/astral-sh/uv:0.9.2
COPY --from=ghcr.io/astral-sh/uv@sha256:6dbd7c42a9088083fa79e41431a579196a189bcee3ae68ba904ac2bf77765867 /uv /uvx /bin/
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


# python:3.13-slim-bookworm
FROM python@sha256:67a1e1f215ccda113cfc024e8639049257e88f273898f595b61476d128d387e8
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
