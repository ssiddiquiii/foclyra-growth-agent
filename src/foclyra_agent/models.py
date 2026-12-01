"""Core Pydantic data models (contracts) for the Foclyra Growth Agent."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class RelevanceLevel(StrEnum):
    """How closely a post matches Foclyra's target problem."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ReviewStatus(StrEnum):
    """Human-in-the-loop review state for a discovered lead."""

    NEW = "new"
    APPROVED = "approved"
    REJECTED = "rejected"
    CONTACTED = "contacted"


class SearchResult(BaseModel):
    """Raw publicly indexed post returned by a SearchProvider."""

    url: str
    canonical_url: str
    title: str
    snippet: str
    platform: str = "linkedin"
    author: str | None = None
    post_date: str | None = None


class LeadAnalysis(BaseModel):
    """Structured output produced by the local LLM for a single post."""

    relevance: RelevanceLevel
    score: int = Field(ge=0, le=100, description="Relevance score from 0 to 100")
    identified_problem: str = Field(description="Short summary of the user's learning problem")
    ai_analysis: str = Field(description="Brief reasoning for the relevance classification")


class Lead(BaseModel):
    """Full lead record persisted in SQLite and displayed in the dashboard."""

    id: int | None = None
    url: str
    canonical_url: str
    title: str
    snippet: str
    platform: str = "linkedin"
    author: str | None = None
    post_date: str | None = None
    relevance: RelevanceLevel
    score: int = Field(ge=0, le=100)
    identified_problem: str
    ai_analysis: str
    outreach_draft: str | None = None
    discovery_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    review_status: ReviewStatus = ReviewStatus.NEW