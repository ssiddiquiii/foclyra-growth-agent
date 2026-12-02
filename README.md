# Foclyra Growth Agent

A locally running, modular AI lead discovery harness for **Foclyra** that finds publicly indexed LinkedIn discussions about YouTube learning struggles, scores their relevance using a local LLM (Ollama), deduplicates and stores qualified leads in SQLite, and drafts personalized outreach suggestions for human review.

## Features

- **Public Post Discovery:** Searches publicly indexed LinkedIn posts via the Brave Search API (no authenticated scraping or ToS bypass).
- **Local LLM Harness:** Uses Ollama (`qwen3.5:4b` by default) with strict Pydantic JSON-schema structured outputs for query expansion, lead classification (`high` / `medium` / `low`), and outreach drafting.
- **SQLite Storage & Deduplication:** Canonicalizes LinkedIn URLs (stripping tracking parameters and trailing slashes) to prevent duplicate leads.
- **Human-in-the-Loop Dashboard:** Single-process FastAPI + Jinja2 web UI to run discovery, filter leads, edit outreach drafts, and mark leads as `approved`, `contacted`, or `rejected`.
- **Tests & Evals:** Automated unit/integration tests (`pytest` + `respx`) and a manually labelled evaluation dataset (`evals/dataset.json`).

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
├── evals/dataset.json                 # Manually labelled evaluation dataset
├── scripts/run_eval.py                # Local LLM classification accuracy script
├── src/foclyra_agent/
│   ├── config.py                      # Type-safe Settings via pydantic-settings
│   ├── models.py                      # Core Pydantic contracts (Lead, LeadAnalysis, etc.)
│   ├── pipeline.py                    # Deterministic discovery orchestrator
│   ├── llm/ollama.py                  # Ollama structured-output LLM harness
│   ├── search/
│   │   ├── base.py                    # Pluggable SearchProvider protocol
│   │   └── brave.py                   # Brave Search API implementation
│   ├── storage/db.py                  # SQLite repository + URL canonicalization
│   └── web/
│       ├── app.py                     # FastAPI routes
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
Edit `.env` and add your `BRAVE_API_KEY` (from [Brave Search API](https://api.search.brave.com/)).

### 2. Start Ollama & pull the local model
```bash
ollama pull qwen3.5:4b
```

### 3. Run the dashboard
```bash
.venv/bin/uvicorn foclyra_agent.web.app:app --reload
```
Open [http://localhost:8000](http://localhost:8000) in your browser.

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
