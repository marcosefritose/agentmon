# AgentMon - Agent Evaluation & Monitoring Framework

A post-hoc agent evaluation and monitoring framework with decorator-based integration, trace visualization, and feedback collection.

## Features

- **Decorator-based Integration**: Minimal code changes to instrument existing Pydantic-based agents
- **Live Agent Execution**: Execute external agents (e.g., Pydantic Deep Research Agent) directly from the UI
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
- Pydantic AI (for deep research agent)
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
│   │   │   ├── adapters/ # External agent adapters
│   │   │   ├── api/      # API routes
│   │   │   ├── core/     # Config, security, deps
│   │   │   ├── models/   # SQLAlchemy models
│   │   │   ├── schemas/  # Pydantic schemas
│   │   │   └── services/ # Business logic (augmentation)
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
- OpenAI API Key (for live agent execution)

### Setup

```bash
# Clone and start
git clone <repo-url>
cd agentmon

# Copy and configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# Start all services
docker-compose up -d

# Run database migrations
make migrate

# Create initial admin user
make create-admin
```

### Access

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### Default Credentials

- **Admin**: admin@agentmon.dev / admin123
- **Reviewer**: reviewer@agentmon.dev / reviewer123

## Running a Live Research Agent

### Via the UI (Recommended)

1. Log in as Admin (admin@agentmon.dev / admin123)
2. Navigate to Agents → select "pydantic_deep_research_agent"
3. Click "New Run" button
4. Enter your research query (e.g., "Compare React and Vue for enterprise apps")
5. Click "Start Run"
6. The page will redirect to the run detail view
7. Wait for the run to complete (status will update automatically)
8. View the step traces, provide feedback, and explore the augmented data

### Via curl

```bash
# Get an auth token
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@agentmon.dev&password=admin123" | jq -r .access_token)

# Start a research run
curl -X POST "http://localhost:8000/api/agents/1/runs/execute" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "What are the latest developments in AI agents?"}'

# Response: {"run_id": "<uuid>", "status": "queued", "message": "..."}

# Poll for status
curl "http://localhost:8000/api/runs/<run_id>" \
  -H "Authorization: Bearer $TOKEN"
```

### Environment Variables

| Variable         | Description                           | Required                   |
| ---------------- | ------------------------------------- | -------------------------- |
| `OPENAI_API_KEY` | OpenAI API key for the research agent | Yes (for live runs)        |
| `DATABASE_URL`   | PostgreSQL connection string          | Auto-set in docker-compose |
| `SECRET_KEY`     | JWT signing key                       | Auto-set in docker-compose |
| `LOGFIRE_TOKEN`  | Logfire observability token           | No (optional)              |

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
# or
cd apps/backend && pytest
```

## Architecture Decisions

1. **No Live Streaming**: Post-hoc analysis only - simpler architecture, no WebSocket complexity
2. **Snapshot-based State**: Full state snapshots instead of diff-based (simpler, more debuggable)
3. **Explicit Instrumentation**: Manual `log_step()` calls instead of automatic monkeypatching (more control, clearer traces)
4. **Synchronous Augmentation**: Background tasks via FastAPI, no Celery/Kafka needed for MVP
5. **Simple RBAC**: Two roles (Admin/Reviewer) with hardcoded permissions
6. **Adapter Pattern**: External agents are wrapped with adapters that handle step logging

## API Overview

See `/docs` endpoint for full OpenAPI documentation.

### Main Endpoints

- `POST /auth/login` - JWT authentication
- `GET /agents` - List agents
- `GET /agents/{id}/capabilities` - Check if agent supports execution
- `POST /agents/{id}/runs/execute` - **Start a new agent run (Admin only)**
- `GET /runs/by-agent/{id}` - List runs for agent
- `GET /runs/{id}` - Run details with augmented data (poll for status)
- `GET /runs/{id}/steps` - Run steps
- `POST /runs/{id}/feedback` - Submit run-level feedback
- `POST /steps/{id}/feedback` - Submit step-level feedback
- `GET /agents/{id}/analytics` - Admin analytics

## Supported Agents

### Pydantic Deep Research Agent

A deep research agent that:

- Takes a natural language research query
- Searches the web using DuckDuckGo
- Synthesizes information from multiple sources
- Produces a comprehensive research report with references

**Step Types Logged:**

- `TOOL_CALL`: Web searches, URL fetches
- `LLM_CALL`: Research planning, synthesis, report writing
- `STATE_UPDATE`: Research state snapshots after each phase
- `FINAL`: Final report with references

## License

MIT
