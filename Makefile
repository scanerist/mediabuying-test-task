.PHONY: help install format lint typecheck test test-integration test-e2e test-e2e-local test-all check clean

.DEFAULT_GOAL := help

help:
	@echo "Available targets:"
	@echo "  install           - install dependencies from lockfile (uv sync --frozen)"
	@echo "  format            - auto-format code (ruff format)"
	@echo "  lint              - lint and formatting check (ruff)"
	@echo "  typecheck         - static type check (ty)"
	@echo "  test              - unit tests, no Docker needed"
	@echo "  test-integration  - integration tests, Docker required (testcontainers)"
	@echo "  test-all          - unit + integration with coverage report"
	@echo "  test-e2e          - e2e tests, requires running stack (docker compose up -d)"
	@echo "  test-e2e-local    - full e2e cycle: build image, up stack, test, down"
	@echo "  check             - lint + typecheck + unit tests (fast pre-push gate)"
	@echo "  clean             - remove caches and coverage artifacts"

install:
	uv sync --frozen

format:
	uv run ruff format .

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run ty check

test:
	uv run pytest tests/unit -q

test-integration:
	uv run pytest tests/integration -q

COV_MIN = 80

test-all:
	uv run pytest -q --cov --cov-report=term-missing --cov-report=xml --cov-fail-under=$(COV_MIN)

test-e2e:
	uv run pytest -m e2e -q

test-e2e-local:
	bash scripts/e2e-local.sh

check: lint typecheck test

clean:
	uv run python -c "import shutil, pathlib; [shutil.rmtree(d, ignore_errors=True) for d in ('.pytest_cache', '.ruff_cache', 'htmlcov')]; [pathlib.Path(f).unlink(missing_ok=True) for f in ('.coverage', 'coverage.xml')]"
