"""Integration tests for the DiscoveryPipeline with mocked Search and LLM."""

from pathlib import Path

from foclyra_agent.models import LeadAnalysis, RelevanceLevel, SearchResult
from foclyra_agent.pipeline import DiscoveryPipeline
from foclyra_agent.storage.db import LeadRepository


class FakeSearchProvider:
    async def search(self, query: str, count: int = 10) -> list[SearchResult]:
        return [
            SearchResult(
                url="https://www.linkedin.com/posts/high-1?utm=1",
                canonical_url="https://www.linkedin.com/posts/high-1",
                title="Distracted on YouTube",
                snippet="Cannot finish my Python YouTube playlist.",
            ),
            SearchResult(
                url="https://www.linkedin.com/posts/low-1",
                canonical_url="https://www.linkedin.com/posts/low-1",
                title="Top 10 marketing channels",
                snippet="Subscribe to our YouTube channel.",
            ),
        ]


class FakeLLMClient:
    async def generate_queries(self, topic: str, count: int = 3) -> list[str]:
        return ["YouTube learning distraction"]

    async def analyze_post(self, result: SearchResult) -> LeadAnalysis:
        if "high-1" in result.url:
            return LeadAnalysis(
                relevance=RelevanceLevel.HIGH,
                score=91,
                identified_problem="YouTube playlist distraction",
                ai_analysis="Explicitly struggles with finishing YouTube playlists.",
            )
        return LeadAnalysis(
            relevance=RelevanceLevel.LOW,
            score=12,
            identified_problem="None",
            ai_analysis="Promotional post.",
        )

    async def draft_outreach(self, result: SearchResult, analysis: LeadAnalysis) -> str:
        return "Hey! Finishing YouTube playlists without distractions is tough."


async def test_pipeline_filters_low_and_deduplicates(tmp_path: Path) -> None:
    repo = LeadRepository(tmp_path / "pipeline.db")
    pipeline = DiscoveryPipeline(FakeSearchProvider(), FakeLLMClient(), repo)

    first_run = await pipeline.run("YouTube learning distractions")
    assert first_run.posts_found == 2
    assert first_run.leads_saved == 1
    assert first_run.low_relevance_skipped == 1
    assert first_run.errors == []

    # Second run should skip the already-saved high-1 lead as a duplicate
    second_run = await pipeline.run("YouTube learning distractions")
    assert second_run.duplicates_skipped == 1
    assert second_run.leads_saved == 0
