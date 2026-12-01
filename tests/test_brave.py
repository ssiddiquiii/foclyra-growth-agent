"""Unit tests for the Brave Search provider."""

import httpx
import pytest
import respx

from foclyra_agent.search.brave import (
    BRAVE_WEB_SEARCH_URL,
    BraveSearchError,
    BraveSearchProvider,
)


async def test_brave_search_parses_results() -> None:
    with respx.mock:
        respx.get(BRAVE_WEB_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "web": {
                        "results": [
                            {
                                "url": "https://www.linkedin.com/posts/alice-1?utm_source=share",
                                "title": "YouTube learning distraction",
                                "description": "I keep clicking recommended videos.",
                                "age": "2 days ago",
                            }
                        ]
                    }
                },
            )
        )
        provider = BraveSearchProvider(api_key="test-key")
        results = await provider.search("YouTube distraction", count=5)

    assert len(results) == 1
    assert results[0].canonical_url == "https://www.linkedin.com/posts/alice-1"
    assert results[0].post_date == "2 days ago"


async def test_brave_search_raises_on_auth_error() -> None:
    with respx.mock:
        respx.get(BRAVE_WEB_SEARCH_URL).mock(
            return_value=httpx.Response(401, text="Unauthorized")
        )
        provider = BraveSearchProvider(api_key="bad-key")
        with pytest.raises(BraveSearchError):
            await provider.search("YouTube distraction")
