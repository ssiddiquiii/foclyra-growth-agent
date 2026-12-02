"""Zero-cost multi-platform search provider powered by DuckDuckGo (ddgs)."""

import asyncio
import logging
import time
from collections.abc import Iterable

from ddgs import DDGS
from tenacity import retry, stop_after_attempt, wait_fixed

from foclyra_agent.models import SearchResult
from foclyra_agent.storage.db import canonicalize_url

logger = logging.getLogger(__name__)

PLATFORM_FILTERS: dict[str, str] = {
    "linkedin": "site:linkedin.com/posts",
    "reddit": "site:reddit.com",
}


class DuckDuckGoSearchProvider:
    """Free, no-API-key search provider supporting LinkedIn, Reddit, or both."""

    def __init__(
        self,
        platforms: Iterable[str] = ("reddit", "linkedin"),
        timelimit: str | None = None,
        backend: str = "yahoo",
    ) -> None:
        valid = [p for p in platforms if p in PLATFORM_FILTERS]
        self.platforms = valid or ["reddit", "linkedin"]
        self.timelimit = timelimit  # "d" (day), "w" (week), "m" (month), or None
        self.backend = backend

    @retry(stop=stop_after_attempt(2), wait=wait_fixed(1), reraise=True)
    def _search_sync(self, scoped_query: str, count: int) -> list[dict]:
        time.sleep(1.0)
        with DDGS() as ddgs:
            return list(
                ddgs.text(
                    scoped_query,
                    max_results=count,
                    timelimit=self.timelimit,
                    backend=self.backend,
                )
            )

    async def search(self, query: str, count: int = 10) -> list[SearchResult]:
        """Search publicly indexed posts across configured platforms."""
        per_platform = max(1, count // len(self.platforms))
        results: list[SearchResult] = []

        for platform in self.platforms:
            site_filter = PLATFORM_FILTERS[platform]
            scoped_query = f"{site_filter} {query.strip()}"
            logger.info("Searching DuckDuckGo [%s]: %s", platform, scoped_query)
            try:
                raw_items = await asyncio.to_thread(self._search_sync, scoped_query, per_platform)
            except Exception as exc:
                logger.warning("DuckDuckGo search failed for %s: %s", platform, exc)
                continue

            for item in raw_items:
                url = item.get("href") or item.get("url")
                if not url:
                    continue
                results.append(
                    SearchResult(
                        url=url,
                        canonical_url=canonicalize_url(url),
                        title=item.get("title") or "Untitled Post",
                        snippet=item.get("body") or item.get("description") or "",
                        platform=platform,
                    )
                )

        return results
