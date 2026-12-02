"""Ollama-backed LLM harness with Pydantic structured outputs."""

import logging
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, Field
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from foclyra_agent.models import LeadAnalysis, SearchResult

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class QueryList(BaseModel):
    """Structured list of search queries generated from a user topic."""

    queries: list[str] = Field(min_length=1, max_length=5)


class OutreachDraft(BaseModel):
    """Structured outreach suggestion for human review."""

    message: str = Field(description="Short, empathetic, non-salesy LinkedIn comment or DM draft")


class LLMClient(Protocol):
    """Protocol for any LLM backend (Ollama, OpenAI, Anthropic, etc.)."""

    async def generate_queries(self, topic: str, count: int = 3) -> list[str]: ...
    async def analyze_post(self, result: SearchResult) -> LeadAnalysis: ...
    async def draft_outreach(self, result: SearchResult, analysis: LeadAnalysis) -> str: ...


class OllamaError(RuntimeError):
    """Raised when the local Ollama server returns an error."""


class OllamaLLMClient:
    """Async client for local Ollama inference with JSON schema enforcement."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        classifier_model: str = "qwen3.5:4b",
        drafting_model: str = "qwen3.5:4b",
        timeout: float = 120.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.classifier_model = classifier_model
        self.drafting_model = drafting_model
        self.timeout = timeout

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    async def _chat_structured(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model,
            "stream": False,
            "think": False,
            "format": response_model.model_json_schema(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {"temperature": 0.2},
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, json=payload)
            if response.status_code >= 500:
                raise httpx.TransportError(f"Ollama server error ({response.status_code})")
            if response.status_code != 200:
                raise OllamaError(f"Ollama returned {response.status_code}: {response.text}")
            data = response.json()

        content = data.get("message", {}).get("content", "")
        return response_model.model_validate_json(content)

    async def generate_queries(self, topic: str, count: int = 3) -> list[str]:
        """Expand a broad topic into targeted LinkedIn search queries."""
        system_prompt = (
            "You generate concise web search queries to find people on LinkedIn "
            "who are struggling with YouTube learning distractions, unfinished playlists, "
            "or lack of structured online learning. Do not include site: operators."
        )
        user_prompt = (
            f"Generate {count} distinct search queries (3-7 words each) for this topic:\n"
            f"Topic: {topic}"
        )
        result = await self._chat_structured(
            model=self.classifier_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=QueryList,
        )
        return result.queries[:count]

    async def analyze_post(self, result: SearchResult) -> LeadAnalysis:
        """Classify a discovered post into High, Medium, or Low relevance for Foclyra."""
        system_prompt = (
            "You are a lead qualification analyst for Foclyra, a structured learning "
            "environment that helps people learn from YouTube without distractions.\n"
            "Classify each post strictly using these criteria:\n"
            "- high (score 75-100): Explicit YouTube learning or distraction problems "
            "(e.g., getting distracted by recommendations, unable to finish YouTube courses).\n"
            "- medium (score 40-74): Playlist completion, consistency, or general online "
            "self-learning difficulties where Foclyra could help.\n"
            "- low (score 0-39): General YouTube usage, marketing/promotional posts, or "
            "content with no personal learning struggle."
        )
        user_prompt = (
            f"Post Title: {result.title}\n"
            f"Snippet: {result.snippet}\n"
            f"Platform: {result.platform}\n"
            f"URL: {result.url}"
        )
        return await self._chat_structured(
            model=self.classifier_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=LeadAnalysis,
        )

    async def draft_outreach(self, result: SearchResult, analysis: LeadAnalysis) -> str:
        """Generate a short, human-reviewable outreach suggestion for a qualified lead."""
        system_prompt = (
            "You write short, empathetic, non-salesy LinkedIn replies/DMs for the founder "
            "of Foclyra (a distraction-free structured learning tool for YouTube). "
            "Acknowledge the person's specific problem, offer genuine empathy, and lightly "
            "mention Foclyra without sounding robotic or pushy. Keep it under 3 sentences."
        )
        user_prompt = (
            f"Post Title: {result.title}\n"
            f"Snippet: {result.snippet}\n"
            f"Identified Problem: {analysis.identified_problem}"
        )
        draft = await self._chat_structured(
            model=self.drafting_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=OutreachDraft,
        )
        return draft.message
