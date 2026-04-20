.DEFAULT_GOAL := help
SHELL := /usr/bin/env bash

.PHONY: help install install-pre-commit up down logs migrate revision \
        lint format typecheck test test-cov check dev frontend-dev \
        sandbox-image clean

help: ## Show this help
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m<target>\033[0m\n\nTargets:\n"} \
	/^[a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

install: ## Install Python + frontend dependencies
	poetry install
	@if [ -f frontend/package.json ]; then (cd frontend && npm install); else echo "(frontend not scaffolded yet — skipping npm install)"; fi

install-pre-commit: ## Install git pre-commit hooks
	poetry run pre-commit install

up: ## Start dev Postgres + Redis
	docker compose up -d postgres redis

down: ## Stop dev services
	docker compose down

logs: ## Tail dev service logs
	docker compose logs -f

migrate: ## Apply Alembic migrations
	poetry run alembic upgrade head

revision: ## Create a new Alembic revision  (usage: make revision m="add foo")
	@if [ -z "$(m)" ]; then echo "Usage: make revision m=\"your message\""; exit 1; fi
	poetry run alembic revision --autogenerate -m "$(m)"

lint: ## Lint (ruff)
	poetry run ruff check backend
	poetry run ruff format --check backend

format: ## Auto-format + auto-fix (ruff)
	poetry run ruff check --fix backend
	poetry run ruff format backend

typecheck: ## Static type check (mypy)
	poetry run mypy backend/app

test: ## Run backend tests
	poetry run pytest

test-cov: ## Run backend tests with coverage
	poetry run pytest --cov --cov-report=term-missing --cov-report=xml

check: lint typecheck test ## Lint + typecheck + tests (what CI runs)

dev: ## Run backend (and frontend if present) with live reload
	./scripts/dev.sh

frontend-dev: ## Run only the frontend dev server
	cd frontend && npm run dev

sandbox-image: ## Build the Python sandbox Docker image used by /problems/{slug}/run
	docker build -f backend/sandbox/python.Dockerfile -t codecoach-sandbox-python:latest backend/sandbox

clean: ## Remove caches and build artifacts
	find . -type d \( -name __pycache__ -o -name .pytest_cache -o -name .mypy_cache -o -name .ruff_cache \) -prune -exec rm -rf {} +
	rm -rf .coverage coverage.xml htmlcov dist build
