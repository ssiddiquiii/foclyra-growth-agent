"""Unit tests for the zero-cost DuckDuckGo multi-platform search provider."""

from foclyra_agent.search.duckduckgo import DuckDuckGoSearchProvider


async def test_duckduckgo_provider_parses_multi_platform(monkeypatch) -> None:
    provider = DuckDuckGoSearchProvider(platforms=("reddit", "linkedin"), timelimit="w")

    def fake_search_sync(scoped_query: str, count: int) -> list[dict]:
        if "site:reddit.com" in scoped_query:
            return [
                {
                    "href": "https://www.reddit.com/r/productivity/comments/abc/youtube_distraction/",
                    "title": "How to stop YouTube distractions while studying?",
                    "body": "I open YouTube for a lecture and end up watching Shorts.",
                }
            ]
        return [
            {
                "href": "https://www.linkedin.com/posts/dev-xyz?utm_source=share",
                "title": "Struggling to finish YouTube playlists",
                "body": "Too many ads and recommendations break my focus.",
            }
        ]

    monkeypatch.setattr(provider, "_search_sync", fake_search_sync)
    results = await provider.search("YouTube learning distractions", count=10)

    assert len(results) == 2
    assert results[0].platform == "reddit"
    assert results[0].canonical_url == "https://www.reddit.com/r/productivity/comments/abc/youtube_distraction"
    assert results[1].platform == "linkedin"
    assert results[1].canonical_url == "https://www.linkedin.com/posts/dev-xyz"
