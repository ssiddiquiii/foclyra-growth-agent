"""Unit tests for SQLite storage and URL canonicalization."""

from pathlib import Path

from foclyra_agent.models import Lead, RelevanceLevel, ReviewStatus
from foclyra_agent.storage.db import LeadRepository, canonicalize_url


def test_canonicalize_url_strips_tracking_and_trailing_slash() -> None:
    raw = "HTTPS://WWW.LinkedIn.com/posts/user-123/?utm_source=share&trk=public#top"
    assert canonicalize_url(raw) == "https://www.linkedin.com/posts/user-123"


def test_save_deduplicates_and_updates_status(tmp_path: Path) -> None:
    repo = LeadRepository(tmp_path / "leads.db")
    lead = Lead(
        url="https://www.linkedin.com/posts/abc?utm_source=feed",
        canonical_url="https://www.linkedin.com/posts/abc",
        title="YouTube distraction problem",
        snippet="Cannot finish playlists without getting distracted.",
        relevance=RelevanceLevel.HIGH,
        score=90,
        identified_problem="YouTube distraction",
        ai_analysis="Explicit learning distraction on YouTube.",
        outreach_draft="Hey, totally relate to YouTube distractions!",
    )

    first = repo.save_lead(lead)
    assert first is not None and first.id is not None
    assert repo.exists(lead.url) is True

    # Duplicate with different query string should be skipped
    duplicate = lead.model_copy(update={"url": "https://www.linkedin.com/posts/abc/"})
    assert repo.save_lead(duplicate) is None

    # Status and draft updates
    assert repo.update_review_status(first.id, ReviewStatus.APPROVED) is True
    assert repo.update_outreach_draft(first.id, "Updated draft") is True

    approved = repo.list_leads(status=ReviewStatus.APPROVED)
    assert len(approved) == 1
    assert approved[0].outreach_draft == "Updated draft"

    with repo._connect() as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    assert mode.lower() == "wal"
