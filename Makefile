# Build

.PHONY: up-local down-local up down db-up-local

build-up-local:
	docker compose --env-file .env.local -f docker-compose.local.yml up --build

build-down-local:
	docker compose --env-file .env.local -f docker-compose.local.yml down

build-up:
	docker compose --env-file .env -f docker-compose.yml up --build -d


# Alembic

LOCAL_DATABASE_URL ?= postgresql+psycopg://local:password@localhost:5432/sd_suite_pg_local
UV_CACHE_DIR ?= $(shell uv cache dir)

.PHONY: alembic-current alembic-upgrade alembic-downgrade

alembic-current: export DATABASE_URL = $(LOCAL_DATABASE_URL)
alembic-current:
	uv run --cache-dir "$(UV_CACHE_DIR)" alembic current

alembic-upgrade: export DATABASE_URL = $(LOCAL_DATABASE_URL)
alembic-upgrade:
	uv run --cache-dir "$(UV_CACHE_DIR)" alembic upgrade head

alembic-downgrade: export DATABASE_URL = $(LOCAL_DATABASE_URL)
alembic-downgrade:
	uv run --cache-dir "$(UV_CACHE_DIR)" alembic downgrade -1


# Lint

.PHONY: lint format check

format:
	uv run ruff check --fix .
	uv run ruff format .

lint:
	uv run ruff check .
	uv run ruff format --check .
