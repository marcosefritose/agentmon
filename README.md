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

## Step Contract

Steps are the atomic units of agent execution. The Step Contract ensures steps are reliably comparable, analyzable, and ontology-mappable across runs.

### Naming Convention

All step names follow the pattern: `<phase>.<action>[.<detail>]`

| Component | Description                       | Examples                              |
| --------- | --------------------------------- | ------------------------------------- |
| `phase`   | High-level execution phase        | `research`, `extraction`, `synthesis` |
| `action`  | Specific action within the phase  | `search`, `extract_notes`, `compose`  |
| `detail`  | Optional qualifier for variations | `web`, `detailed`, `final`            |

**Valid Phases:** `init`, `planning`, `research`, `extraction`, `synthesis`, `final`, `validation`, `execution`

**Examples:**

```
init.state              # Initial state setup
planning.brief          # Create research brief
research.search         # Web search
research.fetch          # Fetch URL content
extraction.extract_notes # Extract notes from content
synthesis.compose       # Compose draft answer
synthesis.finalize      # Final synthesis pass
final.answer            # Complete result
```

### Step Fields

| Field            | Type             | Description                                                  |
| ---------------- | ---------------- | ------------------------------------------------------------ |
| `name`           | string           | Canonical step name (e.g., `research.search`)                |
| `kind`           | StepKind enum    | `llm_call`, `tool_call`, `state_init`, `final`, `user_input` |
| `status`         | StepStatus enum  | `ok`, `error`, `skipped`                                     |
| `error`          | StepError object | Structured error info (if status=error)                      |
| `input_preview`  | string           | Truncated input (max 1000 chars)                             |
| `output_preview` | string           | Truncated output (max 2000 chars)                            |
| `meta`           | dict             | Structured metadata (model, tokens, latency_ms)              |

### StepError Structure

```json
{
  "type": "timeout | rate_limit | api_error | parse_error | validation_error | internal",
  "message": "Human-readable error message",
  "details": { "optional": "additional context" }
}
```

### Adding a New Agent

1. **Create a step registry** in `apps/backend/app/agent_steps/`:

```python
# my_agent.py
from .registry import AgentStepRegistry

MY_AGENT_STEPS = AgentStepRegistry("my_agent")

# Define canonical steps
MY_AGENT_STEPS.register(
    name="research.search",
    display_name="Web Search",
    description="Searches the web for relevant information",
    phase="research",
    typical_kind="tool_call",
)
# ... more steps
```

2. **Register in **init**.py**:

```python
from .my_agent import MY_AGENT_STEPS
register_agent_steps("my_agent", MY_AGENT_STEPS)
```

3. **Use canonical names in adapter**:

```python
await log_step(
    name="research.search",  # Not "search" or "searchWeb"
    kind="tool_call",
    status="ok",  # or "error" if failed
    error={"type": "timeout", "message": "..."} if failed else None,
    ...
)
```

### SDK Usage

```python
from agentmon import trace_run, log_step, step

@trace_run(agent_name="my_agent")
async def run_agent(query: str):
    # Option 1: Manual logging with validation
    await log_step(
        name="research.search",
        kind="tool_call",
        input_preview=query,
        output_preview=results[:2000],
        status="ok",
    )

    # Option 2: Context manager with automatic error handling
    async with step("extraction.extract_notes", kind="llm_call") as s:
        result = await extract_notes(content)
        s.output = result  # Captures output
        # If exception raised, status="error" is set automatically
```

## Supported Agents

### Pydantic Deep Research Agent

A deep research agent that:

- Takes a natural language research query
- Searches the web using DuckDuckGo
- Synthesizes information from multiple sources
- Produces a comprehensive research report with references

**Step Types Logged:**

| Step Name                  | Kind       | Description                           |
| -------------------------- | ---------- | ------------------------------------- |
| `init.state`               | state_init | Initialize research state             |
| `init.begin`               | state_init | Begin research process                |
| `planning.brief`           | llm_call   | Create research brief from query      |
| `planning.supervisor`      | llm_call   | Supervisor planning decisions         |
| `research.search`          | tool_call  | Web search via DuckDuckGo             |
| `research.fetch`           | tool_call  | Fetch URL content                     |
| `research.parse`           | tool_call  | Parse fetched content                 |
| `extraction.extract_notes` | llm_call   | Extract notes from sources            |
| `synthesis.compose`        | llm_call   | Compose draft answer                  |
| `synthesis.finalize`       | llm_call   | Final synthesis pass                  |
| `synthesis.report`         | llm_call   | Generate final report                 |
| `final.answer`             | final      | Final research report with references |

## License

MIT
