"""SQLite lead repository with URL canonicalization and duplicate prevention."""

import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from foclyra_agent.models import Lead, RelevanceLevel, ReviewStatus

_HOST_ALIASES: dict[str, str] = {
    "reddit.com": "www.reddit.com",
    "old.reddit.com": "www.reddit.com",
    "np.reddit.com": "www.reddit.com",
    "linkedin.com": "www.linkedin.com",
    "m.linkedin.com": "www.linkedin.com",
}

_SORT_CLAUSES: dict[str, str] = {
    "recent": "ORDER BY discovery_date DESC, score DESC",
    "older": "ORDER BY discovery_date ASC, score DESC",
    "score": "ORDER BY score DESC, discovery_date DESC",
}


def canonicalize_url(url: str) -> str:
    """Normalize a URL by stripping query params, fragments, trailing slashes, and host aliases."""
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower() or "https"
    raw_netloc = parsed.netloc.lower()
    netloc = _HOST_ALIASES.get(raw_netloc, raw_netloc)
    path = parsed.path.rstrip("/")
    return urlunparse((scheme, netloc, path, "", "", ""))


class LeadRepository:
    """Thin SQLite wrapper for storing and reviewing qualified leads."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    canonical_url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    snippet TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    author TEXT,
                    post_date TEXT,
                    relevance TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    identified_problem TEXT NOT NULL,
                    ai_analysis TEXT NOT NULL,
                    outreach_draft TEXT,
                    discovery_date TEXT NOT NULL,
                    review_status TEXT NOT NULL
                )
                """
            )

    def exists(self, url: str) -> bool:
        """Check if a lead with this canonical URL is already stored."""
        canonical = canonicalize_url(url)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM leads WHERE canonical_url = ?",
                (canonical,),
            ).fetchone()
            return row is not None

    def save_lead(self, lead: Lead) -> Lead | None:
        """Insert a new lead. Returns None if canonical_url already exists."""
        canonical = canonicalize_url(lead.canonical_url or lead.url)
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO leads (
                        url, canonical_url, title, snippet, platform, author, post_date,
                        relevance, score, identified_problem, ai_analysis,
                        outreach_draft, discovery_date, review_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lead.url,
                        canonical,
                        lead.title,
                        lead.snippet,
                        lead.platform,
                        lead.author,
                        lead.post_date,
                        lead.relevance.value,
                        lead.score,
                        lead.identified_problem,
                        lead.ai_analysis,
                        lead.outreach_draft,
                        lead.discovery_date.isoformat(),
                        lead.review_status.value,
                    ),
                )
                return lead.model_copy(
                    update={"id": cursor.lastrowid, "canonical_url": canonical}
                )
        except sqlite3.IntegrityError:
            # Duplicate canonical_url — safely skip
            return None

    def list_leads(
        self,
        relevance: RelevanceLevel | None = None,
        status: ReviewStatus | None = None,
        platform: str | None = None,
        sort: str = "recent",
    ) -> list[Lead]:
        """Return stored leads filtered by platform/relevance/status and sorted."""
        query = "SELECT * FROM leads WHERE 1=1"
        params: list[str] = []
        if platform:
            query += " AND platform = ?"
            params.append(platform.lower())
        if relevance:
            query += " AND relevance = ?"
            params.append(relevance.value)
        if status:
            query += " AND review_status = ?"
            params.append(status.value)
        order_by = _SORT_CLAUSES.get(sort, _SORT_CLAUSES["recent"])
        query += f" {order_by}"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_lead(row) for row in rows]

    def count_by_platform(self) -> dict[str, int]:
        """Return lead counts grouped by platform."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT platform, COUNT(*) AS cnt FROM leads GROUP BY platform"
            ).fetchall()
        return {row["platform"]: row["cnt"] for row in rows}

    def update_review_status(self, lead_id: int, status: ReviewStatus) -> bool:
        """Update a lead's human review status."""
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE leads SET review_status = ? WHERE id = ?",
                (status.value, lead_id),
            )
            return cursor.rowcount > 0

    def update_outreach_draft(self, lead_id: int, draft: str) -> bool:
        """Save an edited or regenerated outreach draft."""
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE leads SET outreach_draft = ? WHERE id = ?",
                (draft, lead_id),
            )
            return cursor.rowcount > 0

    @staticmethod
    def _row_to_lead(row: sqlite3.Row) -> Lead:
        return Lead(
            id=row["id"],
            url=row["url"],
            canonical_url=row["canonical_url"],
            title=row["title"],
            snippet=row["snippet"],
            platform=row["platform"],
            author=row["author"],
            post_date=row["post_date"],
            relevance=RelevanceLevel(row["relevance"]),
            score=row["score"],
            identified_problem=row["identified_problem"],
            ai_analysis=row["ai_analysis"],
            outreach_draft=row["outreach_draft"],
            discovery_date=datetime.fromisoformat(row["discovery_date"]),
            review_status=ReviewStatus(row["review_status"]),
        )