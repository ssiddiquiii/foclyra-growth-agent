"""Tests for the FastAPI dashboard routes."""

from pathlib import Path

import httpx
import respx
from fastapi.testclient import TestClient

from foclyra_agent.config import Settings
from foclyra_agent.models import Lead, RelevanceLevel
from foclyra_agent.web.app import create_app


def test_dashboard_renders_and_updates_lead_status(tmp_path: Path) -> None:
    settings = Settings(database_path=tmp_path / "web.db")
    app = create_app(settings=settings)
    client = TestClient(app)

    # Empty dashboard renders cleanly
    res = client.get("/")
    assert res.status_code == 200
    assert "Foclyra Growth Agent" in res.text

    # Seed a lead and verify it renders and can be approved
    saved = app.state.repo.save_lead(
        Lead(
            url="https://www.linkedin.com/posts/web-1",
            canonical_url="https://www.linkedin.com/posts/web-1",
            title="YouTube focus issue",
            snippet="Too many distractions while studying on YouTube.",
            relevance=RelevanceLevel.HIGH,
            score=88,
            identified_problem="YouTube distractions",
            ai_analysis="High relevance lead.",
            outreach_draft="Hi, saw your post about YouTube focus!",
        )
    )
    assert saved is not None and saved.id is not None

    res = client.get("/?platform=linkedin&sort=recent")
    assert res.status_code == 200
    assert "YouTube focus issue" in res.text
    assert "Reddit (0)" in res.text

    res_reddit = client.get("/?platform=reddit&sort=older")
    assert res_reddit.status_code == 200
    assert "YouTube focus issue" not in res_reddit.text

    approve = client.post(
        f"/leads/{saved.id}/status",
        data={"status": "approved"},
        follow_redirects=False,
    )
    assert approve.status_code == 303
    assert app.state.repo.list_leads()[0].review_status.value == "approved"


def test_health_endpoint_reports_status(tmp_path: Path) -> None:
    settings = Settings(database_path=tmp_path / "health.db")
    client = TestClient(create_app(settings=settings))

    with respx.mock:
        respx.get("http://localhost:11434/api/tags").mock(
            return_value=httpx.Response(200, json={"models": []})
        )
        res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok", "ollama": "ok"}
