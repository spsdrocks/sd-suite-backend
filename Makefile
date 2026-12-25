# Build

LOCAL = docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml
PROD = docker compose --env-file .env -f docker-compose.yml -f docker-compose.prod.yml

.PHONY: build-up-local build-down-local build-up build-up-no-tunnel build-down

build-up-local:
	$(LOCAL) up --build -d

build-down-local:
	$(LOCAL) down

# Home server, published through the Cloudflare tunnel
build-up:
	$(PROD) --profile tunnel up --build -d

# Home server build without the tunnel, for checking it first
build-up-no-tunnel:
	$(PROD) up --build -d

build-down:
	$(PROD) --profile tunnel down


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


# Accounts

.PHONY: create-user create-user-prod

create-user: export DATABASE_URL = $(LOCAL_DATABASE_URL)
create-user:
	uv run --cache-dir "$(UV_CACHE_DIR)" python -m src.scripts.create_user

# Home server: runs inside the running API container
create-user-prod:
	$(PROD) exec api python -m src.scripts.create_user
