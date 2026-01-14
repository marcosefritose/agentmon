# AgentMon SDK

Decorator-based instrumentation for AI agents.

## Usage

```python
from agentmon import trace_run, log_step, StepKind

@trace_run(agent_name="my-agent")
async def run_agent(query: str) -> str:
    # Log a tool call
    log_step(
        kind=StepKind.TOOL_CALL,
        name="search_web",
        input_data={"query": query},
        output_data={"results": [...]},
    )

    # Log an LLM call
    log_step(
        kind=StepKind.LLM_CALL,
        name="synthesize",
        input_data={"prompt": "..."},
        output_data={"response": "..."},
        meta={"model": "gpt-4", "tokens": 500},
    )

    return "Final answer"
```
