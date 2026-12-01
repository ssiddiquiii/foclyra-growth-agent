"""FastAPI application serving the Foclyra Growth Agent dashboard."""

import logging
from pathlib import Path
from typing import Annotated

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

    @app.get("/", response_class=HTMLResponse)
    async def dashboard(
        request: Request,
        relevance: str | None = None,
        status: str | None = None,
        message: str | None = None,
    ) -> HTMLResponse:
        rel_filter = RelevanceLevel(relevance) if relevance in RelevanceLevel else None
        status_filter = ReviewStatus(status) if status in ReviewStatus else None
        leads = repo.list_leads(relevance=rel_filter, status=status_filter)
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "leads": leads,
                "selected_relevance": relevance or "",
                "selected_status": status or "",
                "message": message,
                "relevance_levels": list(RelevanceLevel),
                "review_statuses": list(ReviewStatus),
            },
        )

    @app.post("/discover")
    async def run_discovery(
        topic: Annotated[str, Form()],
        platform: Annotated[str, Form()] = "both",
        timelimit: Annotated[str, Form()] = "m",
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
        summary = await pipeline.run(cleaned)
        msg = (
            f"Found+{summary.posts_found}+new+posts,+"
            f"saved+{summary.leads_saved}+qualified+leads,+"
            f"skipped+{summary.duplicates_skipped}+duplicates."
        )
        return RedirectResponse(f"/?message={msg}", status_code=303)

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
