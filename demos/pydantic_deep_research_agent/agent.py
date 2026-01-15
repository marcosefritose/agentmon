"""Pydantic Deep Research Agent Demo.

A demo agent that simulates a deep research workflow:
1. Search for sources
2. Fetch and read sources
3. Extract evidence/notes
4. Synthesize answer
5. Output final answer
"""

import asyncio
import os
import random

from pydantic import BaseModel, Field

# Import agentmon SDK (will be available when installed)
import sys

sys.path.insert(0, "/app/packages/agentmon/src")
sys.path.insert(0, "/app")

from agentmon import StepKind, log_step, trace_run


class Source(BaseModel):
    """A source found during research."""

    url: str
    title: str
    snippet: str


class ResearchState(BaseModel):
    """The state of a research run."""

    query: str
    sources: list[Source] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    draft_answer: str = ""
    final_answer: str = ""


# Mock data for demo
MOCK_SEARCH_RESULTS = [
    Source(
        url="https://example.com/article1",
        title="Understanding AI Agents",
        snippet="AI agents are autonomous systems that can perceive their environment and take actions...",
    ),
    Source(
        url="https://example.com/article2",
        title="The Future of Agent-Based Systems",
        snippet="Agent-based systems are becoming increasingly important in modern software architecture...",
    ),
    Source(
        url="https://example.com/article3",
        title="Building Reliable AI Assistants",
        snippet="Reliability in AI systems requires careful monitoring and evaluation...",
    ),
]

MOCK_CONTENT = {
    "https://example.com/article1": """
    AI agents are autonomous systems that can perceive their environment and take actions
    to achieve specific goals. They combine perception, reasoning, and action capabilities.
    Key characteristics include autonomy, reactivity, proactivity, and social ability.
    Modern AI agents often use large language models as their reasoning engine.
    """,
    "https://example.com/article2": """
    Agent-based systems are becoming increasingly important in modern software architecture.
    They enable complex behaviors through simple rules and interactions.
    Multi-agent systems can solve problems that are difficult for single agents.
    Coordination and communication between agents is crucial for system performance.
    """,
    "https://example.com/article3": """
    Reliability in AI systems requires careful monitoring and evaluation.
    Key metrics include accuracy, consistency, and response time.
    Feedback loops help improve agent performance over time.
    Tracing and logging are essential for debugging and optimization.
    """,
}


class MockLLM:
    """Mock LLM for demo purposes."""

    def __init__(self, model: str = "gpt-4-mock"):
        self.model = model
        self.total_tokens = 0

    async def complete(self, prompt: str) -> tuple[str, dict]:
        """Simulate an LLM completion."""
        await asyncio.sleep(0.1)  # Simulate latency

        # Generate a mock response based on the prompt
        tokens = random.randint(100, 500)
        self.total_tokens += tokens

        if "extract" in prompt.lower():
            response = "Key points: 1. AI agents are autonomous systems. 2. They use LLMs for reasoning. 3. Monitoring is essential."
        elif "synthesize" in prompt.lower() or "draft" in prompt.lower():
            response = "Based on the research, AI agents are autonomous systems that combine perception, reasoning, and action. They are becoming increasingly important in modern software architecture, with reliability being a key concern that requires careful monitoring and evaluation."
        elif "final" in prompt.lower():
            response = "AI agents are autonomous systems that use large language models for reasoning. They are crucial in modern software architecture, and their reliability depends on proper monitoring and evaluation frameworks."
        else:
            response = "This is a mock LLM response for the given prompt."

        meta = {
            "model": self.model,
            "tokens": tokens,
            "prompt_tokens": len(prompt.split()),
            "completion_tokens": tokens - len(prompt.split()),
        }

        return response, meta


class RealLLM:
    """Real LLM client using OpenAI-compatible API."""

    def __init__(self, model: str = "openai/gpt-4o-mini"):
        self.model = model
        self.total_tokens = 0
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        self.base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")

    async def complete(self, prompt: str) -> tuple[str, dict]:
        """Make a real LLM completion call."""
        import httpx

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        # Add HTTP-Referer for OpenRouter
        if "openrouter" in self.base_url.lower():
            headers["HTTP-Referer"] = "https://agentmon.dev"
            headers["X-Title"] = "AgentMon"

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 1024,
            "temperature": 0.7,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        self.total_tokens += prompt_tokens + completion_tokens

        meta = {
            "model": self.model,
            "tokens": prompt_tokens + completion_tokens,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        }

        return content, meta


def _get_llm(model: str):
    """Get appropriate LLM client based on environment."""
    api_key = os.environ.get("OPENAI_API_KEY", "") or os.environ.get(
        "OPENROUTER_API_KEY", ""
    )
    if api_key and not api_key.startswith("sk-your-"):
        return RealLLM(model=model)
    return MockLLM(model=f"{model}-mock")


class DeepResearchAgent:
    """A demo deep research agent."""

    def __init__(self, model: str = "openai/gpt-4o-mini"):
        self.llm = _get_llm(model)

    async def search(self, query: str) -> list[Source]:
        """Search for sources (mock implementation)."""
        await asyncio.sleep(0.2)  # Simulate network latency
        # Return mock results
        return MOCK_SEARCH_RESULTS[: random.randint(2, 3)]

    async def fetch_content(self, url: str) -> str:
        """Fetch content from a URL (mock implementation)."""
        await asyncio.sleep(0.1)
        return MOCK_CONTENT.get(url, "Content not available.")

    async def extract_notes(self, content: str, query: str) -> str:
        """Extract relevant notes from content using LLM."""
        prompt = f"Extract key points relevant to the query '{query}' from:\n{content}"
        response, meta = await self.llm.complete(prompt)
        return response, meta

    async def synthesize_draft(self, notes: list[str], query: str) -> tuple[str, dict]:
        """Synthesize a draft answer from notes."""
        notes_text = "\n".join(f"- {note}" for note in notes)
        prompt = f"Synthesize a draft answer to '{query}' based on these notes:\n{notes_text}"
        return await self.llm.complete(prompt)

    async def finalize_answer(self, draft: str, query: str) -> tuple[str, dict]:
        """Finalize the answer."""
        prompt = f"Create a final, polished answer to '{query}' based on this draft:\n{draft}"
        return await self.llm.complete(prompt)


@trace_run(
    agent_name="pydantic-deep-research-agent",
    schema=ResearchState,
    description="A demo deep research agent that searches, reads, extracts, and synthesizes information.",
)
async def run_deep_research(query: str) -> str:
    """Run a deep research workflow."""
    agent = DeepResearchAgent()
    state = ResearchState(query=query)

    # Log initial state
    log_step(
        kind=StepKind.STATE_UPDATE,
        name="initialize",
        input_data={"query": query},
        output_data=None,
        state_snapshot=state.model_dump(),
    )

    # Step 1: Search for sources
    log_step(
        kind=StepKind.TOOL_CALL,
        name="search_web",
        input_data={"query": query},
        output_data=None,  # Will be filled after
        meta={"tool": "web_search"},
    )

    sources = await agent.search(query)
    state.sources = sources

    log_step(
        kind=StepKind.STATE_UPDATE,
        name="search_results",
        input_data={"query": query},
        output_data={"sources_count": len(sources)},
        state_snapshot=state.model_dump(),
        artifacts={"sources": [s.model_dump() for s in sources]},
    )

    # Step 2: Fetch and read each source
    for source in sources:
        log_step(
            kind=StepKind.TOOL_CALL,
            name="fetch_url",
            input_data={"url": source.url},
            output_data=None,
            meta={"tool": "http_fetch"},
        )

        content = await agent.fetch_content(source.url)

        # Step 3: Extract notes from each source
        notes, meta = await agent.extract_notes(content, query)

        log_step(
            kind=StepKind.LLM_CALL,
            name="extract_notes",
            input_data={"content_length": len(content), "query": query},
            output_data=notes,
            meta=meta,
        )

        state.notes.append(notes)

        log_step(
            kind=StepKind.STATE_UPDATE,
            name="notes_updated",
            input_data={"source": source.url},
            output_data={"notes_count": len(state.notes)},
            state_snapshot=state.model_dump(),
        )

    # Step 4: Synthesize draft answer
    draft, meta = await agent.synthesize_draft(state.notes, query)
    state.draft_answer = draft

    log_step(
        kind=StepKind.LLM_CALL,
        name="synthesize_draft",
        input_data={"notes_count": len(state.notes)},
        output_data=draft,
        meta=meta,
    )

    log_step(
        kind=StepKind.STATE_UPDATE,
        name="draft_created",
        input_data=None,
        output_data={"draft_length": len(draft)},
        state_snapshot=state.model_dump(),
    )

    # Step 5: Finalize answer
    final_answer, meta = await agent.finalize_answer(draft, query)
    state.final_answer = final_answer

    log_step(
        kind=StepKind.LLM_CALL,
        name="finalize_answer",
        input_data={"draft": draft},
        output_data=final_answer,
        meta=meta,
    )

    log_step(
        kind=StepKind.STATE_UPDATE,
        name="answer_finalized",
        input_data=None,
        output_data={"final_length": len(final_answer)},
        state_snapshot=state.model_dump(),
    )

    # Final step
    log_step(
        kind=StepKind.FINAL,
        name="complete",
        input_data={"query": query},
        output_data=final_answer,
        state_snapshot=state.model_dump(),
        artifacts={
            "sources": [s.model_dump() for s in state.sources],
            "notes_count": len(state.notes),
        },
    )

    return final_answer


async def main():
    """Main entry point for the demo."""
    print("=" * 60)
    print("Pydantic Deep Research Agent Demo")
    print("=" * 60)

    query = "What are AI agents and why are they important?"
    print(f"\nQuery: {query}\n")

    result = await run_deep_research(query)

    print("\n" + "=" * 60)
    print("Result:")
    print("=" * 60)
    print(result)
    print("\n✅ Demo completed successfully!")
    print("Check the database for the run and steps.")


if __name__ == "__main__":
    asyncio.run(main())
