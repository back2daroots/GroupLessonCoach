.PHONY: dev migrate worker test build up down

# Run full stack with Docker Compose
up:
	docker compose up -d

down:
	docker compose down

# Local development (assumes postgres + redis running, e.g. via docker compose up -d postgres redis)
dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

dev-worker:
	cd backend && uv run python -m app.worker

# Run backend + worker in foreground for dev (two terminals needed, or use dev-backend + dev-worker)
dev:
	@echo "Run in separate terminals: make dev-backend, make dev-worker, make dev-frontend"
	@echo "Ensure postgres and redis are up: docker compose up -d postgres redis"

# Database migrations
migrate:
	cd backend && uv run alembic upgrade head

migrate-new:
	@read -p "Migration message: " msg; cd backend && uv run alembic revision --autogenerate -m "$$msg"

# Run RQ worker
worker:
	cd backend && uv run python -m app.worker

# Tests
test:
	cd backend && uv run pytest -v

# Build images
build:
	docker compose build

# Install backend deps (local)
install-backend:
	cd backend && uv sync

# Install frontend deps
install-frontend:
	cd frontend && npm install
