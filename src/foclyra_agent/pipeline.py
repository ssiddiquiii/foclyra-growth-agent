"""Deterministic, observable lead discovery pipeline."""

import logging
import re
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, Field

from foclyra_agent.llm.ollama import LLMClient
from foclyra_agent.models import Lead, RelevanceLevel, SearchResult
from foclyra_agent.search.base import SearchProvider
from foclyra_agent.storage.db import LeadRepository

logger = logging.getLogger(__name__)

_LINKEDIN_ACTIVITY_RE = re.compile(r"(?:activity-|urn:li:activity:)(\d{15,22})")


def extract_linkedin_post_date(url: str) -> datetime | None:
    """Decode the creation timestamp embedded in a LinkedIn activity ID."""
    match = _LINKEDIN_ACTIVITY_RE.search(url)
    if not match:
        return None
    try:
        timestamp_ms = int(match.group(1)) >> 22
        return datetime.fromtimestamp(timestamp_ms / 1000.0, tz=UTC)
    except (ValueError, OverflowError, OSError):
        return None


def _resolve_post_datetime(result: SearchResult) -> datetime | None:
    """Best-effort publish datetime from post_date (ISO) or LinkedIn activity ID."""
    if result.post_date:
        try:
            parsed = datetime.fromisoformat(result.post_date.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
        except ValueError:
            pass
    if result.platform == "linkedin":
        return extract_linkedin_post_date(result.url)
    return None


class DiscoverySummary(BaseModel):
    """Structured report returned after a discovery run."""

    topic: str
    queries: list[str] = Field(default_factory=list)
    posts_found: int = 0
    duplicates_skipped: int = 0
    stale_posts_skipped: int = 0
    leads_saved: int = 0
    low_relevance_skipped: int = 0
    errors: list[str] = Field(default_factory=list)


class DiscoveryPipeline:
    """Orchestrates query generation, search, LLM analysis, drafting, and storage."""

    def __init__(
        self,
        search_provider: SearchProvider,
        llm_client: LLMClient,
        repository: LeadRepository,
    ) -> None:
        self.search_provider = search_provider
        self.llm_client = llm_client
        self.repository = repository

    async def run(
        self,
        topic: str,
        queries_count: int = 3,
        results_per_query: int = 10,
        save_low_relevance: bool = False,
        max_posts: int | None = None,
        max_age_days: int | None = 365,
    ) -> DiscoverySummary:
        """Execute a full lead discovery run for the given topic."""
        summary = DiscoverySummary(topic=topic)
        cutoff = (
            datetime.now(UTC) - timedelta(days=max_age_days)
            if max_age_days is not None
            else None
        )

        # 1. Generate targeted search queries
        try:
            queries = await self.llm_client.generate_queries(topic, count=queries_count)
        except Exception as exc:
            logger.warning("Query generation failed, falling back to raw topic: %s", exc)
            summary.errors.append(f"Query generation fallback: {exc}")
            queries = [topic]
        summary.queries = queries

        # 2. Fetch public posts across all generated queries
        seen_urls: set[str] = set()
        candidates: list[SearchResult] = []
        for query in queries:
            if max_posts is not None and len(candidates) >= max_posts:
                break
            try:
                results = await self.search_provider.search(query, count=results_per_query)
            except Exception as exc:
                logger.error("Search failed for query '%s': %s", query, exc)
                summary.errors.append(f"Search failed ({query}): {exc}")
                continue

            for result in results:
                post_dt = _resolve_post_datetime(result)
                if post_dt is not None and not result.post_date:
                    result = result.model_copy(update={"post_date": post_dt.strftime("%Y-%m-%d")})
                if cutoff is not None and post_dt is not None and post_dt < cutoff:
                    summary.stale_posts_skipped += 1
                    continue
                if result.canonical_url in seen_urls or self.repository.exists(result.url):
                    summary.duplicates_skipped += 1
                    continue
                seen_urls.add(result.canonical_url)
                candidates.append(result)
                if max_posts is not None and len(candidates) >= max_posts:
                    break

        summary.posts_found = len(candidates)

        # 3. Analyze each candidate post and draft outreach for qualified leads
        for result in candidates:
            try:
                analysis = await self.llm_client.analyze_post(result)
            except Exception as exc:
                logger.error("LLM analysis failed for %s: %s", result.url, exc)
                summary.errors.append(f"Analysis failed ({result.url}): {exc}")
                continue

            if analysis.relevance == RelevanceLevel.LOW and not save_low_relevance:
                summary.low_relevance_skipped += 1
                continue

            outreach_draft: str | None = None
            if analysis.relevance in (RelevanceLevel.HIGH, RelevanceLevel.MEDIUM):
                try:
                    outreach_draft = await self.llm_client.draft_outreach(result, analysis)
                except Exception as exc:
                    logger.warning("Outreach drafting failed for %s: %s", result.url, exc)
                    summary.errors.append(f"Drafting failed ({result.url}): {exc}")

            lead = Lead(
                url=result.url,
                canonical_url=result.canonical_url,
                title=result.title,
                snippet=result.snippet,
                platform=result.platform,
                author=result.author,
                post_date=result.post_date,
                relevance=analysis.relevance,
                score=analysis.score,
                identified_problem=analysis.identified_problem,
                ai_analysis=analysis.ai_analysis,
                outreach_draft=outreach_draft,
            )
            saved = self.repository.save_lead(lead)
            if saved is not None:
                summary.leads_saved += 1
            else:
                summary.duplicates_skipped += 1

        return summary
