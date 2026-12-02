# Foclyra Growth Agent

A locally running, zero-budget AI lead discovery harness for **Foclyra** that finds public discussions (on Reddit, Hacker News, and LinkedIn) about YouTube learning struggles, scores their relevance using a local LLM (Ollama), deduplicates and stores qualified leads in SQLite, and drafts personalized outreach suggestions for human review.

## Features

- **Zero-Cost Multi-Platform Discovery:** Searches public posts on **Reddit** and **LinkedIn** via `ddgs` and **Hacker News** via the official Algolia API—no API keys or credit cards required (optional `BraveSearchProvider` also supported).
- **Local LLM Harness:** Uses Ollama (`qwen3.5:4b` by default) with strict Pydantic JSON-schema structured outputs and `"think": False` for fast local CPU inference. Achieves **8/8 (100%)** on `evals/dataset.json`.
- **SQLite Storage & Deduplication:** Uses `PRAGMA journal_mode=WAL` with `timeout=10.0` for safe concurrent access, plus `canonicalize_url()` to prevent duplicate leads.
- **Dual Interfaces (Web UI + MCP Server):**
  - **FastAPI + Jinja2 Dashboard:** Run discovery by platform/freshness, filter leads, edit outreach drafts, and mark leads as `approved`, `contacted`, or `rejected` (plus `GET /health` for DB and Ollama checks).
  - **Custom MCP Server:** Exposes `discover_leads` and `list_qualified_leads` tools to external AI clients over the Model Context Protocol.
- **Tests & Evals:** Automated unit/integration tests (`pytest` + `respx`) and a manually labelled evaluation dataset (`evals/dataset.json`).

## Tech Stack

| Component | Technology |
|---|---|
| **Language** | Python 3.11+ |
| **Local LLM** | Ollama (`qwen3.5:4b`, `think=False`, JSON-schema structured outputs) |
| **Search Providers** | `ddgs` (Reddit & LinkedIn), Hacker News Algolia API, Brave Search API (optional) |
| **Web Dashboard** | FastAPI + Jinja2 + Uvicorn |
| **MCP Integration** | Official Python MCP SDK (`MCPServer`) |
| **Database** | SQLite (`WAL` mode + URL canonicalization) |
| **Validation & Config** | Pydantic + `pydantic-settings` |
| **HTTP & Resilience** | `httpx` + `tenacity` retries |
| **Testing & Linting** | Pytest, `pytest-asyncio`, `respx`, Ruff |

## Architecture

```mermaid
flowchart LR
    subgraph Entry["1. Entry Points"]
        U["User (Browser)"] --> UI["Web Dashboard (FastAPI + Jinja2)"]
        AI["AI Client"] --> MCP["MCP Server (discover_leads, list_leads)"]
    end

    subgraph Search["2. Query & Pluggable Search"]
        UI --> Pipe["Discovery Pipeline"]
        MCP --> Pipe
        Pipe --> QG["Query Gen (Ollama qwen3.5:4b)"]
        QG --> SP{"SearchProvider (Protocol)"}
        SP -->|"Free"| DDG["Reddit / LinkedIn (ddgs)"]
        SP -->|"Free API"| HN["Hacker News (Algolia)"]
        SP -->|"Optional"| Brave["Brave Search API"]
    end

    subgraph AI_DB["3. Filter, Score & Save"]
        DDG & HN & Brave --> Dedup["URL Canonicalizer (No Duplicates)"]
        Dedup --> LLM["Score + Draft (Ollama + Pydantic)"]
        LLM -->|"High / Medium"| DB[("SQLite WAL (data/leads.db)")]
    end

    subgraph Action["4. Human-in-the-Loop"]
        DB -->|"Review & Edit"| Review["Approve & Manual Outreach"]
    end
```

## Project Structure

```text
foclyra_growth_agent/
├── AGENTS.md                          # Local engineering & reliability guardrails
├── docs/
│   └── foclyra_growth_agent_prd.md    # Product Requirements Document (PRD)
├── evals/dataset.json                 # Manually labelled evaluation dataset
├── scripts/run_eval.py                # Local LLM classification accuracy script
├── src/foclyra_agent/
│   ├── config.py                      # Type-safe Settings via pydantic-settings
│   ├── mcp_server.py                  # MCP Server (discover_leads, list_qualified_leads)
│   ├── models.py                      # Core Pydantic contracts (Lead, LeadAnalysis, etc.)
│   ├── pipeline.py                    # Deterministic discovery orchestrator
│   ├── llm/ollama.py                  # Ollama structured-output LLM harness
│   ├── search/
│   │   ├── base.py                    # Pluggable SearchProvider protocol
│   │   ├── brave.py                   # Optional Brave Search API provider
│   │   ├── duckduckgo.py              # Zero-cost Reddit/LinkedIn provider (ddgs)
│   │   └── hackernews.py              # Zero-cost Hacker News Algolia API provider
│   ├── storage/db.py                  # SQLite WAL repository + URL canonicalization
│   └── web/
│       ├── app.py                     # FastAPI routes + /health check
│       └── templates/index.html       # Lead review dashboard
└── tests/                             # Pytest unit & integration tests
```

## Quickstart

### 1. Set up the environment
```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env
```
The default configuration (`SEARCH_PROVIDER=duckduckgo`) works **out of the box with no API keys**. *(Optionally set `SEARCH_PROVIDER=brave` and `BRAVE_API_KEY` in `.env` if you have a Brave Search key.)*

### 2. Start Ollama & pull the local model
```bash
ollama pull qwen3.5:4b
```

### 3. Run the dashboard (or MCP server)
```bash
# Web Dashboard
.venv/bin/uvicorn foclyra_agent.web.app:app --reload
```
Open [http://localhost:8000](http://localhost:8000) in your browser (healthcheck available at `/health`).

```bash
# Optional: Run as an MCP Server (stdio)
.venv/bin/python -m foclyra_agent.mcp_server
```

## Testing & Evaluation

```bash
# Lint & unit/integration tests (mocked — no API keys needed)
.venv/bin/ruff check src tests scripts
.venv/bin/pytest -v

# Run local LLM evaluation against evals/dataset.json (requires Ollama running)
.venv/bin/python scripts/run_eval.py
```

## Out of Scope (v1)

- No authenticated LinkedIn scraping or access-control bypass.
- No automated DMs, comments, or connection requests — all outreach remains under human approval.
