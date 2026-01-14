# AgentMon - Agent Evaluation & Monitoring Framework

A post-hoc agent evaluation and monitoring framework with decorator-based integration, trace visualization, and feedback collection.

## Features

- **Decorator-based Integration**: Minimal code changes to instrument existing Pydantic-based agents
- **Post-hoc Trace Analysis**: View raw step traces after run completion
- **Augmentation Pipeline**: Ontology mapping and automatic summarization
- **Feedback System**: Run-level and step-level feedback with scores and labels
- **Role-based Access**: Admin and Reviewer roles with RBAC
- **Admin Analytics**: Aggregated metrics across agent runs

## Tech Stack

### Backend

- Python 3.11+
- FastAPI
- SQLAlchemy 2.0 + Alembic
- PostgreSQL
- Pydantic v2
- JWT Authentication

### Frontend

- React + Vite
- React Router
- TailwindCSS
- Recharts (for analytics)

## Project Structure

```
agentmon/
├── apps/
│   ├── backend/          # FastAPI backend
│   │   ├── alembic/      # Database migrations
│   │   ├── app/
│   │   │   ├── api/      # API routes
│   │   │   ├── core/     # Config, security, deps
│   │   │   ├── models/   # SQLAlchemy models
│   │   │   └── schemas/  # Pydantic schemas
│   │   └── tests/
│   └── frontend/         # React frontend
│       └── src/
├── packages/
│   └── agentmon/         # SDK package
└── demos/
    └── pydantic_deep_research_agent/
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Make (optional, for convenience commands)

### Setup

```bash
# Clone and start
git clone <repo-url>
cd agentmon

# Start all services
docker-compose up -d

# Run database migrations
make migrate

# Create initial admin user
make create-admin

# Run demo agent
make run-demo
```

### Access

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### Default Credentials

- **Admin**: admin@agentmon.dev / admin123
- **Reviewer**: reviewer@agentmon.dev / reviewer123

## Development

```bash
# Backend development
cd apps/backend
pip install -e ".[dev]"
uvicorn app.main:app --reload

# Frontend development
cd apps/frontend
npm install
npm run dev

# Run tests
make test
```

## Architecture Decisions

1. **No Live Streaming**: Post-hoc analysis only - simpler architecture, no WebSocket complexity
2. **Snapshot-based State**: Full state snapshots instead of diff-based (simpler, more debuggable)
3. **Explicit Instrumentation**: Manual `log_step()` calls instead of automatic monkeypatching (more control, clearer traces)
4. **Synchronous Augmentation**: Background tasks via FastAPI, no Celery/Kafka needed for MVP
5. **Simple RBAC**: Two roles (Admin/Reviewer) with hardcoded permissions

## API Overview

See `/docs` endpoint for full OpenAPI documentation.

### Main Endpoints

- `POST /auth/login` - JWT authentication
- `GET /agents` - List agents
- `GET /agents/{id}/runs` - List runs for agent
- `GET /runs/{id}` - Run details with augmented data
- `GET /runs/{id}/steps` - Run steps
- `POST /runs/{id}/feedback` - Submit run-level feedback
- `POST /steps/{id}/feedback` - Submit step-level feedback
- `GET /agents/{id}/analytics` - Admin analytics

## License

MIT
