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
