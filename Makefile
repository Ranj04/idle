COMPOSE := docker compose -f infra/docker-compose.yml

.DEFAULT_GOAL := help

## help: list available targets
help:
	@grep -E '^## ' $(MAKEFILE_LIST) | sed 's/## //'

## dev: start the full backend stack, then launch the mobile app
dev: backend mobile

## backend: build + start infra, run migrations/seed, start the API (detached)
backend:
	$(COMPOSE) up -d --build
	@echo "API:        http://localhost:8000  (health: /health)"
	@echo "MinIO UI:   http://localhost:9001  (idle / idle12345)"
	@echo "Run 'make logs' to follow the API logs."

## mobile: install deps and launch the Expo iOS simulator
mobile:
	cd mobile && npm install && npx expo start --ios

## logs: follow the API container logs
logs:
	$(COMPOSE) logs -f api

## migrate: re-run database migrations
migrate:
	$(COMPOSE) run --rm migrate alembic upgrade head

## seed: re-run the idempotent dev seed
seed:
	$(COMPOSE) run --rm migrate python -m app.seed

## test: run the API test suite inside the container
# Signed photo URLs must point at MinIO's in-network address so the tests,
# which run inside the container, can fetch them.
test:
	$(COMPOSE) run --rm -e IDLE_TEST=1 -e S3_PUBLIC_ENDPOINT_URL=http://minio:9000 api pytest

## down: stop all backend containers (keeps data)
down:
	$(COMPOSE) down

## clean: stop containers and wipe volumes (postgres + minio data)
clean:
	$(COMPOSE) down -v

.PHONY: help dev backend mobile logs migrate seed test down clean
