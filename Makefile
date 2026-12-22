.PHONY: up down logs db-up migrate seed lint format typecheck test evals evals-live frontend-check check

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

evals:
	cd backend && uv run python -m tests.evals.run_evals --mode ci

evals-live:
	cd backend && uv run python -m tests.evals.run_evals --mode live

frontend-check:
	cd frontend && npm run typecheck && npm run build

check: lint typecheck test evals frontend-check
