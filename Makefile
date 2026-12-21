.PHONY: up down logs db-up migrate lint format typecheck test frontend-check check

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

db-up:
	docker compose up -d postgres

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m scripts.seed_catalog && uv run python -m scripts.seed_knowledge

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .

format:
	cd backend && uv run ruff format . && uv run ruff check --fix .

typecheck:
	cd backend && uv run mypy app tests

test:
	cd backend && uv run pytest

frontend-check:
	cd frontend && npm run typecheck && npm run build

check: lint typecheck test frontend-check
