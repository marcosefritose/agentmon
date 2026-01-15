"""AgentMon Adapters Package.

This package contains adapters for external agents that integrate with AgentMon.
"""

from app.adapters.search import (
    BraveSearchProvider,
    MockSearchProvider,
    SearchProvider,
    SearchResult,
    get_search_provider,
    search_web,
)
from app.adapters.web_fetch import (
    fetch_multiple_urls,
    fetch_url_content,
)

__all__ = [
    "BraveSearchProvider",
    "MockSearchProvider",
    "SearchProvider",
    "SearchResult",
    "fetch_multiple_urls",
    "fetch_url_content",
    "get_search_provider",
    "search_web",
]
