"""Web content fetching utilities.

This module provides functionality to fetch and extract content from web pages.
"""

import asyncio
import re
from html.parser import HTMLParser
from typing import Any

import httpx


class HTMLTextExtractor(HTMLParser):
    """Extract text content from HTML, removing scripts, styles, and tags."""

    def __init__(self):
        super().__init__()
        self.result = []
        self.skip_data = False
        self.skip_tags = {"script", "style", "head", "meta", "link", "noscript"}

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.skip_tags:
            self.skip_data = True

    def handle_endtag(self, tag):
        if tag.lower() in self.skip_tags:
            self.skip_data = False

    def handle_data(self, data):
        if not self.skip_data:
            text = data.strip()
            if text:
                self.result.append(text)

    def get_text(self) -> str:
        return " ".join(self.result)


def extract_text_from_html(html: str) -> str:
    """Extract readable text from HTML content."""
    try:
        parser = HTMLTextExtractor()
        parser.feed(html)
        text = parser.get_text()
        # Clean up whitespace
        text = re.sub(r"\s+", " ", text)
        return text.strip()
    except Exception:
        # If parsing fails, try a simple regex approach
        text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.I)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()


async def fetch_url_content(
    url: str,
    max_length: int = 50000,
    timeout: float = 30.0,
) -> tuple[str, dict[str, Any]]:
    """Fetch and extract text content from a URL.

    Args:
        url: The URL to fetch
        max_length: Maximum characters to return (default: 50000)
        timeout: Request timeout in seconds (default: 30)

    Returns:
        Tuple of (content_text, metadata)
    """
    meta = {
        "url": url,
        "success": False,
        "content_length": 0,
        "error": None,
    }

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }

    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            verify=True,
        ) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()

            content_type = response.headers.get("content-type", "")
            meta["content_type"] = content_type
            meta["status_code"] = response.status_code

            # Only process HTML/text content
            if "text/html" in content_type or "text/plain" in content_type:
                html = response.text
                text = extract_text_from_html(html)
            elif "application/json" in content_type:
                # Return JSON as-is (truncated)
                text = response.text
            else:
                text = f"[Non-text content: {content_type}]"

            # Truncate if too long
            if len(text) > max_length:
                text = text[:max_length] + "..."
                meta["truncated"] = True

            meta["success"] = True
            meta["content_length"] = len(text)
            return text, meta

    except httpx.TimeoutException:
        meta["error"] = "Request timed out"
        return "", meta
    except httpx.HTTPStatusError as e:
        meta["error"] = f"HTTP {e.response.status_code}"
        meta["status_code"] = e.response.status_code
        return "", meta
    except httpx.RequestError as e:
        meta["error"] = f"Request failed: {type(e).__name__}"
        return "", meta
    except Exception as e:
        meta["error"] = f"Unexpected error: {type(e).__name__}: {str(e)[:100]}"
        return "", meta


async def fetch_multiple_urls(
    urls: list[str],
    max_length_per_url: int = 30000,
    timeout: float = 30.0,
    max_concurrent: int = 5,
) -> list[tuple[str, str, dict[str, Any]]]:
    """Fetch content from multiple URLs concurrently.

    Args:
        urls: List of URLs to fetch
        max_length_per_url: Max characters per URL
        timeout: Timeout per request
        max_concurrent: Maximum concurrent requests

    Returns:
        List of (url, content, metadata) tuples
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    async def fetch_with_semaphore(url: str):
        async with semaphore:
            content, meta = await fetch_url_content(url, max_length_per_url, timeout)
            return url, content, meta

    tasks = [fetch_with_semaphore(url) for url in urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    processed = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            processed.append(
                (
                    urls[i],
                    "",
                    {"url": urls[i], "success": False, "error": str(result)},
                )
            )
        else:
            processed.append(result)

    return processed
