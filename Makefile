# Build

.PHONY: up-local down-local up down

build-up-local:
	docker compose --env-file .env.local -f docker-compose.local.yml up --build

build-down-local:
	docker compose --env-file .env.local -f docker-compose.local.yml down

build-up:
	docker compose --env-file .env -f docker-compose.yml up --build -d


# Lint

.PHONY: lint format check

format:
	uv run ruff check --fix .
	uv run ruff format .

lint:
	uv run ruff check .
	uv run ruff format --check .
