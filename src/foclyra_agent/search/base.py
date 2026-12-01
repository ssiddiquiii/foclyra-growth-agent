"""Abstract protocol for pluggable search providers."""

from typing import Protocol

from foclyra_agent.models import SearchResult


class SearchProvider(Protocol):
    """Interface that any discovery backend (Brave, Reddit, etc.) must satisfy."""

    async def search(self, query: str, count: int = 10) -> list[SearchResult]:
        """Return publicly available posts matching the query."""
        ...
