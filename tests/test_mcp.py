"""Unit tests for the Foclyra MCP server tools."""

from pathlib import Path

from foclyra_agent.config import Settings
from foclyra_agent.mcp_server import list_qualified_leads, mcp
from foclyra_agent.models import Lead, RelevanceLevel
from foclyra_agent.storage.db import LeadRepository


async def test_mcp_registers_both_tools() -> None:
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    assert {"discover_leads", "list_qualified_leads"}.issubset(tool_names)


async def test_list_qualified_leads_filters_by_relevance(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "mcp_test.db"
    repo = LeadRepository(db_path)
    repo.save_lead(
        Lead(
            url="https://www.reddit.com/r/productivity/comments/1/yt/",
            canonical_url="https://www.reddit.com/r/productivity/comments/1/yt",
            title="YouTube distraction",
            snippet="Can't stop watching Shorts during study.",
            platform="reddit",
            relevance=RelevanceLevel.HIGH,
            score=90,
            identified_problem="YouTube distraction",
            ai_analysis="High relevance.",
        )
    )
    repo.save_lead(
        Lead(
            url="https://www.reddit.com/r/productivity/comments/2/general/",
            canonical_url="https://www.reddit.com/r/productivity/comments/2/general",
            title="Online study tips",
            snippet="Looking for structured study routines.",
            platform="reddit",
            relevance=RelevanceLevel.MEDIUM,
            score=60,
            identified_problem="Lack of structure",
            ai_analysis="Medium relevance.",
        )
    )

    monkeypatch.setattr(
        "foclyra_agent.mcp_server.get_settings",
        lambda: Settings(database_path=db_path),
    )

    all_leads = await list_qualified_leads()
    assert len(all_leads) == 2

    high_only = await list_qualified_leads(relevance="high")
    assert len(high_only) == 1
    assert high_only[0]["title"] == "YouTube distraction"
