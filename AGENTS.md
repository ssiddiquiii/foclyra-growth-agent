# Foclyra Growth Agent — Local Engineering Rules

## Scope & Architecture
- This is a **local-first personal project** (single user, no auth/multi-tenancy needed).
- Keep discovery, LLM, and storage behind their `Protocol` / repository boundaries (`SearchProvider`, `LLMClient`, `LeadRepository`).
- Keep outreach human-in-the-loop (manual review only; no automated posting or authenticated scraping).

## Local Reliability Guardrails
1. **SQLite Concurrency:** Open SQLite connections with `timeout=10.0` and `PRAGMA journal_mode=WAL;` so the Web Dashboard and MCP Server can access `leads.db` safely at the same time.
2. **No Silent Failures:** Surface partial pipeline errors (`DiscoverySummary.errors`) in the dashboard banner, and keep `GET /health` checking DB and Ollama reachability.
3. **Local LLM Defaults:** Keep `"think": False` on Ollama `/api/chat` structured-output calls so local CPU inference stays fast.
4. **Resilient External Calls:** Wrap external search and LLM network calls with `tenacity` retries and explicit timeouts.
5. **Verification:** Run `.venv/bin/ruff check src tests scripts` and `.venv/bin/pytest -v` after code changes.
6. **Git Approval Gate:** Never run `git commit` or `git push` without explicit user approval first.
