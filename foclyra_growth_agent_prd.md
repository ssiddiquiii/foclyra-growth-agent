# Product Requirements Document (PRD)
## Foclyra Growth Agent

**Version:** 1.0  
**Project Type:** Local AI Agent  
**Status:** Planned

### 1. Product Overview

Foclyra Growth Agent is a locally running AI-powered lead discovery system that identifies people discussing YouTube learning problems on LinkedIn.

It analyses publicly available posts, identifies potential Foclyra users, scores their relevance and saves qualified leads for manual review and outreach.

### 2. Problem Statement

People use YouTube for educational purposes but often face problems such as:

- Distractions while watching educational videos.
- Difficulty completing YouTube playlists.
- Lack of structured learning.
- Difficulty maintaining learning consistency.

Foclyra provides a structured learning environment to address these problems.

### 3. Product Objective

Build an AI agent that can:

1. Discover relevant public LinkedIn discussions.
2. Identify educational learning problems.
3. Evaluate whether Foclyra can provide a solution.
4. Assign relevance scores to potential leads.
5. Store qualified leads.
6. Generate personalised outreach suggestions for human review.

### 4. Target Users

**Primary user:** Foclyra product owner.

**Target audience:** People discussing YouTube learning difficulties, distractions and problems with online learning.

### 5. Core Features

| Feature | Description |
|---|---|
| Post Discovery | Find publicly indexed LinkedIn posts. |
| AI Classification | Identify relevant learning problems. |
| Lead Scoring | Assign relevance scores. |
| Lead Storage | Save qualified posts and metadata. |
| Lead Dashboard | Review and manage discovered leads. |
| Outreach Drafting | Generate personalised response suggestions. |

### 6. Proposed Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Local LLM | Qwen 3.5 4B via Ollama (provisional) |
| Search Provider | Brave Search API (initial candidate) |
| Agent Orchestration | Python |
| MCP Integration | Python MCP SDK / FastMCP |
| Backend | FastAPI |
| Database | SQLite |
| Frontend | React + Vite |
| Validation | Pydantic |
| Testing | Pytest |
| Code Quality | Ruff |

### 7. System Workflow

1. User provides a search topic.
2. Agent generates relevant search queries.
3. Search service retrieves publicly indexed results.
4. Local LLM analyses the available post information.
5. Agent classifies and scores potential leads.
6. Qualified results are stored in SQLite.
7. User reviews leads in the dashboard.
8. Agent generates outreach drafts.
9. User manually approves and performs outreach.

### 8. Lead Qualification

The agent should classify posts into:

- **High Relevance:** Explicit YouTube learning or distraction problems.
- **Medium Relevance:** Playlist completion or online learning difficulties.
- **Low Relevance:** General YouTube usage without a learning problem.

Each lead should include:

- Post URL
- Post title or available snippet
- Source platform
- Identified problem
- Relevance score
- AI analysis
- Discovery date
- Review status

### 9. Non-Functional Requirements

- Local LLM inference.
- Secure API key management.
- Modular and maintainable architecture.
- Structured logging and error handling.
- API timeout and retry handling.
- Duplicate lead detection.
- Input and output validation.
- Unit and integration testing.
- Responsible handling of publicly available data.

### 10. Development Phases

| Phase | Deliverable |
|---|---|
| 0 | Requirements and architecture documentation |
| 1 | Python project foundation |
| 2 | Public post discovery |
| 3 | Database and lead management |
| 4 | Local LLM integration |
| 5 | Custom MCP Server |
| 6 | FastAPI and React dashboard |
| 7 | Testing and production hardening |

### 11. MVP Acceptance Criteria

The first usable version should:

- Discover publicly indexed LinkedIn posts using search queries.
- Analyse results using a local LLM.
- Correctly classify relevant and irrelevant posts against a manually labelled evaluation dataset.
- Store and retrieve qualified leads.
- Prevent duplicate lead entries.
- Generate outreach drafts for human review.
- Handle API failures without crashing the application.
- Pass automated tests for core functionality.

### 12. Out of Scope

The initial version will NOT:

- Scrape LinkedIn behind authentication.
- Bypass LinkedIn access restrictions.
- Automatically send connection requests or messages.
- Automatically comment on LinkedIn posts.
- Make autonomous purchasing or marketing decisions.

All outreach will remain under human approval.

---

**Project Vision:** Build a reliable, locally running AI-powered lead discovery system that helps Foclyra find people who genuinely need its solution.
