"""Zero-cost Hacker News search provider using the official Algolia API."""

import logging

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from foclyra_agent.models import SearchResult
from foclyra_agent.storage.db import canonicalize_url

logger = logging.getLogger(__name__)

HN_SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"


class HackerNewsSearchProvider:
    """Searches public Hacker News stories and comments via Algolia's free API."""

    def __init__(self, timeout: float = 10.0) -> None:
        self.timeout = timeout

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        reraise=True,
    )
    async def search(self, query: str, count: int = 10) -> list[SearchResult]:
        """Return recent Hacker News stories/comments matching the query."""
        params = {
            "query": query.strip(),
            "tags": "(story,comment)",
            "hitsPerPage": min(count, 20),
        }
        logger.info("Searching Hacker News: %s", query.strip())
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(HN_SEARCH_URL, params=params)
            if resp.status_code >= 500:
                raise httpx.TransportError(f"HN API error ({resp.status_code})")
            resp.raise_for_status()
            hits = resp.json().get("hits", [])

        results: list[SearchResult] = []
        for hit in hits:
            object_id = hit.get("objectID")
            if not object_id:
                continue
            item_url = f"https://news.ycombinator.com/item?id={object_id}"
            title = hit.get("title") or hit.get("story_title") or "Hacker News Discussion"
            snippet = hit.get("comment_text") or hit.get("story_text") or title
            results.append(
                SearchResult(
                    url=item_url,
                    canonical_url=canonicalize_url(item_url),
                    title=title,
                    snippet=snippet[:500],
                    platform="hackernews",
                    author=hit.get("author"),
                    post_date=hit.get("created_at"),
                )
            )
        return results
