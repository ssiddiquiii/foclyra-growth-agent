"""FastAPI application serving the Foclyra Growth Agent dashboard."""

import logging
from pathlib import Path
from typing import Annotated
from urllib.parse import quote_plus

import httpx
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from foclyra_agent.config import Settings, get_settings
from foclyra_agent.llm.ollama import OllamaLLMClient
from foclyra_agent.models import RelevanceLevel, ReviewStatus
from foclyra_agent.pipeline import DiscoveryPipeline
from foclyra_agent.search.base import SearchProvider
from foclyra_agent.search.brave import BraveSearchProvider
from foclyra_agent.search.duckduckgo import DuckDuckGoSearchProvider
from foclyra_agent.search.hackernews import HackerNewsSearchProvider
from foclyra_agent.storage.db import LeadRepository

TEMPLATES_DIR = Path(__file__).parent / "templates"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI dashboard application."""
    cfg = settings or get_settings()
    logging.basicConfig(level=getattr(logging, cfg.log_level.upper(), logging.INFO))

    app = FastAPI(title="Foclyra Growth Agent", version="0.1.0")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    repo = LeadRepository(cfg.database_path)
    app.state.repo = repo
    app.state.settings = cfg

    @app.get("/health")
    async def health() -> dict:
        """Check local SQLite and Ollama reachability."""
        db_ok = True
        try:
            repo.list_leads()
        except Exception:
            db_ok = False

        ollama_ok = False
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{cfg.ollama_base_url.rstrip('/')}/api/tags")
                ollama_ok = resp.status_code == 200
        except Exception:
            ollama_ok = False

        return {
            "status": "ok" if (db_ok and ollama_ok) else "degraded",
            "database": "ok" if db_ok else "error",
            "ollama": "ok" if ollama_ok else "unreachable",
        }

    @app.get("/", response_class=HTMLResponse)
    async def dashboard(
        request: Request,
        platform: str | None = None,
        relevance: str | None = None,
        status: str | None = None,
        sort: str = "recent",
        message: str | None = None,
    ) -> HTMLResponse:
        platform_filter = (
            platform.lower() if platform in ("reddit", "linkedin", "hackernews") else None
        )
        rel_filter = RelevanceLevel(relevance) if relevance in RelevanceLevel else None
        status_filter = ReviewStatus(status) if status in ReviewStatus else None
        sort_key = sort if sort in ("recent", "older", "score") else "recent"

        leads = repo.list_leads(
            relevance=rel_filter,
            status=status_filter,
            platform=platform_filter,
            sort=sort_key,
        )
        platform_counts = repo.count_by_platform()
        total_leads = sum(platform_counts.values())
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "leads": leads,
                "selected_platform": platform_filter or "",
                "selected_relevance": relevance or "",
                "selected_status": status or "",
                "selected_sort": sort_key,
                "platform_counts": platform_counts,
                "total_leads": total_leads,
                "message": message,
                "relevance_levels": list(RelevanceLevel),
                "review_statuses": list(ReviewStatus),
            },
        )

    @app.post("/discover")
    async def run_discovery(
        topic: Annotated[str, Form()],
        platform: Annotated[str, Form()] = "reddit",
        timelimit: Annotated[str, Form()] = "",
    ) -> RedirectResponse:
        cleaned = topic.strip()
        if not cleaned:
            return RedirectResponse("/?message=Please+enter+a+search+topic.", status_code=303)

        provider: SearchProvider
        if cfg.search_provider.lower() == "brave":
            if not cfg.brave_api_key:
                return RedirectResponse(
                    "/?message=BRAVE_API_KEY+is+not+set+in+.env.", status_code=303
                )
            provider = BraveSearchProvider(api_key=cfg.brave_api_key)
        elif platform == "hackernews":
            provider = HackerNewsSearchProvider()
        else:
            platforms = ("reddit", "linkedin") if platform == "both" else (platform,)
            tl = timelimit if timelimit in ("d", "w", "m") else None
            provider = DuckDuckGoSearchProvider(platforms=platforms, timelimit=tl)

        llm = OllamaLLMClient(
            base_url=cfg.ollama_base_url,
            classifier_model=cfg.classifier_model,
            drafting_model=cfg.drafting_model,
        )
        pipeline = DiscoveryPipeline(provider, llm, repo)
        summary = await pipeline.run(
            cleaned, queries_count=2, results_per_query=5, max_posts=5
        )
        msg = (
            f"Found {summary.posts_found} new posts, "
            f"saved {summary.leads_saved} qualified leads, "
            f"skipped {summary.duplicates_skipped} duplicates"
        )
        if summary.stale_posts_skipped:
            msg += f", skipped {summary.stale_posts_skipped} old (>1yr)"
        msg += "."
        if summary.errors:
            msg += f" ({len(summary.errors)} warning(s): {summary.errors[0]})"
        return RedirectResponse(f"/?message={quote_plus(msg)}", status_code=303)

    @app.post("/leads/{lead_id}/status")
    async def update_status(
        lead_id: int,
        status: Annotated[ReviewStatus, Form()],
    ) -> RedirectResponse:
        updated = repo.update_review_status(lead_id, status)
        if not updated:
            raise HTTPException(status_code=404, detail="Lead not found")
        return RedirectResponse("/", status_code=303)

    @app.post("/leads/{lead_id}/draft")
    async def update_draft(
        lead_id: int,
        outreach_draft: Annotated[str, Form()],
    ) -> RedirectResponse:
        updated = repo.update_outreach_draft(lead_id, outreach_draft.strip())
        if not updated:
            raise HTTPException(status_code=404, detail="Lead not found")
        return RedirectResponse("/?message=Outreach+draft+saved.", status_code=303)

    return app


app = create_app()
