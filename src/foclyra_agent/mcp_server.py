"""MCP server exposing Foclyra Growth Agent tools to external AI clients."""

from mcp.server.mcpserver import MCPServer

from foclyra_agent.config import get_settings
from foclyra_agent.llm.ollama import OllamaLLMClient
from foclyra_agent.models import RelevanceLevel
from foclyra_agent.pipeline import DiscoveryPipeline
from foclyra_agent.search.base import SearchProvider
from foclyra_agent.search.brave import BraveSearchProvider
from foclyra_agent.search.duckduckgo import DuckDuckGoSearchProvider
from foclyra_agent.storage.db import LeadRepository

mcp = MCPServer("foclyra-growth-agent")


def _build_search_provider(platform: str, timelimit: str) -> SearchProvider:
    cfg = get_settings()
    if cfg.search_provider.lower() == "brave":
        return BraveSearchProvider(api_key=cfg.brave_api_key)
    platforms = ("reddit", "linkedin") if platform == "both" else (platform,)
    tl = timelimit if timelimit in ("d", "w", "m") else None
    return DuckDuckGoSearchProvider(platforms=platforms, timelimit=tl)


@mcp.tool()
async def discover_leads(
    topic: str,
    platform: str = "both",
    timelimit: str = "m",
) -> dict:
    """Discover, score, and store public posts about YouTube learning struggles."""
    cfg = get_settings()
    repo = LeadRepository(cfg.database_path)
    provider = _build_search_provider(platform=platform, timelimit=timelimit)
    llm = OllamaLLMClient(
        base_url=cfg.ollama_base_url,
        classifier_model=cfg.classifier_model,
        drafting_model=cfg.drafting_model,
    )
    pipeline = DiscoveryPipeline(provider, llm, repo)
    summary = await pipeline.run(topic)
    return summary.model_dump()

@mcp.tool()
async def list_qualified_leads(relevance: str | None = None) -> list[dict]:
    """List stored leads from SQLite, optionally filtered by 'high' or 'medium'."""
    cfg = get_settings()
    repo = LeadRepository(cfg.database_path)
    rel_filter = RelevanceLevel(relevance) if relevance in RelevanceLevel else None
    leads = repo.list_leads(relevance=rel_filter)
    return [lead.model_dump(mode="json") for lead in leads]

if __name__ == "__main__":
    mcp.run()
