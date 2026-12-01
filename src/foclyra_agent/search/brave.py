"""Brave Search API provider for publicly indexed LinkedIn posts."""

import logging

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from foclyra_agent.models import SearchResult
from foclyra_agent.storage.db import canonicalize_url

logger = logging.getLogger(__name__)

BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
LINKEDIN_SITE_FILTER = "(site:linkedin.com/posts OR site:linkedin.com/feed/update)"


class BraveSearchError(RuntimeError):
    """Raised when the Brave Search API fails."""


class BraveSearchProvider:
    """Searches publicly indexed LinkedIn posts via the Brave Search API."""

    def __init__(self, api_key: str, timeout: float = 15.0) -> None:
        if not api_key:
            raise ValueError("BRAVE_API_KEY is required for BraveSearchProvider.")
        self.api_key = api_key
        self.timeout = timeout

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    async def _fetch(self, scoped_query: str, count: int) -> dict:
        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": self.api_key,
        }
        params = {"q": scoped_query, "count": min(count, 20)}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                BRAVE_WEB_SEARCH_URL,
                headers=headers,
                params=params,
            )
            if response.status_code == 429:
                raise httpx.TransportError("Brave API rate limited (429)")
            if response.status_code >= 500:
                raise httpx.TransportError(f"Brave API server error ({response.status_code})")
            if response.status_code != 200:
                raise BraveSearchError(
                    f"Brave API returned {response.status_code}: {response.text}"
                )
            return response.json()

    async def search(self, query: str, count: int = 10) -> list[SearchResult]:
        """Search LinkedIn public posts for the given query."""
        scoped_query = f"{LINKEDIN_SITE_FILTER} {query.strip()}"
        logger.info("Searching Brave with query: %s", scoped_query)
        payload = await self._fetch(scoped_query, count)

        web_results = payload.get("web", {}).get("results", [])
        results: list[SearchResult] = []
        for item in web_results:
            url = item.get("url")
            if not url:
                continue
            results.append(
                SearchResult(
                    url=url,
                    canonical_url=canonicalize_url(url),
                    title=item.get("title") or "Untitled Post",
                    snippet=item.get("description") or "",
                    platform="linkedin",
                    post_date=item.get("age"),
                )
            )
        return results
