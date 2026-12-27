# The Daily Brief

The Daily Brief is a project progress monitoring and reporting system.

In software teams, day-to-day updates end up split between Slack threads and GitHub commits. Checking both platforms separately makes it harder to see what was finished, what decisions were made, and what is currently blocking progress. This project brings those sources into a single PostgreSQL database, links commits and Slack discussions to their projects, extracts key updates using Groq, and displays the results in a Streamlit dashboard.

---

## System Architecture

The repository is split into four main parts:

1. **PostgreSQL Database (`Database/`)** — 20 normalized relational tables hosted on Neon and developed with DBeaver. Stores users, projects, workspaces, repositories, channels, external accounts, unified activity events, platform-specific details, extracted insights, and daily briefings.
2. **Slack Module (`OurSlack/`)** — Connects to the Slack API, fetches public/private channels (skipping archived ones), pulls paginated messages and thread replies, resolves user info, and uses Groq with Pydantic models to extract structured updates.
3. **GitHub & API Backend (`Git_Analyzer/`)** — FastAPI service that fetches the 50 most recent commits from a GitHub repository, filters out merge commits, bots, and trivial commit messages, generates a three-bullet Groq summary, and matches related Slack and GitHub events (`activity_matcher.py`).
4. **Streamlit Dashboard (`frontend_db_demo.py`, `app.py`)** — Connects to PostgreSQL via `psycopg2`, loads the SQL queries from `Database/queries.sql`, calls the PostgreSQL stored functions, and renders KPIs, charts, synthesized briefings, decisions, and open blockers.

Architecture and UML diagrams (ERD, System Architecture & Component, Use Case, Sequence, Activity, and State Machine diagrams) are stored in `Architecture Diagram.png` and `System Modelling Diagrams/`.

---

## Repository Structure

```text
The_Daily_Brief-main/
├── Architecture Diagram.png
├── README.md
├── .env.example
├── .gitignore
├── app.py                        # Streamlit dashboard (standalone query version)
├── frontend_db_demo.py           # Main Streamlit dashboard backed by Database/queries.sql & stored functions
├── backend_requirement.txt       # FastAPI & backend dependencies
├── frontend_req.txt              # Streamlit, Plotly, Pandas, psycopg2 dependencies
│
├── Database/
│   ├── schema.sql                # 20 tables with PKs, FKs, UNIQUE, and CHECK constraints
│   ├── sample_data.sql           # Sample dataset populating all 20 tables
│   ├── views.sql                 # 2 views: activity_details_view, slack_decisions_view
│   ├── functions.sql             # 2 PL/pgSQL functions
│   ├── triggers.sql              # 2 trigger functions (4 triggers total)
│   ├── indexes.sql               # 5 indexes (including 2 partial indexes)
│   ├── queries.sql               # Dashboard & analytical SQL queries
│   └── transactions.sql          # 6 transaction and rollback examples
│
├── Git_Analyzer/
│   ├── main.py                   # FastAPI app (/api/dashboard, /api/slack, /api/slack-feed)
│   ├── git_analyzer.py           # GitHub commit fetcher, noise filter, Groq summarizer
│   ├── activity_matcher.py       # Matches Slack updates and GitHub commits
│   └── tests/                    # Pytest unit tests for auth, filtering, matching, output, summaries
│
├── OurSlack/
│   ├── main.py                   # Slack extraction pipeline entry point
│   ├── requirements.txt          # slack-sdk, groq, python-dotenv, pydantic
│   ├── requirements-dev.txt      # Includes pytest
│   ├── .env.example
│   ├── ourslack/                 # authentication, channels, client, extractor, messages, output, processor, threads, users
│   └── tests/                    # Pytest unit tests for all ourslack modules
│
└── System Modelling Diagrams/
    ├── Activity Diagrams.png
    ├── Entity Relationship Diagram.png
    ├── Sequence Diagram.png
    ├── State Machine Diagram.png
    ├── System Arch And Component Diagram.png
    └── Use Case Diagram.png
```

---

## Database Overview

Although the course brief suggests MySQL, PostgreSQL (hosted on Neon) was used with instructor approval to support PL/pgSQL functions, deferred constraint triggers, and partial indexes.

### Schema (20 Tables)

- **Core Entities:** `user`, `project`, `workspace`, `repository`, `external_account`, `channel`, `activity_event`
- **Associative Tables:** `project_member`, `workspace_member`, `project_repository`, `project_channel`, `event_project`, `insight_event`
- **Platform-Specific Details:** `github_commit_detail`, `slack_thread`, `slack_message_detail`
- **Analysis & Reporting:** `activity_relationship`, `insight`, `daily_brief`, `briefing_item`

### Views (`Database/views.sql`)

- `activity_details_view` — Joins `project`, `event_project`, and `activity_event`, deriving the source (`github`, `slack`, or `unknown`) from `event_type`.
- `slack_decisions_view` — Joins `insight`, `project`, `insight_event`, and `activity_event` to return decision-type insights linked to Slack messages.

### Stored Functions (`Database/functions.sql`)

- `get_project_activity_summary(p_project_id, p_start_date, p_end_date)` — Validates inputs and returns total activities, GitHub commit counts, and Slack message counts for a project over an inclusive date range.
- `get_daily_brief_details(p_project_id, p_report_date)` — Validates inputs and returns the daily briefing with its ordered `briefing_item` entries, linked activities, and linked insights using `LEFT JOIN`s.

### Triggers (`Database/triggers.sql`)

- **Activity Source Validation (`validate_activity_source`)** — Attached as three deferred constraint triggers (`check_activity_source`, `check_github_activity_source`, `check_slack_activity_source`) on `activity_event`, `github_commit_detail`, and `slack_message_detail`. Verifies that GitHub events only have GitHub detail rows and Slack events only have Slack detail rows.
- **Briefing Item Project Validation (`validate_briefing_item_project`)** — Attached as a `BEFORE INSERT OR UPDATE` trigger (`check_briefing_item_project`) on `briefing_item`. Ensures every briefing item references at least one event or insight and that the referenced record belongs to the same project as the parent `daily_brief`.

### Indexes (`Database/indexes.sql`)

- `idx_activity_event_timestamp` on `activity_event("timestamp")`
- `idx_event_project_project` on `event_project(project_id, event_id)`
- `idx_daily_brief_date` on `daily_brief(generated_for_date)`
- `idx_insight_open_blockers` (partial index for open/unresolved blockers, issues, and risks)
- `idx_insight_decisions` (partial index for decision insights by `project_id`)

### SQL Queries (`Database/queries.sql`)

The project includes 12 SQL queries covering KPIs, daily/weekly trends, project-wise activity, GitHub commit metrics, Slack decisions, open blockers, daily briefing details, above-average project activity (subquery + `HAVING`), and recently inactive projects (nested subquery + `NOT EXISTS`). Queries 1–10 power the Streamlit dashboard, while Queries 11 and 12 handle analytical comparisons.

### Transactions (`Database/transactions.sql`)

Includes 6 atomic multi-table transaction scripts: inserting a Slack message with thread/project links, recording a GitHub commit with details, upserting a daily brief with items, creating an insight with supporting events, resolving an insight, and demonstrating `SAVEPOINT` partial and full rollbacks.

---

## Tech Stack

- **Database:** PostgreSQL (Neon), DBeaver Community Edition
- **Backend & Integrations:** Python, FastAPI, Uvicorn, `slack-sdk`, `requests`, `pydantic`, `groq`
- **Frontend:** Streamlit, Plotly, Pandas, NumPy, `psycopg2-binary`, `python-dotenv`
- **Testing:** `pytest`

---


## Setup & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/summiyazeb/The_Daily_Brief.git
cd The_Daily_Brief-main
```

### 2. Create a Virtual Environment & Install Dependencies

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

Install dependencies for the components you want to run:

```bash
# Streamlit frontend
pip install -r frontend_req.txt

# FastAPI backend
pip install -r backend_requirement.txt

# Slack integration module
pip install -r OurSlack/requirements.txt
# (Optional, for running tests)
pip install -r OurSlack/requirements-dev.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` in the project root and fill in your credentials:

```env
DATABASE_URL=postgresql://<user>:<password>@<host>/<dbname>?sslmode=require
SLACK_BOT_TOKEN=
SLACK_CHANNEL_IDS=
GITHUB_TOKEN=
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b
LOG_LEVEL=INFO
```

*(Note: `DATABASE_URL` is required by `frontend_db_demo.py` and `app.py` to connect to PostgreSQL. If `DATABASE_URL` is not set, the dashboard falls back to built-in demo data.)*

### 4. Set Up the PostgreSQL Database

Run the SQL scripts in `Database/` against your PostgreSQL instance (via DBeaver or `psql`) in the following order:

```bash
psql "$DATABASE_URL" -f Database/schema.sql
psql "$DATABASE_URL" -f Database/views.sql
psql "$DATABASE_URL" -f Database/functions.sql
psql "$DATABASE_URL" -f Database/triggers.sql
psql "$DATABASE_URL" -f Database/indexes.sql
psql "$DATABASE_URL" -f Database/sample_data.sql
```

You can then run `Database/queries.sql` or `Database/transactions.sql` to test the reporting queries and transaction workflows.

---

## Running the Application

### Streamlit Dashboard (Database-Connected)

From the repository root:

```bash
streamlit run frontend_db_demo.py
```

The dashboard includes:
- **Analytics Overview:** Signal KPIs, activity by project, GitHub vs. Slack breakdown, weekday/hour heatmap, and active projects table.
- **Synthesized Briefings:** Daily briefing items with linked activities and insight categories.
- **Risks & Decisions:** Unresolved blockers/risks and key Slack decisions.
- **Expandable Verification Panels:** Raw results for Queries 1–10 and live outputs from `get_project_activity_summary()` and `get_daily_brief_details()`.

### FastAPI Backend (GitHub & Slack API)

From the `Git_Analyzer/` directory:

```bash
cd Git_Analyzer
uvicorn main:app --reload
```

Available endpoints:
- `GET /api/dashboard?owner=<owner>&repo=<repo>&ai=true`
- `GET /api/slack`
- `GET /api/slack-feed`

### Standalone Slack Extractor

From the `OurSlack/` directory:

```bash
cd OurSlack
python main.py
```

---

## Running Tests

Unit tests are written with `pytest` for both `Git_Analyzer` and `OurSlack`:

```bash
# Run Git_Analyzer tests
pytest Git_Analyzer/tests

# Run OurSlack tests
cd OurSlack
pytest tests
```

---

## Team

| Name | Registration No. |
| :--- | :--- |
| Urooj Fatima | 552981 |
| Heeba Aamir | 540093 |
| Areeba Saeed | 540199 |
| Summiya Aurangzeb | 546507 |
