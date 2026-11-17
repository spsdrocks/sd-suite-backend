.PHONY: up-local down-local up down

build-up-local:
	docker compose --env-file .env.local -f docker-compose.local.yml up --build

build-down-local:
	docker compose --env-file .env.local -f docker-compose.local.yml down

build-up:
	docker compose --env-file .env -f docker-compose.yml up --build -d
