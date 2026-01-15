"""Search API integrations.

This module provides search functionality using various search APIs.
Currently supports:
- Brave Search API (recommended)
- Mock search (fallback for testing)
"""

import asyncio
import os
from abc import ABC, abstractmethod
from typing import Any

import httpx
from pydantic import BaseModel


class SearchResult(BaseModel):
    """A search result from any search provider."""

    url: str
    title: str
    snippet: str
    source: str = "unknown"  # Which search provider returned this


class SearchProvider(ABC):
    """Abstract base class for search providers."""

    @abstractmethod
    async def search(self, query: str, num_results: int = 5) -> list[SearchResult]:
        """Search for the given query and return results."""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of the search provider."""
        pass


class BraveSearchProvider(SearchProvider):
    """Brave Search API provider.

    Requires BRAVE_API_KEY environment variable.
    Get your API key at: https://brave.com/search/api/
    """

    BASE_URL = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("BRAVE_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "Brave Search API key not configured. "
                "Set BRAVE_API_KEY environment variable."
            )

    @property
    def name(self) -> str:
        return "brave"

    async def search(self, query: str, num_results: int = 5) -> list[SearchResult]:
        """Search using Brave Search API."""
        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "X-Subscription-Token": self.api_key,
        }

        params = {
            "q": query,
            "count": min(num_results, 20),  # Brave API max is 20
            "text_decorations": False,
            "search_lang": "en",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self.BASE_URL,
                headers=headers,
                params=params,
            )
            response.raise_for_status()
            data = response.json()

        results = []
        web_results = data.get("web", {}).get("results", [])

        for item in web_results[:num_results]:
            results.append(
                SearchResult(
                    url=item.get("url", ""),
                    title=item.get("title", ""),
                    snippet=item.get("description", ""),
                    source="brave",
                )
            )

        return results


class MockSearchProvider(SearchProvider):
    """Mock search provider for testing and demo purposes."""

    MOCK_RESULTS = [
        SearchResult(
            url="https://example.com/article1",
            title="Understanding AI Agents",
            snippet=(
                "AI agents are autonomous systems that can perceive "
                "their environment and take actions..."
            ),
            source="mock",
        ),
        SearchResult(
            url="https://example.com/article2",
            title="The Future of Agent-Based Systems",
            snippet=(
                "Agent-based systems are becoming increasingly important "
                "in modern software architecture..."
            ),
            source="mock",
        ),
        SearchResult(
            url="https://example.com/article3",
            title="Building Reliable AI Assistants",
            snippet=(
                "Reliability in AI systems requires careful monitoring "
                "and evaluation..."
            ),
            source="mock",
        ),
    ]

    @property
    def name(self) -> str:
        return "mock"

    async def search(self, query: str, num_results: int = 5) -> list[SearchResult]:
        """Return mock search results."""
        await asyncio.sleep(0.1)  # Simulate network latency
        return self.MOCK_RESULTS[:num_results]


def get_search_provider(provider: str | None = None) -> SearchProvider:
    """Get a search provider instance.

    Args:
        provider: The provider to use. Options: "brave", "mock", or None (auto-detect)

    Returns:
        A SearchProvider instance

    If provider is None, automatically selects based on available API keys:
    - Uses Brave if BRAVE_API_KEY is set
    - Falls back to Mock otherwise
    """
    if provider == "mock":
        return MockSearchProvider()

    if provider == "brave":
        return BraveSearchProvider()

    # Auto-detect
    brave_key = os.environ.get("BRAVE_API_KEY", "")
    if brave_key and not brave_key.startswith("your-"):
        try:
            return BraveSearchProvider(brave_key)
        except ValueError:
            pass

    # Fallback to mock
    return MockSearchProvider()


async def search_web(
    query: str,
    num_results: int = 5,
    provider: str | None = None,
) -> tuple[list[SearchResult], dict[str, Any]]:
    """Search the web for the given query.

    This is the main public API for web search.

    Args:
        query: The search query
        num_results: Number of results to return (default: 5)
        provider: Which provider to use ("brave", "mock", or None for auto)

    Returns:
        Tuple of (results, metadata)
    """
    search_provider = get_search_provider(provider)
    results = await search_provider.search(query, num_results)

    meta = {
        "provider": search_provider.name,
        "query": query,
        "num_results": len(results),
    }

    return results, meta
