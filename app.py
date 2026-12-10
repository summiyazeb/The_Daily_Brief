import os
from datetime import date, timedelta
import pandas as pd
import plotly.graph_objects as go
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# main theme
st.set_page_config(
    page_title="The Daily Brief — Executive View",
    page_icon="🟢",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #0b1120; color: #f8fafc; }
    .block-container { padding-top: 2rem; padding-bottom: 2rem; max-width: 1200px; }
    .brief-card {
        background-color: #131c31;
        border: 1px solid #24324d;
        border-radius: 12px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.75rem;
    }
    .summary-banner {
        background-color: #131c31;
        border: 1px solid #24324d;
        border-left: 4px solid #6366f1;
        border-radius: 12px;
        padding: 1.25rem;
        margin: 0.5rem 0 1.25rem 0;
    }
    .blocker-card {
        background-color: rgba(136, 19, 55, 0.22);
        border: 1px solid rgba(244, 63, 94, 0.35);
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
    }
    .decision-card {
        background-color: rgba(6, 78, 59, 0.22);
        border: 1px solid rgba(16, 185, 129, 0.35);
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
    }
    div[data-testid="stMetric"] {
        background-color: #131c31;
        border: 1px solid #24324d;
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

PALETTE = ["#6366f1", "#10b981", "#f59e0b", "#38bdf8", "#a855f7", "#ec4899"]


# maps to the db and sql schema

def get_connection():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        return None
    return psycopg2.connect(db_url, cursor_factory=RealDictCursor)


@st.cache_data(ttl=120)
def load_dashboard_data(window_days: int = 7):
    """
    Fetches the last 7 days of project activity, daily briefs, briefing items,
    key decisions, and open blockers directly from PostgreSQL.
    Falls back to demo data if DATABASE_URL is not configured yet.
    """
    conn = get_connection()
    if conn is None:
        return load_demo_data(), True

    try:
        with conn.cursor() as cur:
            # Determine the latest activity/brief date in DB so the 7-day window never renders blank
            cur.execute(
                """
                SELECT COALESCE(
                    (SELECT MAX(generated_for_date) FROM daily_brief),
                    (SELECT MAX(DATE("timestamp")) FROM activity_event),
                    CURRENT_DATE
                ) AS anchor_date;
                """
            )
            anchor_date = cur.fetchone()["anchor_date"]
            start_date = anchor_date - timedelta(days=window_days - 1)
            end_exclusive = anchor_date + timedelta(days=1)

            # Query A: Active projects (Query #3)
            cur.execute(
                """
                SELECT project_id, project_name
                FROM project
                WHERE LOWER(status) IN ('active', 'in progress', 'in_progress')
                ORDER BY project_name;
                """
            )
            projects = [row["project_name"] for row in cur.fetchall()]

            # Query B: Daily activity grouped by Date & Project (Queries #2 + #4 combined)
            cur.execute(
                """
                SELECT
                    DATE(ae."timestamp") AS activity_date,
                    p.project_name,
                    COUNT(ae.event_id) AS total_activities
                FROM activity_event ae
                JOIN event_project ep ON ae.event_id = ep.event_id
                JOIN project p ON ep.project_id = p.project_id
                WHERE ae."timestamp" >= %s
                  AND ae."timestamp" < %s
                GROUP BY DATE(ae."timestamp"), p.project_name
                ORDER BY activity_date, p.project_name;
                """,
                (start_date, end_exclusive),
            )
            activity_rows = cur.fetchall()

            # Query C: Daily briefs & synthesized briefing items (Query #9 - zero raw commits)
            cur.execute(
                """
                SELECT
                    p.project_name,
                    db.generated_for_date,
                    db.summary,
                    bi.item_order,
                    bi.narrative AS briefing_item,
                    ae.source_type,
                    ae.title AS related_activity,
                    ae.url AS source_url
                FROM daily_brief db
                JOIN project p ON db.project_id = p.project_id
                LEFT JOIN briefing_item bi ON db.brief_id = bi.brief_id
                LEFT JOIN activity_event ae ON bi.event_id = ae.event_id
                WHERE db.generated_for_date >= %s
                  AND db.generated_for_date <= %s
                ORDER BY db.generated_for_date DESC, p.project_name, bi.item_order;
                """,
                (start_date, anchor_date),
            )
            brief_rows = cur.fetchall()

            # Query D: Important Slack decisions (Query #7)
            cur.execute(
                """
                SELECT DISTINCT
                    p.project_name,
                    i.description AS decision,
                    i.confidence_score,
                    DATE(ae."timestamp") AS decision_date,
                    ae.url
                FROM insight i
                JOIN project p ON i.project_id = p.project_id
                JOIN insight_event ie ON i.insight_id = ie.insight_id
                JOIN activity_event ae ON ie.event_id = ae.event_id
                WHERE LOWER(i.insight_type) IN ('decision', 'key_decision')
                  AND ae.source_type = 'slack'
                  AND ae."timestamp" >= %s
                  AND ae."timestamp" < %s
                ORDER BY i.confidence_score DESC, decision_date DESC;
                """,
                (start_date, end_exclusive),
            )
            decision_rows = cur.fetchall()

            # Query E: Open blockers & risks (Query #8)
            cur.execute(
                """
                SELECT
                    p.project_name,
                    i.insight_type,
                    i.description,
                    i.confidence_score,
                    DATE(i.created_at) AS created_date
                FROM insight i
                JOIN project p ON i.project_id = p.project_id
                WHERE LOWER(i.insight_type) IN ('blocker', 'issue', 'risk')
                  AND LOWER(i.status) IN ('open', 'unresolved', 'active')
                ORDER BY i.confidence_score DESC, i.created_at DESC;
                """
            )
            blocker_rows = cur.fetchall()

        all_dates = [start_date + timedelta(days=i) for i in range(window_days)]
        if not projects:
            projects = sorted({r["project_name"] for r in activity_rows} | {r["project_name"] for r in brief_rows})

        return {
            "anchor_date": anchor_date,
            "all_dates": all_dates,
            "projects": projects,
            "activity": pd.DataFrame(activity_rows),
            "briefs": pd.DataFrame(brief_rows),
            "decisions": pd.DataFrame(decision_rows),
            "blockers": pd.DataFrame(blocker_rows),
        }, False
    finally:
        conn.close()


def load_demo_data():
    """Fallback sample dataset matching your exact schema so the UI works immediately."""
    anchor = date(2026, 12, 8)
    all_dates = [anchor - timedelta(days=i) for i in range(6, -1, -1)]
    projects = ["Core API", "Auth & SSO", "Mobile App"]

    counts = {
        "Core API": [7, 9, 12, 10, 8, 11, 9],
        "Auth & SSO": [5, 7, 6, 8, 6, 4, 5],
        "Mobile App": [3, 4, 5, 4, 4, 5, 3],
    }
    activity_rows = [
        {"activity_date": d, "project_name": p, "total_activities": counts[p][idx]}
        for idx, d in enumerate(all_dates)
        for p in projects
    ]

    brief_rows = [
        {
            "project_name": "Core API",
            "generated_for_date": date(2026, 12, 8),
            "summary": "Shipped Redis query caching for the briefing endpoint, cutting p95 response latency in half.",
            "item_order": 1,
            "briefing_item": "Deployed Redis caching layer on the daily brief aggregation endpoint, reducing database read load.",
            "source_type": "github",
            "related_activity": "PR #142",
            "source_url": "#",
        },
        {
            "project_name": "Auth & SSO",
            "generated_for_date": date(2026, 12, 8),
            "summary": "Resolved refresh-token race conditions under concurrent browser tabs.",
            "item_order": 1,
            "briefing_item": "Completed silent OAuth token rotation and added automated session expiry recovery.",
            "source_type": "github",
            "related_activity": "PR #89",
            "source_url": "#",
        },
        {
            "project_name": "Mobile App",
            "generated_for_date": date(2026, 12, 8),
            "summary": "Wired local SQLite cache so executives can read cached daily briefs offline.",
            "item_order": 1,
            "briefing_item": "Connected offline storage fallback so executives can read morning briefs during flights.",
            "source_type": "slack",
            "related_activity": "#mobile-dev",
            "source_url": "#",
        },
        {
            "project_name": "Core API",
            "generated_for_date": date(2026, 12, 7),
            "summary": "Added 0.75 minimum confidence threshold before surfacing Slack insights to the executive view.",
            "item_order": 1,
            "briefing_item": "Added confidence-score thresholding before surfacing Slack insights to the executive dashboard.",
            "source_type": "slack",
            "related_activity": "#architecture",
            "source_url": "#",
        },
        {
            "project_name": "Auth & SSO",
            "generated_for_date": date(2026, 12, 7),
            "summary": "Enforced read-only executive role permissions across all project summary endpoints.",
            "item_order": 1,
            "briefing_item": "Enforced read-only executive role permissions across all project summary endpoints.",
            "source_type": "github",
            "related_activity": "PR #86",
            "source_url": "#",
        },
        {
            "project_name": "Mobile App",
            "generated_for_date": date(2026, 12, 6),
            "summary": "Shipped deep-link routing from morning push notifications directly into project briefs.",
            "item_order": 1,
            "briefing_item": "Shipped deep-link routing from morning push notifications directly into project-specific briefs.",
            "source_type": "github",
            "related_activity": "PR #54",
            "source_url": "#",
        },
        {
            "project_name": "Core API",
            "generated_for_date": date(2026, 12, 5),
            "summary": "Launched commit-significance scoring so formatting and dependency bumps are excluded.",
            "item_order": 1,
            "briefing_item": "Launched automated commit-significance scoring so minor noise commits are excluded from executive digests.",
            "source_type": "github",
            "related_activity": "PR #131",
            "source_url": "#",
        },
    ]

    decision_rows = [
        {
            "project_name": "Core API",
            "decision": "Cap Slack channel ingestion lookback at 500 messages/day to keep summarization latency predictable.",
            "confidence_score": 0.94,
            "decision_date": date(2026, 12, 8),
            "url": "#",
        },
        {
            "project_name": "Mobile App",
            "decision": "Defer custom chart rendering on mobile web in favor of native executive summary cards.",
            "confidence_score": 0.91,
            "decision_date": date(2026, 12, 7),
            "url": "#",
        },
    ]

    blocker_rows = [
        {
            "project_name": "Auth & SSO",
            "insight_type": "Blocker",
            "description": "Staging SSO callback certificate expires in 48 hours; waiting on DevOps DNS verification.",
            "confidence_score": 0.88,
            "created_date": date(2026, 12, 8),
        },
        {
            "project_name": "Core API",
            "insight_type": "Risk",
            "description": "GitHub webhook rate limit reached 78% during peak Friday releases; batching scheduled.",
            "confidence_score": 0.82,
            "created_date": date(2026, 12, 5),
        },
    ]

    return {
        "anchor_date": anchor,
        "all_dates": all_dates,
        "projects": projects,
        "activity": pd.DataFrame(activity_rows),
        "briefs": pd.DataFrame(brief_rows),
        "decisions": pd.DataFrame(decision_rows),
        "blockers": pd.DataFrame(blocker_rows),
    }

# load data and header controls
# produces the 2 smooth dropdowns

data, is_demo = load_dashboard_data(window_days=7)
all_dates = data["all_dates"]
projects = data["projects"]
color_map = {p: PALETTE[i % len(PALETTE)] for i, p in enumerate(projects)}

header_col, proj_col, period_col = st.columns([2.4, 1.1, 1.2])

with header_col:
    st.markdown("### 🟢 The Daily Brief &nbsp; `Executive View`")
    st.caption("Synthesized engineering progress, key decisions, and open risks")

with proj_col:
    project_options = ["All Active Projects"] + projects
    selected_project = st.selectbox("Project", project_options, index=0)

with period_col:
    # Build Period dropdown: Last 7 Days (Default), Last 3 Days, then individual dates
    date_labels = {}
    for idx, d in enumerate(reversed(all_dates)):
        label = d.strftime("%b %d")
        if idx == 0:
            label += " (Latest)"
        elif idx == 1:
            label += " (Yesterday)"
        date_labels[label] = d

    period_options = ["Last 7 Days", "Last 3 Days"] + list(date_labels.keys())
    selected_period = st.selectbox("Period", period_options, index=0)

if is_demo:
    st.info("Showing preview data. Add `DATABASE_URL=postgresql://user:pass@host:5432/dbname` to `.env` to connect live PostgreSQL data.")

# Determine active dates for filtering
if selected_period == "Last 7 Days":
    active_dates = set(all_dates)
elif selected_period == "Last 3 Days":
    active_dates = set(all_dates[-3:])
else:
    active_dates = {date_labels[selected_period]}


# filter the dataframes
df_act = data["activity"]
df_briefs = data["briefs"]
df_decisions = data["decisions"]
df_blockers = data["blockers"]

def filter_proj(df, col="project_name"):
    if df.empty or selected_project == "All Active Projects":
        return df
    return df[df[col] == selected_project]

act_in_period = df_act[df_act["activity_date"].isin(active_dates)] if not df_act.empty else df_act
act_filtered = filter_proj(act_in_period)

briefs_filtered = filter_proj(
    df_briefs[df_briefs["generated_for_date"].isin(active_dates)] if not df_briefs.empty else df_briefs
)
decisions_filtered = filter_proj(
    df_decisions[df_decisions["decision_date"].isin(active_dates)] if not df_decisions.empty else df_decisions
)
# Open blockers stay visible across the project regardless of date so active risks aren't hidden
blockers_filtered = filter_proj(df_blockers)


# kpi row
total_events = int(act_filtered["total_activities"].sum()) if not act_filtered.empty else 0
active_proj_count = len(projects) if selected_project == "All Active Projects" else 1

if not act_in_period.empty:
    top_proj_series = act_in_period.groupby("project_name")["total_activities"].sum()
    lead_project = top_proj_series.idxmax() if not top_proj_series.empty else "—"
else:
    lead_project = "—"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Signal Events", total_events, delta="GitHub + Slack", delta_color="off")
k2.metric(
    "Active Projects",
    active_proj_count,
    delta=f"Lead: {lead_project}" if selected_project == "All Active Projects" else selected_project,
    delta_color="off",
)
k3.metric("Key Decisions Logged", len(decisions_filtered), delta="High confidence", delta_color="normal")
k4.metric("Open Blockers & Risks", len(blockers_filtered), delta="Requires attention", delta_color="inverse")



# EXECUTIVE SUMMARY BANNER (daily_brief.summary)
if not briefs_filtered.empty:
    unique_summaries = (
        briefs_filtered[["generated_for_date", "project_name", "summary"]]
        .dropna(subset=["summary"])
        .drop_duplicates()
    )
    if len(active_dates) == 1 and selected_project != "All Active Projects":
        summary_text = " ".join(unique_summaries["summary"].tolist())
    else:
        # Combine project summaries cleanly for multi-day or multi-project views
        latest_summaries = unique_summaries.head(4)
        summary_text = " ".join(
            f"<strong>{row['project_name']} ({row['generated_for_date'].strftime('%b %d')}):</strong> {row['summary']}"
            for _, row in latest_summaries.iterrows()
        )
else:
    summary_text = "No executive summary generated for this project and timeframe yet."

st.markdown(
    f"""
    <div class="summary-banner">
        <div style="display:flex; justify-content:space-between; margin-bottom:6px;">
            <span style="font-size:12px; font-weight:700; letter-spacing:0.06em; color:#818cf8; text-transform:uppercase;">
                Executive Summary
            </span>
            <span style="font-size:12px; color:#94a3b8;">{selected_project} • {selected_period}</span>
        </div>
        <div style="font-size:14px; line-height:1.6; color:#e2e8f0;">{summary_text}</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# creates the charts
# project bar chart and the interactive donut

bar_col, donut_col = st.columns([2, 1])

with bar_col:
    st.markdown("##### Daily Momentum by Project")
    st.caption("Combined meaningful engineering & team activity per day (selected period highlighted)")

    visible_projects = projects if selected_project == "All Active Projects" else [selected_project]
    date_strs = [d.strftime("%b %d") for d in all_dates]

    fig_bar = go.Figure()
    for p in visible_projects:
        y_vals = []
        bar_colors = []
        for d in all_dates:
            if not df_act.empty:
                match = df_act[(df_act["activity_date"] == d) & (df_act["project_name"] == p)]
                val = int(match["total_activities"].sum()) if not match.empty else 0
            else:
                val = 0
            y_vals.append(val)
            # Highlight selected period bars, dim non-selected days
            bar_colors.append(color_map[p] if d in active_dates else "rgba(100, 116, 139, 0.25)")

        fig_bar.add_trace(
            go.Bar(
                name=p,
                x=date_strs,
                y=y_vals,
                marker_color=bar_colors,
            )
        )

    fig_bar.update_layout(
        barmode="stack",
        height=310,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="#131c31",
        plot_bgcolor="#131c31",
        font=dict(color="#cbd5e1"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="#1e293b", zeroline=False),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with donut_col:
    st.markdown("##### Bandwidth Split")
    st.caption("Share of total activity across projects")

    if not act_in_period.empty:
        proj_totals = (
            act_in_period.groupby("project_name")["total_activities"]
            .sum()
            .reindex(projects, fill_value=0)
        )
        fig_donut = go.Figure(
            data=[
                go.Pie(
                    labels=proj_totals.index.tolist(),
                    values=proj_totals.values.tolist(),
                    hole=0.62,
                    marker=dict(colors=[color_map[p] for p in proj_totals.index], line=dict(color="#131c31", width=2)),
                    textinfo="percent",
                    hovertemplate="<b>%{label}</b><br>Events: %{value}<br>Share: %{percent}<extra></extra>",
                )
            ]
        )
        fig_donut.update_layout(
            height=310,
            margin=dict(l=10, r=10, t=10, b=10),
            paper_bgcolor="#131c31",
            font=dict(color="#cbd5e1"),
            legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
        )
        st.plotly_chart(fig_donut, use_container_width=True)
    else:
        st.info("No project activity recorded in this window.")


# this creates the bottom section
# displays the AI briefings, blockers and decisions

left_feed, right_insights = st.columns([1.4, 1])

with left_feed:
    st.markdown("##### Synthesized Progress Briefings")
    st.caption("AI-distilled milestones from `daily_brief` & `briefing_item` (raw commits filtered out)")

    items_only = briefs_filtered.dropna(subset=["briefing_item"]) if not briefs_filtered.empty else pd.DataFrame()
    if not items_only.empty:
        for _, row in items_only.iterrows():
            p_name = row["project_name"]
            p_color = color_map.get(p_name, "#6366f1")
            d_str = row["generated_for_date"].strftime("%b %d")
            src_label = (row.get("source_type") or "event").upper()
            ref_title = row.get("related_activity") or src_label
            src_url = row.get("source_url") or "#"

            st.markdown(
                f"""
                <div class="brief-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                        <span style="font-size:12px; font-weight:600; padding:2px 8px; border-radius:6px;
                                     background-color:{p_color}25; color:{p_color};">
                            {p_name}
                        </span>
                        <span style="font-size:12px; color:#94a3b8;">{d_str}</span>
                    </div>
                    <div style="font-size:14px; color:#e2e8f0; line-height:1.55;">
                        {row['briefing_item']}
                    </div>
                    <div style="text-align:right; margin-top:6px;">
                        <a href="{src_url}" style="font-size:12px; color:#818cf8; text-decoration:none;">
                            Source: {ref_title} ({src_label}) &rarr;
                        </a>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info("No briefing items logged for this project and period.")

with right_insights:
    st.markdown("##### 🚨 Open Blockers & Risks")
    if not blockers_filtered.empty:
        for _, row in blockers_filtered.iterrows():
            conf = f"{int(float(row['confidence_score']) * 100)}%" if pd.notna(row.get("confidence_score")) else "—"
            itype = str(row.get("insight_type") or "Blocker").title()
            st.markdown(
                f"""
                <div class="blocker-card">
                    <div style="display:flex; justify-content:space-between; font-size:12px; margin-bottom:4px;">
                        <span style="color:#fda4af; font-weight:600;">{row['project_name']} • {itype}</span>
                        <span style="color:#94a3b8;">Conf: {conf}</span>
                    </div>
                    <div style="font-size:13.5px; color:#f1f5f9;">{row['description']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.caption("No open blockers or risks for this project.")

    st.markdown("##### ✅ Key Decisions")
    if not decisions_filtered.empty:
        for _, row in decisions_filtered.iterrows():
            conf = f"{int(float(row['confidence_score']) * 100)}%" if pd.notna(row.get("confidence_score")) else "—"
            d_str = row["decision_date"].strftime("%b %d") if pd.notna(row.get("decision_date")) else ""
            st.markdown(
                f"""
                <div class="decision-card">
                    <div style="display:flex; justify-content:space-between; font-size:12px; margin-bottom:4px;">
                        <span style="color:#6ee7b7; font-weight:600;">{row['project_name']}</span>
                        <span style="color:#94a3b8;">{d_str} • Conf: {conf}</span>
                    </div>
                    <div style="font-size:13.5px; color:#f1f5f9;">{row['decision']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.caption("No key decisions recorded in this window.")