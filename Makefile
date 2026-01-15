.PHONY: up down build migrate create-admin run-demo test lint format clean seed

# Docker commands
up:
	docker-compose up -d

down:
	docker-compose down

build:
	docker-compose build

logs:
	docker-compose logs -f

logs-backend:
	docker-compose logs -f backend

logs-frontend:
	docker-compose logs -f frontend

# Database commands
migrate:
	docker-compose exec backend alembic upgrade head

migrate-create:
	docker-compose exec backend alembic revision --autogenerate -m "$(msg)"

migrate-down:
	docker-compose exec backend alembic downgrade -1

# Admin commands
create-admin:
	docker-compose exec backend python -m app.cli create-admin

create-reviewer:
	docker-compose exec backend python -m app.cli create-reviewer

create-agent:
	docker-compose exec backend python -m app.cli create-agent

seed:
	docker-compose exec backend python -m app.cli seed

# Demo commands
run-demo:
	docker-compose exec backend python /app/demos/pydantic_deep_research_agent/run.py

# Development
install-backend:
	cd apps/backend && pip install -e ".[dev]"

install-frontend:
	cd apps/frontend && npm install

install: install-backend install-frontend

# Testing
test:
	docker-compose exec backend pytest -v

test-cov:
	docker-compose exec backend pytest --cov=app --cov-report=html

test-local:
	cd apps/backend && pytest -v

# Code quality
lint:
	cd apps/backend && ruff check .
	cd apps/frontend && npm run lint

format:
	cd apps/backend && ruff format .
	cd apps/frontend && npm run format

# Cleanup
clean:
	docker-compose down -v
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "node_modules" -exec rm -rf {} + 2>/dev/null || true

# Reset database
reset-db:
	docker-compose down -v
	docker-compose up -d postgres
	sleep 3
	docker-compose up -d backend
	sleep 2
	make migrate
	make create-admin

# Full setup
setup: build up
	@echo "Waiting for services to start..."
	sleep 5
	make migrate
	make create-admin
	make create-reviewer
	@echo "Setup complete! Access:"
	@echo "  Frontend: http://localhost:3000"
	@echo "  Backend:  http://localhost:8000"
	@echo "  API Docs: http://localhost:8000/docs"
